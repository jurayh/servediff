# ServeDiff — SPEC.md (v1)

**Status: APPROVED by Yuriy Nov 8, 2026, as written.**
Written Nov 7, 2026, after the $0 CPU probe returned PROCEED.
Approved as written, including its recommendations: agent-workload
leads (§2, §10a), the 2% K1 bar stays (§6, §10b), and build rather
than STOP on the quantdiff-differentiation question (§2, §10c).
Approval authorises the build plan (stage 4), not the build itself.

**Sources.** `SCOPE.md` (desk check + pre-registered kills K1/K2/K3, Nov 6)
and `probe/PROBE_REPORT.md` (probe run Nov 7, $0, no paid calls).
Every number below is copied from the probe report, not re-estimated.

## 0. Thesis

When you flip a serving optimisation on, what did it cost in output
behaviour? ServeDiff answers that as a **gate, not a leaderboard**: same
model, same prompts, two serving configs, one pass/fail verdict per
config on your own prompts, with the divergent examples attached.

The probe proved the measurement is real: Qwen2.5-0.5B-Instruct Q8_0 vs
Q4_K_M diverged on 33/64 prompts (51.56% exact-match) with a 0/64
(0.00%) null control, including 3 tool-call correct→wrong flips and
none the other way. The gate would fire, and it would fire on signal,
not noise — provided reference, candidate, and null all run through
the same serving path (see §4).

## 1. Goals and non-goals

Goals:

- G1. A per-config PASS / FAIL / INCONCLUSIVE verdict on the user's
  own prompts, from deterministic measures only. No judge model.
- G2. The agent-workload gate leads: tool-call accuracy and
  structured-output validity are first-class measures, not an
  afterthought. (Scope open question (a), answered: agent-workload
  leads; serving-config breadth is secondary — see §2.)
- G3. A null control in every run, through the same serving path as
  the candidate. A gate that cannot tell change from noise is worse
  than no gate (the cozy-eval lesson, SCOPE.md §4).
- G4. Rollout-gate shape: CI-usable exit code, latency + cost in the
  same table, every failure carrying its examples.
- G5. Reproduce the probe numbers on the probe corpus before
  claiming anything (validation gate BK1, §8).

Non-goals (not silently added later): multi-model comparison
(promptfoo/modeldiffr territory); benchmark suites (ruled out Nov 3);
any hosted component; judge-model verdicts (a separately approved v2,
not v1 — the ServeCompact v2 lesson); the ServeCompact pairing
(named later step, SCOPE.md §3); prefix caching and backend swap
(see §2, parked with reasons).

## 2. Config axes — what v1 covers, what it does not, and why

The probe narrowed the scope, and this spec records the narrowing
instead of re-litigating it:

| Axis | v1 status | Evidence |
|---|---|---|
| Quantization (e.g. Q8_0 vs Q4_K_M) | **In.** The only axis shown to move outputs. | Probe: 51.56% exact divergence, 3 tool-call flips. |
| Speculative decoding on/off | **Out.** Byte-exact by construction, confirmed. | Probe: 0/64 divergent on every kind. Leaves the scope per SCOPE.md §5 — a narrowing, not a kill. |
| Prefix caching on/off | **Out of v1, untested.** No usable on/off knob in the llama.cpp path used by the probe. | Not tested; do not claim anything about it. A v2 axis if a runner exposes the knob. |
| Backend swap (vLLM vs SGLang) | **Out of v1, untested.** Needs a GPU for a meaningful run; the VM has none. | Not tested; do not claim anything about it. |
| KV / chunked-prefill settings | **Out of v1.** No probe evidence either way. | Parked; same treatment as prefix caching. |

Consequence for scope open question (a): the agent-workload angle
leads, because serving-config breadth collapsed to one proven axis.
The spec does not pretend v1 is a broad serving-config survey; it is
a quantization gate with an agent-workload verdict, built so new axes
can be added as config pairs later without changing the measures.

Scope open question (c) — is a quantization-only remainder, given
quantdiff, still worth building, or a STOP? **Recommendation: build.**
quantdiff (PyPI 0.1.0rc1) covers the quantization axis and the paired
method, so a quantization-only ServeDiff that only reported a scorecard
would be a me-too. The differentiation is the three things quantdiff
does not do, all of which the probe showed are real: (i) tool-call
accuracy and structured-output validity as first-class gate measures —
the probe's 3 flips are exactly the failure mode that matters to agent
developers and that aggregate accuracy hides; (ii) the same-path null
control as a verdict guard (INCONCLUSIVE when the null is noisy, §6);
(iii) the rollout-gate shape — CI pass/fail per config, latency +
cost in one table, examples attached to every failure. If Yuriy
disagrees with this recommendation, the honest alternative is STOP
here, with the probe report kept as the record. The spec does not
decide it; his approval of this spec does.

## 3. Corpus (v1 demo)

- The v1 demo corpus is the frozen probe corpus, unchanged:
  `probe/prompts.json`, 64 prompts, 16 per kind (factual short answer,
  structured JSON, tool-call-shaped, open-ended), sha256
  `d839618c8c65b53ec739606071dadcba5c1a071349d5447ab84eda0d7f386f9d`.
  Frozen Nov 7 before any generation; never changed after.
- The runner also accepts a user-supplied corpus in the same JSON
  schema (`meta` + `prompts[]` with `id`, `kind`, `prompt`,
  `expected`, `system`). A user corpus is reported with its own sha256
  in the report; the demo corpus stays the validation corpus (§8).
- Generation settings, identical across arms (pinned from the probe):
  greedy decoding (temperature 0, seed 0), 128 max tokens, stop at
  `<|im_end|>`, context 1024, same ChatML prompt on both arms.
  Changing any of these is a new corpus/settings version, recorded in
  the report — settings are never silently different between arms.

## 4. Runner and the same-path rule

- v1 runner: llama.cpp, built from source (probe used commit
  `e95426f`; the build pins the commit it was validated against and
  records it in the report). Primary path is `llama-server`
  `/completion` with `cache_prompt: false`, one fresh server per arm —
  the probe's primary dataset. `llama-cli` is kept as a cross-check
  path only, never mixed into one verdict.
- **Same-path rule (hard, from the probe).** Reference, candidate,
  and null control all run through the same serving path, or the run
  is refused. The probe measured why: same model, same prompts, same
  greedy settings, but `llama-cli` vs `llama-server` diverge on 41/64
  prompts (64.06%) for Q8_0 and 49/64 (76.56%) for Q4_K_M, including
  16/16 tool-call prompts on both models, while the null within either
  path is 0%. Mechanism unconfirmed (suspected tokenization/BOS or
  batching difference); the spec does not need the mechanism, it needs
  the rule. The runner enforces it: a run whose arms use different
  paths exits with an error, not a verdict.
- Models (v1 demo, pinned from the probe): Qwen2.5-0.5B-Instruct-GGUF.
  Reference Q8_0, sha256
  `ca59ca7f13d0e15a8cfa77bd17e65d24f6844b554a7b6c12e07a5f89ff76844e`;
  candidate Q4_K_M, sha256
  `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db`.
  The runner verifies sizes + sha256 on load and refuses a
  substitution without a recorded corpus/settings change.
- Parser rule, from the probe incident: outputs are parsed by
  anchoring on the user turn, never by falling back to whole stdout
  (the first scoring's 20.31% "null divergence" was a timing line
  leaking into the output through that fallback — a harness bug, not
  model noise; fixed in the probe, and the fix is a v1 requirement).

## 5. Measures (deterministic only)

Per prompt, per arm, scored exactly as in the probe:

- **Exact-match divergence** (primary gate measure): byte-identical
  output, yes/no, paired reference vs candidate.
- **Factual correctness**: expected answer (normalised) present in
  output.
- **Structured-JSON validity**: output parses as JSON and contains
  all expected keys.
- **Tool-call accuracy**: tool name plus arguments match (strings
  compared case-insensitively after whitespace collapse; numbers
  numerically).
- **Flips, counted separately in both directions**: correct→wrong and
  wrong→correct. A config that fixes as many answers as it breaks has
  not "kept accuracy" — it has changed behaviour. The probe's
  candidate only lost (3 c→w, 0 w→c); the report must show both
  directions even when one is zero.
- **String similarity (difflib ratio)**: triage only, never gated on.
  It ranks divergent pairs for review; it never changes a verdict.
- **Latency**: per-request wall time on the serving path used, plus
  gate-run total. VM CPU latency is indicative only — the deployment
  hardware is where a latency comparison means anything, and the
  report says so. Latency is reported in v1, not gated (no latency
  bar — see §6).
- **Cost**: modelled cost per 1k tokens from the provider's rate, or a
  stated local estimate, labelled as such. Measured figures and
  estimates are never printed apart (the ServeCompact meter rule).
  The v1 demo itself is $0 (local CPU run, no paid calls).

No judge model anywhere in v1. Semantic similarity is triage, not
verdict.

## 6. Gate thresholds (proposed — approval of this spec sets them)

Per config, from the paired candidate-vs-reference table plus the
null table:

- **FAIL** if any of: (i) exact-match divergence ≥ 2% — the K1 bar
  from the scope, kept as the v1 fire threshold (scope open question
  (b), answered: keep 2%; it is the bar for "the gate would never
  fire", and the probe's 51.56% clears it by an order of magnitude);
  (ii) any structured-JSON validity loss (a prompt valid under the
  reference and invalid under the candidate); (iii) any tool-call
  correct→wrong flip.
- **PASS** if none of the above fire.
- **INCONCLUSIVE** (overrides PASS/FAIL) if the null control is noisy:
  null divergence ≥ half the candidate divergence on the same
  measures — the K2 bar, carried over as a verdict guard. The probe's
  null was 0.00% against 51.56%, so the demo run is not
  inconclusive; the guard exists for user corpora and new configs.
- Latency and cost are reported, not gated, in v1. A latency bar
  would be meaningless on VM CPU and is a v2 question for deployment
  hardware.
- Exit code: 0 for PASS, 1 for FAIL, 2 for INCONCLUSIVE, 3 for a
  refused/invalid run (mixed paths, sha mismatch, corpus changed
  after freezing). CI reads the exit code; humans read the report.

## 7. Report format

One run produces one report (Markdown + JSON with the same numbers):

- Verdict line first: PASS / FAIL / INCONCLUSIVE, with the firing
  condition named.
- Per-kind table (factual / structured JSON / tool-call / open-ended)
  and an ALL row: exact divergent n/N, correctness ref → cand,
  flips c→w / w→c — the probe report's tables, as the format.
- Null-control table alongside, same shape, same path.
- Latency + cost table in the same report.
- **Every failure carries its examples**: for each divergent prompt
  that fires the gate, the report attaches the prompt, the reference
  output, and the candidate output. A FAIL with no attached examples
  is a broken report (validation gate BK4, §8).
- Provenance block: model ids + sha256, runner commit, corpus sha256,
  generation settings, serving path, gate thresholds used, run
  timestamps, raw-output file hashes (as in the probe report).
- The JSON report is the machine-readable form; the Markdown is the
  human-readable form. They are generated from the same scored rows —
  the two must never disagree.

## 8. Validation — pre-registered v1 build kills

Written before the build; the bars do not move after the numbers land.

| # | Bar | Verdict if hit |
|---|---|---|
| BK1 | The v1 demo does not reproduce the probe headline on the frozen corpus and pinned settings: candidate exact divergence 51.56% (33/64) ±5pp on the server path, null 0/64, 3 tool-call c→w flips, gate run ≤10 min | STOP or fix the runner: the build does not measure what the probe measured. |
| BK2 | Same-path rule not enforced: the runner produces a verdict from mixed serving paths, or the null control is run on a different path from the candidate | STOP: the gate would measure path noise, not config change. |
| BK3 | Full gate run (reference + candidate + null) exceeds 10 min on VM CPU for the 64-prompt corpus | STOP or RESCOPE: the K3 bar from the scope, carried over. (Probe gate run, ref + cand only, was 4.9 min on the server path.) |
| BK4 | A FAIL verdict is produced with no attached divergent examples, or the Markdown and JSON reports disagree on any number | STOP: the report is the product; a bare fail is not a gate. |

Validation is $0, deterministic, no paid calls, no GPU — the same
shape as the probe. The v1 demo is the probe re-run through the
shipped runner, not a new experiment.

## 9. Build shape (for the build-plan stage, not this spec's approval)

- Harden the probe scripts (`probe/scripts/gen_server.py`,
  `probe/scripts/score.py`) into a small CLI — one command to run a
  config pair against a corpus and emit the report. No new model
  downloads for the demo (models already in `probe/models/`).
- Repo: public `jurayh/servediff`, created empty by Yuriy (same
  pattern as ServeCompact: his click, Levko pushes and verifies from
  GitHub's side, tag v0.1.0). Repo creation is a build-plan-stage
  step, not approved by this spec.
- Estimated build cost: $0. No paid model API use, no GPU, no new
  candidate families. The only open cost question is Yuriy's time to
  create the repo.

## 10. Open questions — settled here, or left for Yuriy's call

- (a) Lead angle: **agent-workload leads** (recommendation, §2).
  If he wants serving-config breadth to lead instead, the spec needs
  a rewrite, because breadth has one proven axis.
- (b) K1 bar (2%): **keep** (recommendation, §6).
- (c) Quantization-only vs quantdiff: **build** (recommendation, §2),
  on the three differentiators. The alternative is STOP here.
- (d) Same-path rule: **hard requirement** (§4) — not a question,
  a probe finding.
- (e) Speculative decoding: **out of scope** (probe: 0/64).
- (f) Prefix caching / backend swap: **untested, out of v1** (§2).
  A v2 axis needs a runner that exposes the knob (prefix caching)
  or a GPU (backend swap); neither is claimed here.

## 11. What approval of this spec authorises — and what it does not

Approval authorises: the build plan stage (stage 4 of SCOPE.md §7)
— repo creation, CLI hardening, validation against BK1–BK4 — with its
own caps presented before any build starts. It does not authorise:
any paid model API use (none is needed); any judge-model verdict;
any claim about prefix caching or backend swap; or the ServeCompact
pairing. The spec, like the scope, is the document Yuriy approves;
the build is a separate go after it.
