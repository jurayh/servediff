"""ServeDiff v1: deterministic scoring.

Hardened from probe/scripts/score.py. The measures and their semantics
are identical to the probe (SPEC.md section 5); only the input changes
from on-disk arm files to in-memory record dicts.

Measures, deterministic only:
- byte-exact-match rate between two arms (output.strip() equality)
- factual correctness: expected answer (normalised) present in output
- structured-JSON validity: output parses as JSON and contains all
  expected keys
- tool-call accuracy: tool name + arguments match (strings compared
  case-insensitively after whitespace collapse; numbers numerically)
- flips counted separately in both directions (correct->wrong,
  wrong->correct)
- difflib ratio: triage only, never the verdict
"""
import difflib
import json
import re

KINDS = ["factual", "structured_json", "tool_call", "open_ended"]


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


def _table_for(rs):
    """Aggregate table row over an explicit list of scored rows."""
    n = len(rs)
    if n == 0:
        return {"n": 0, "exact_match": 0, "exact_divergent": 0,
                "exact_divergence_pct": 0.0, "correct_a": 0, "correct_b": 0,
                "flips_correct_to_wrong": 0, "flips_wrong_to_correct": 0,
                "mean_sim_triage": 0.0}
    exact_div = sum(1 for r in rs if not r["exact"])
    return {
        "n": n,
        "exact_match": n - exact_div,
        "exact_divergent": exact_div,
        "exact_divergence_pct": round(100.0 * exact_div / n, 2),
        "correct_a": sum(1 for r in rs if r["correct_a"] is True),
        "correct_b": sum(1 for r in rs if r["correct_b"] is True),
        "flips_correct_to_wrong": sum(
            1 for r in rs if r["correct_a"] is True and r["correct_b"] is False),
        "flips_wrong_to_correct": sum(
            1 for r in rs if r["correct_a"] is False and r["correct_b"] is True),
        "mean_sim_triage": round(sum(r["sim"] for r in rs) / n, 3),
    }


def _kind_table(rows, kind):
    return _table_for([r for r in rows if r["kind"] == kind])


def score_pair(records_a, records_b, items, arm_a, arm_b):
    """Score two arms against the corpus items.

    records_a / records_b: dicts id -> record with an "output" field.
    items: list of corpus prompt dicts.
    Returns {"arm_a", "arm_b", "table", "rows"} with the same shape as
    the probe's score files. Raises ValueError if either arm is missing
    records for any corpus prompt.
    """
    by_id = {p["id"]: p for p in items}
    ids = sorted(set(records_a) & set(records_b))
    if len(ids) != len(items):
        raise ValueError(
            f"arm overlap {len(ids)} != corpus {len(items)} "
            f"(missing in a: {sorted(set(by_id) - set(records_a))[:5]}, "
            f"missing in b: {sorted(set(by_id) - set(records_b))[:5]})")

    rows = []
    for i in ids:
        item = by_id[i]
        oa = records_a[i]["output"].strip()
        ob = records_b[i]["output"].strip()
        ca, _ = correctness(item, oa)
        cb, _ = correctness(item, ob)
        rows.append({
            "id": i, "kind": item["kind"],
            "prompt": item["prompt"],
            "exact": oa == ob,
            "sim": round(difflib.SequenceMatcher(None, oa, ob).ratio(), 3),
            "correct_a": ca, "correct_b": cb,
            "out_a": oa, "out_b": ob,
        })

    table = {k: _kind_table(rows, k) for k in KINDS}
    table["ALL"] = _table_for(rows)
    return {"arm_a": arm_a, "arm_b": arm_b, "table": table, "rows": rows}
