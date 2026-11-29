"""ServeDiff v1: report generation (SPEC.md section 7).

One run produces one report, Markdown + JSON, generated from the same
scored rows — the two must never disagree. The Markdown is the
human-readable form, the JSON the machine-readable form.

Every failure carries its examples: for a FAIL or INCONCLUSIVE
verdict, every exact-divergent prompt in the candidate comparison gets
an entry (prompt, reference output, candidate output). For an
INCONCLUSIVE verdict the null-divergent prompts are attached the same
way (reference run 1 vs run 2). A PASS verdict attaches no examples:
nothing fired.
"""
import hashlib
import json
import re

KIND_ORDER = ["factual", "structured_json", "tool_call", "open_ended", "ALL"]


def _file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_report(verdict, candidate, null, latency, cost, provenance,
                 examples):
    """Assemble the report dict. candidate / null are score_pair results.

    latency: {"arms": {arm: {"wall_s": float, "mean_request_s": float,
    "n": int}}, "gate_run_s": float, "total_wall_s": float}.
    cost: {"usd": 0.0, "basis": str}.
    provenance: dict with model ids + sha256, runner commit, corpus
    sha256, generation settings, serving path, gate thresholds, run
    timestamps, raw-output file hashes.
    examples: list of {"id", "kind", "prompt", "output_a", "output_b",
    "comparison": "candidate" | "null"}.
    """
    return {
        "verdict": verdict["verdict"],
        "exit_code": verdict["exit_code"],
        "firing_conditions": verdict["firing_conditions"],
        "inconclusive_reason": verdict["inconclusive_reason"],
        "candidate": candidate,
        "null": null,
        "examples": examples,
        "latency": latency,
        "cost": cost,
        "provenance": provenance,
    }


def collect_examples(candidate, null, verdict_name):
    """Example entries for every divergent prompt that fires the gate."""
    examples = []
    if verdict_name in ("FAIL", "INCONCLUSIVE"):
        for r in candidate["rows"]:
            if not r["exact"]:
                examples.append({
                    "id": r["id"], "kind": r["kind"],
                    "prompt": r["prompt"],
                    "output_a": r["out_a"], "output_b": r["out_b"],
                    "comparison": "candidate",
                })
    if verdict_name == "INCONCLUSIVE":
        for r in null["rows"]:
            if not r["exact"]:
                examples.append({
                    "id": r["id"], "kind": r["kind"],
                    "prompt": r["prompt"],
                    "output_a": r["out_a"], "output_b": r["out_b"],
                    "comparison": "null",
                })
    return examples


def _table_md(title, table):
    lines = [f"### {title}", "",
             "| kind | exact divergent | correct ref → cand | flips c→w / w→c | mean sim (triage) |",
             "|---|---|---|---|---|"]
    for kind in KIND_ORDER:
        t = table[kind]
        lines.append(
            f"| {kind} | {t['exact_divergent']}/{t['n']} "
            f"({t['exact_divergence_pct']:.2f}%) | "
            f"{t['correct_a']} → {t['correct_b']} | "
            f"{t['flips_correct_to_wrong']} / {t['flips_wrong_to_correct']} | "
            f"{t['mean_sim_triage']:.3f} |")
    return lines


def render_markdown(report):
    """Render the report dict as Markdown. Numbers come from the dict."""
    cand = report["candidate"]
    null = report["null"]
    prov = report["provenance"]
    lat = report["latency"]
    cost = report["cost"]
    lines = [f"# ServeDiff report — {report['verdict']}", ""]
    lines.append(f"Verdict: **{report['verdict']}** "
                 f"(exit code {report['exit_code']})")
    if report["firing_conditions"]:
        lines.append("")
        lines.append("Firing conditions:")
        for cond in report["firing_conditions"]:
            lines.append(f"- {cond}")
    if report["inconclusive_reason"]:
        lines.append("")
        lines.append(f"Inconclusive because: {report['inconclusive_reason']}")
    lines.append("")
    lines += _table_md(
        f"Candidate vs reference ({cand['arm_a']} vs {cand['arm_b']})",
        cand["table"])
    lines.append("")
    lines += _table_md(
        f"Null control ({null['arm_a']} vs {null['arm_b']})",
        null["table"])
    lines.append("")
    lines.append("### Latency and cost")
    lines.append("")
    lines.append("| arm | wall (s) | mean per request (s) | n |")
    lines.append("|---|---|---|---|")
    for arm, vals in lat["arms"].items():
        lines.append(f"| {arm} | {vals['wall_s']:.1f} | "
                     f"{vals['mean_request_s']:.2f} | {vals['n']} |")
    lines.append(f"| gate run (ref + cand) | {lat['gate_run_s']:.1f} | | |")
    lines.append(f"| total wall | {lat['total_wall_s']:.1f} | | |")
    lines.append("")
    lines.append(f"Cost: ${cost['usd']:.4f} ({cost['basis']})")
    lines.append("")
    if report["examples"]:
        lines.append("### Examples")
        lines.append("")
        for ex in report["examples"]:
            lines.append(f"#### {ex['id']} ({ex['kind']}, {ex['comparison']})")
            lines.append("")
            lines.append(f"Prompt: {ex['prompt']}")
            lines.append("")
            lines.append("Reference output:")
            lines.append("```")
            lines.append(ex["output_a"])
            lines.append("```")
            lines.append("Candidate output:")
            lines.append("```")
            lines.append(ex["output_b"])
            lines.append("```")
            lines.append("")
    lines.append("### Provenance")
    lines.append("")
    lines.append(f"- Reference model: {prov['reference']['name']} "
                 f"(sha256 `{prov['reference']['sha256']}`)")
    lines.append(f"- Candidate model: {prov['candidate']['name']} "
                 f"(sha256 `{prov['candidate']['sha256']}`)")
    lines.append(f"- Runner: {prov['runner']} (commit {prov['runner_commit']})")
    lines.append(f"- Serving path: {prov['serving_path']}")
    lines.append(f"- Corpus: {prov['corpus_name']} "
                 f"(sha256 `{prov['corpus_sha256']}`)")
    lines.append(f"- Generation: {prov['generation']}")
    lines.append(f"- Gate thresholds: {prov['gate_thresholds']}")
    lines.append(f"- Run started: {prov['started_utc']}, "
                 f"finished: {prov['finished_utc']}")
    for label, digest in prov["raw_output_hashes"].items():
        lines.append(f"- Raw output {label}: sha256 `{digest}`")
    lines.append("")
    return "\n".join(lines)


def render_json(report):
    return json.dumps(report, indent=2)


def check_md_json_agreement(md_text, report):
    """Programmatic BK4 check: every number in the Markdown tables must
    match the JSON report. Returns a list of disagreement strings
    (empty when the two agree)."""
    problems = []

    def expect(needle, what):
        if needle not in md_text:
            problems.append(f"markdown missing {what}: {needle!r}")

    expect(f"Verdict: **{report['verdict']}**", "verdict line")
    for label, comp in (("Candidate", report["candidate"]),
                        ("Null", report["null"])):
        for kind in KIND_ORDER:
            t = comp["table"][kind]
            row = (f"| {kind} | {t['exact_divergent']}/{t['n']} "
                   f"({t['exact_divergence_pct']:.2f}%) | "
                   f"{t['correct_a']} → {t['correct_b']} | "
                   f"{t['flips_correct_to_wrong']} / "
                   f"{t['flips_wrong_to_correct']} | "
                   f"{t['mean_sim_triage']:.3f} |")
            expect(row, f"{label} {kind} row")

    for ex in report["examples"]:
        expect(f"#### {ex['id']} ({ex['kind']}, {ex['comparison']})",
               f"example header for {ex['id']}")
        expect(f"Prompt: {ex['prompt']}", f"example prompt for {ex['id']}")

    # Every exact-divergent candidate prompt on a FAIL/INCONCLUSIVE
    # verdict must have an example entry.
    if report["verdict"] in ("FAIL", "INCONCLUSIVE"):
        have = {e["id"] for e in report["examples"]
                if e["comparison"] == "candidate"}
        for r in report["candidate"]["rows"]:
            if not r["exact"] and r["id"] not in have:
                problems.append(
                    f"divergent prompt {r['id']} has no attached example")
    return problems


def raw_output_hashes(paths):
    """sha256 of each raw output file, keyed by label."""
    return {label: _file_sha256(path) for label, path in paths.items()}
