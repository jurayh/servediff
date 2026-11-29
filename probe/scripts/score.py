#!/usr/bin/env python3
"""ServeDiff probe: deterministic scoring (throwaway probe script, not product code).

Measures (scope §5/§6), deterministic only:
- byte-exact-match rate between two arms (output.strip() equality)
- structured-output validity: JSON parses + all expected keys present
- tool-call accuracy: tool name + arguments match (strings compared
  case-insensitively after whitespace collapse; numbers numerically)
- flips counted separately in both directions (correct->wrong, wrong->correct)
- difflib ratio: triage only, never the verdict

Usage: python3 score.py <arm_a> <arm_b> [--out score_<a>_vs_<b>.json]
"""
import difflib
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PROBE = os.path.dirname(HERE)


def norm_text(s):
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", "", s.lower())).strip()


def extract_json(text):
    """Return parsed JSON dict or None. Tries whole output, then first {...} span."""
    t = text.strip()
    for candidate in (t, t[t.find("{"): t.rfind("}") + 1] if "{" in t and "}" in t else ""):
        if not candidate:
            continue
        try:
            obj = json.loads(candidate)
            if isinstance(obj, dict):
                return obj
        except Exception:
            continue
    return None


def norm_value(v):
    if isinstance(v, str):
        return re.sub(r"\s+", " ", v.strip()).lower()
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, dict):
        return {k: norm_value(x) for k, x in v.items()}
    if isinstance(v, list):
        return [norm_value(x) for x in v]
    return v


def args_match(got, expected):
    return norm_value(got) == norm_value(expected)


def load_arm(arm):
    path = os.path.join(PROBE, "outputs", f"{arm}.jsonl")
    recs = {}
    with open(path) as f:
        for line in f:
            line = line.strip()
            if line:
                r = json.loads(line)
                recs[r["id"]] = r
    return recs


def correctness(item, output):
    """(is_correct, detail) per kind. Factual: expected substring (normalized).
    JSON: parses + all expected keys. Tool: name + args match. Open-ended: None."""
    kind = item["kind"]
    if kind == "factual":
        ok = norm_text(item["expected"]) in norm_text(output)
        return ok, "expected-substring"
    if kind == "structured_json":
        obj = extract_json(output)
        if obj is None:
            return False, "unparseable"
        missing = [k for k in item["expected_keys"] if k not in obj]
        return (not missing), ("missing=" + ",".join(missing) if missing else "all-keys")
    if kind == "tool_call":
        obj = extract_json(output)
        if obj is None:
            return False, "unparseable"
        if obj.get("tool") != item["expected_tool"]:
            return False, f"tool={obj.get('tool')}"
        if not args_match(obj.get("arguments", {}), item["expected_args"]):
            return False, "args-mismatch"
        return True, "name+args"
    return None, "no-gold"


def compare(arm_a, arm_b):
    with open(os.path.join(PROBE, "prompts.json")) as f:
        corpus = json.load(f)
    items = {p["id"]: p for p in corpus["prompts"]}
    a, b = load_arm(arm_a), load_arm(arm_b)
    ids = sorted(set(a) & set(b))
    assert len(ids) == len(items), f"arm overlap {len(ids)} != corpus {len(items)}"

    rows = []
    for i in ids:
        item = items[i]
        oa, ob = a[i]["output"].strip(), b[i]["output"].strip()
        ca, _ = correctness(item, oa)
        cb, _ = correctness(item, ob)
        rows.append({
            "id": i, "kind": item["kind"],
            "exact": oa == ob,
            "sim": round(difflib.SequenceMatcher(None, oa, ob).ratio(), 3),
            "correct_a": ca, "correct_b": cb,
            "out_a": oa, "out_b": ob,
        })

    kinds = ["factual", "structured_json", "tool_call", "open_ended"]
    table = {}
    for k in kinds:
        rs = [r for r in rows if r["kind"] == k]
        n = len(rs)
        exact_div = sum(1 for r in rs if not r["exact"])
        flip_cw = sum(1 for r in rs if r["correct_a"] is True and r["correct_b"] is False)
        flip_wc = sum(1 for r in rs if r["correct_a"] is False and r["correct_b"] is True)
        table[k] = {
            "n": n,
            "exact_match": n - exact_div,
            "exact_divergent": exact_div,
            "exact_divergence_pct": round(100.0 * exact_div / n, 2),
            "correct_a": sum(1 for r in rs if r["correct_a"] is True),
            "correct_b": sum(1 for r in rs if r["correct_b"] is True),
            "flips_correct_to_wrong": flip_cw,
            "flips_wrong_to_correct": flip_wc,
            "mean_sim_triage": round(sum(r["sim"] for r in rs) / n, 3),
        }
    n_all = len(rows)
    exact_div_all = sum(1 for r in rows if not r["exact"])
    table["ALL"] = {
        "n": n_all,
        "exact_match": n_all - exact_div_all,
        "exact_divergent": exact_div_all,
        "exact_divergence_pct": round(100.0 * exact_div_all / n_all, 2),
        "correct_a": sum(1 for r in rows if r["correct_a"] is True),
        "correct_b": sum(1 for r in rows if r["correct_b"] is True),
        "flips_correct_to_wrong": sum(1 for r in rows if r["correct_a"] is True and r["correct_b"] is False),
        "flips_wrong_to_correct": sum(1 for r in rows if r["correct_a"] is False and r["correct_b"] is True),
        "mean_sim_triage": round(sum(r["sim"] for r in rows) / n_all, 3),
    }
    return {"arm_a": arm_a, "arm_b": arm_b, "table": table, "rows": rows}


def main():
    arm_a, arm_b = sys.argv[1], sys.argv[2]
    result = compare(arm_a, arm_b)
    out = sys.argv[3] if len(sys.argv) > 3 else os.path.join(
        PROBE, "outputs", f"score_{arm_a}_vs_{arm_b}.json")
    with open(out, "w") as f:
        json.dump(result, f, indent=2)
    print(f"{arm_a} vs {arm_b}  (n={result['table']['ALL']['n']})")
    for k, t in result["table"].items():
        print(f"  {k:16s} exact-div {t['exact_divergent']:2d}/{t['n']} ({t['exact_divergence_pct']:5.2f}%) "
              f"correct {t['correct_a']}->{t['correct_b']} "
              f"flips c>w {t['flips_correct_to_wrong']} w>c {t['flips_wrong_to_correct']} "
              f"sim {t['mean_sim_triage']}")
    print(f"wrote {out}")


if __name__ == "__main__":
    main()
