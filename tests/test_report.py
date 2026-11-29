"""ServeDiff v1: report MD/JSON agreement tests (no model needed).

Run: python3 -m unittest discover -s tests -v

Builds a report from fixed scored rows, renders Markdown + JSON, and
checks the two agree on every number (the BK4 programmatic check).
Also checks that a FAIL report attaches an example for every
exact-divergent prompt.
"""
import json
import unittest

from servediff import gate, report, scoring


def _fake_scored(rows_spec):
    """rows_spec: list of (id, kind, exact, correct_a, correct_b)."""
    rows = []
    for pid, kind, exact, ca, cb in rows_spec:
        out_a = '{"city": "Paris"}' if kind == "structured_json" else "Paris"
        out_b = out_a if exact else "London"
        rows.append({"id": pid, "kind": kind, "prompt": f"prompt {pid}",
                     "exact": exact,
                     "sim": 1.0 if exact else 0.5,
                     "correct_a": ca, "correct_b": cb,
                     "out_a": out_a, "out_b": out_b})
    table = {k: scoring._table_for([r for r in rows if r["kind"] == k])
             for k in scoring.KINDS}
    table["ALL"] = scoring._table_for(rows)
    return {"arm_a": "ref", "arm_b": "cand", "table": table, "rows": rows}


def _make_report(verdict_name):
    if verdict_name == "FAIL":
        cand = _fake_scored([
            ("f01", "factual", True, True, True),
            ("f02", "factual", False, True, False),
            ("j01", "structured_json", False, True, False),
            ("t01", "tool_call", False, True, False),
            ("o01", "open_ended", False, None, None),
        ])
        null = _fake_scored([
            ("f01", "factual", True, True, True),
            ("f02", "factual", True, True, True),
            ("j01", "structured_json", True, True, True),
            ("t01", "tool_call", True, True, True),
            ("o01", "open_ended", True, None, None),
        ])
    else:
        cand = _fake_scored([
            ("f01", "factual", True, True, True),
            ("f02", "factual", True, True, True),
            ("j01", "structured_json", True, True, True),
            ("t01", "tool_call", True, True, True),
            ("o01", "open_ended", True, None, None),
        ])
        null = _fake_scored([
            ("f01", "factual", True, True, True),
            ("f02", "factual", True, True, True),
            ("j01", "structured_json", True, True, True),
            ("t01", "tool_call", True, True, True),
            ("o01", "open_ended", True, None, None),
        ])
    verdict = gate.evaluate(cand, null)
    examples = report.collect_examples(cand, null, verdict["verdict"])
    latency = {"arms": {"ref": {"wall_s": 10.0, "mean_request_s": 2.0, "n": 5},
                        "cand": {"wall_s": 10.0, "mean_request_s": 2.0, "n": 5},
                        "null": {"wall_s": 10.0, "mean_request_s": 2.0, "n": 5}},
               "gate_run_s": 20.0, "total_wall_s": 30.0}
    cost = {"usd": 0.0, "basis": "local CPU run, no paid calls; $0 measured spend"}
    prov = {"reference": {"name": "q8", "sha256": "aa", "size_bytes": 1},
            "candidate": {"name": "q4", "sha256": "bb", "size_bytes": 1},
            "runner": "llama-server", "runner_commit": "e95426f",
            "serving_path": "server", "corpus_name": "test",
            "corpus_sha256": "cc", "generation": "greedy",
            "gate_thresholds": "2%", "started_utc": "2026-11-08T00:00:00Z",
            "finished_utc": "2026-11-08T00:01:00Z",
            "raw_output_hashes": {"ref": "dd", "cand": "ee", "null": "ff"}}
    return report.build_report(verdict, cand, null, latency, cost, prov, examples)


class ReportTests(unittest.TestCase):
    def test_fail_report_md_json_agree(self):
        rep = _make_report("FAIL")
        self.assertEqual(rep["verdict"], "FAIL")
        md = report.render_markdown(rep)
        problems = report.check_md_json_agreement(md, rep)
        self.assertEqual(problems, [])

    def test_pass_report_md_json_agree(self):
        rep = _make_report("PASS")
        self.assertEqual(rep["verdict"], "PASS")
        md = report.render_markdown(rep)
        problems = report.check_md_json_agreement(md, rep)
        self.assertEqual(problems, [])

    def test_tampered_markdown_is_caught(self):
        rep = _make_report("FAIL")
        md = report.render_markdown(rep)
        # The ALL row is 4/5 divergent (80.00%); change it to 3/5 (60.00%).
        tampered = md.replace("| ALL | 4/5 (80.00%) |",
                              "| ALL | 3/5 (60.00%) |")
        self.assertNotEqual(tampered, md)
        problems = report.check_md_json_agreement(tampered, rep)
        self.assertTrue(problems)

    def test_fail_report_has_example_for_every_divergent_prompt(self):
        rep = _make_report("FAIL")
        divergent = {r["id"] for r in rep["candidate"]["rows"] if not r["exact"]}
        have = {e["id"] for e in rep["examples"] if e["comparison"] == "candidate"}
        self.assertEqual(divergent, have)
        self.assertEqual(len(rep["examples"]), len(divergent))

    def test_pass_report_has_no_examples(self):
        rep = _make_report("PASS")
        self.assertEqual(rep["examples"], [])

    def test_json_round_trip(self):
        rep = _make_report("FAIL")
        parsed = json.loads(report.render_json(rep))
        self.assertEqual(parsed["verdict"], rep["verdict"])
        self.assertEqual(parsed["candidate"]["table"]["ALL"],
                         rep["candidate"]["table"]["ALL"])
        self.assertEqual(parsed["examples"], rep["examples"])


if __name__ == "__main__":
    unittest.main()
