"""ServeDiff v1: gate threshold + exit-code unit tests (no model needed).

Run: python3 -m unittest discover -s tests -v
"""
import unittest

from servediff import gate


def _table(pct, flips_cw=0, n=64):
    div = round(pct * n / 100)
    return {"ALL": {"n": n, "exact_match": n - div, "exact_divergent": div,
                    "exact_divergence_pct": pct, "correct_a": 0, "correct_b": 0,
                    "flips_correct_to_wrong": 0, "flips_wrong_to_correct": 0,
                    "mean_sim_triage": 1.0},
            "tool_call": {"n": 16, "exact_match": 16, "exact_divergent": 0,
                          "exact_divergence_pct": 0.0, "correct_a": 16,
                          "correct_b": 16,
                          "flips_correct_to_wrong": flips_cw,
                          "flips_wrong_to_correct": 0,
                          "mean_sim_triage": 1.0}}


def _rows():
    return []


class GateTests(unittest.TestCase):
    def test_pass_on_zero_divergence(self):
        v = gate.evaluate({"table": _table(0.0), "rows": _rows()},
                          {"table": _table(0.0), "rows": _rows()})
        self.assertEqual(v["verdict"], "PASS")
        self.assertEqual(v["exit_code"], 0)
        self.assertEqual(v["firing_conditions"], [])

    def test_fail_at_exactly_two_percent(self):
        # 2% is the bar: ">= 2%" fires.
        v = gate.evaluate({"table": _table(2.0), "rows": _rows()},
                          {"table": _table(0.0), "rows": _rows()})
        self.assertEqual(v["verdict"], "FAIL")
        self.assertEqual(v["exit_code"], 1)
        self.assertTrue(any("2.00%" in c for c in v["firing_conditions"]))

    def test_fail_below_two_percent_with_tool_flip(self):
        v = gate.evaluate({"table": _table(1.56, flips_cw=1), "rows": _rows()},
                          {"table": _table(0.0), "rows": _rows()})
        self.assertEqual(v["verdict"], "FAIL")
        self.assertTrue(any("tool-call" in c for c in v["firing_conditions"]))

    def test_fail_on_json_validity_loss(self):
        rows = [{"id": "j01", "kind": "structured_json",
                 "out_a": '{"city": "Paris", "country": "France"}',
                 "out_b": "not json at all"}]
        v = gate.evaluate({"table": _table(1.56), "rows": rows},
                          {"table": _table(0.0), "rows": _rows()})
        self.assertEqual(v["verdict"], "FAIL")
        self.assertEqual(v["json_validity_losses"], ["j01"])
        self.assertTrue(any("validity loss" in c for c in v["firing_conditions"]))

    def test_no_validity_loss_when_both_parse(self):
        rows = [{"id": "j01", "kind": "structured_json",
                 "out_a": '{"city": "Paris"}',
                 "out_b": '{"city": "London"}'}]
        v = gate.evaluate({"table": _table(1.56), "rows": rows},
                          {"table": _table(0.0), "rows": _rows()})
        self.assertEqual(v["json_validity_losses"], [])
        self.assertEqual(v["verdict"], "PASS")

    def test_inconclusive_when_null_noisy(self):
        v = gate.evaluate({"table": _table(50.0), "rows": _rows()},
                          {"table": _table(30.0), "rows": _rows()})
        self.assertEqual(v["verdict"], "INCONCLUSIVE")
        self.assertEqual(v["exit_code"], 2)
        self.assertIsNotNone(v["inconclusive_reason"])

    def test_inconclusive_overrides_fail(self):
        # Null at exactly half the candidate divergence is inconclusive.
        v = gate.evaluate({"table": _table(40.0), "rows": _rows()},
                          {"table": _table(20.0), "rows": _rows()})
        self.assertEqual(v["verdict"], "INCONCLUSIVE")

    def test_quiet_null_with_large_divergence_is_fail_not_inconclusive(self):
        v = gate.evaluate({"table": _table(51.56), "rows": _rows()},
                          {"table": _table(0.0), "rows": _rows()})
        self.assertEqual(v["verdict"], "FAIL")
        self.assertIsNone(v["inconclusive_reason"])

    def test_zero_zero_is_pass_not_inconclusive(self):
        # Degenerate edge: 0 >= half of 0 must not call a quiet run noisy.
        v = gate.evaluate({"table": _table(0.0), "rows": _rows()},
                          {"table": _table(0.0), "rows": _rows()})
        self.assertEqual(v["verdict"], "PASS")

    def test_noisy_null_with_zero_candidate_is_inconclusive(self):
        v = gate.evaluate({"table": _table(0.0), "rows": _rows()},
                          {"table": _table(5.0), "rows": _rows()})
        self.assertEqual(v["verdict"], "INCONCLUSIVE")

    def test_probe_headline_is_fail(self):
        # The probe headline: 51.56% candidate, 0.00% null, 3 tool flips.
        v = gate.evaluate({"table": _table(51.56, flips_cw=3), "rows": _rows()},
                          {"table": _table(0.0), "rows": _rows()})
        self.assertEqual(v["verdict"], "FAIL")
        self.assertEqual(v["exit_code"], 1)
        self.assertEqual(len(v["firing_conditions"]), 2)  # divergence + flips


if __name__ == "__main__":
    unittest.main()
