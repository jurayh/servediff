"""ServeDiff v1: gate thresholds and verdicts (SPEC.md section 6).

Per config, from the paired candidate-vs-reference table plus the null
table:

- FAIL if any of: (i) exact-match divergence >= 2% (the K1 bar, kept
  as the v1 fire threshold); (ii) any structured-JSON validity loss (a
  prompt valid under the reference and invalid under the candidate);
  (iii) any tool-call correct->wrong flip.
- PASS if none of the above fire.
- INCONCLUSIVE (overrides PASS/FAIL) if the null control is noisy:
  null divergence >= half the candidate divergence on the same
  measures (the K2 bar, carried over as a verdict guard).

Validity here means the output parses as JSON (scoring.extract_json),
not the full correctness measure (parses + all expected keys): a
prompt can parse yet miss a key, which is a correctness loss, not a
validity loss.

Edge case, decided here and recorded: when both candidate and null
divergence are 0%, the K2 formula (null >= half candidate) would read
0 >= 0 and call a perfectly quiet run inconclusive. That is wrong: a
null that diverged on nothing is quiet, not noisy. INCONCLUSIVE
therefore requires the null divergence to be nonzero as well as at
least half the candidate's. The probe numbers (51.56% vs 0.00%) do
not hit this edge; it matters for user corpora where a config changes
nothing.

Exit codes (SPEC.md section 6): 0 PASS, 1 FAIL, 2 INCONCLUSIVE,
3 refused/invalid run (raised by the CLI, not here).
"""
from .scoring import extract_json

DIVERGENCE_THRESHOLD_PCT = 2.0

EXIT_PASS = 0
EXIT_FAIL = 1
EXIT_INCONCLUSIVE = 2
EXIT_REFUSED = 3


def _validity_losses(rows):
    """Count structured-JSON prompts valid under arm A and invalid under B."""
    losses = []
    for r in rows:
        if r["kind"] != "structured_json":
            continue
        valid_a = extract_json(r["out_a"]) is not None
        valid_b = extract_json(r["out_b"]) is not None
        if valid_a and not valid_b:
            losses.append(r["id"])
    return losses


def evaluate(candidate, null):
    """Decide the verdict from two scored comparisons.

    candidate / null: score_pair results (candidate = ref vs cand,
    null = ref vs ref-rerun). Returns a dict with verdict, the firing
    conditions named, the counts behind them, and the exit code.
    """
    cand_all = candidate["table"]["ALL"]
    null_all = null["table"]["ALL"]
    cand_pct = cand_all["exact_divergence_pct"]
    null_pct = null_all["exact_divergence_pct"]

    firing = []
    if cand_pct >= DIVERGENCE_THRESHOLD_PCT:
        firing.append(
            f"exact-match divergence {cand_pct:.2f}% >= {DIVERGENCE_THRESHOLD_PCT:.0f}%")
    losses = _validity_losses(candidate["rows"])
    if losses:
        firing.append(
            f"structured-JSON validity loss on {len(losses)} prompt(s): "
            + ", ".join(losses))
    tool_flips = candidate["table"]["tool_call"]["flips_correct_to_wrong"]
    if tool_flips:
        firing.append(f"{tool_flips} tool-call correct->wrong flip(s)")

    inconclusive = null_pct > 0 and null_pct >= 0.5 * cand_pct
    inconclusive_reason = None
    if inconclusive:
        inconclusive_reason = (
            f"null divergence {null_pct:.2f}% >= half the candidate "
            f"divergence {cand_pct:.2f}% (null is noisy)")

    if inconclusive:
        verdict, code = "INCONCLUSIVE", EXIT_INCONCLUSIVE
    elif firing:
        verdict, code = "FAIL", EXIT_FAIL
    else:
        verdict, code = "PASS", EXIT_PASS

    return {
        "verdict": verdict,
        "exit_code": code,
        "firing_conditions": firing,
        "inconclusive_reason": inconclusive_reason,
        "candidate_divergence_pct": cand_pct,
        "null_divergence_pct": null_pct,
        "json_validity_losses": losses,
        "tool_call_flips_cw": tool_flips,
    }
