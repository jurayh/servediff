# ServeDiff probe — report

**Status: probe complete, $0, no paid calls, no product code.**
Run Nov 7, 2026, on this VM (4 vCPUs, ~7.7 GB RAM, no GPU).
Scope: `../SCOPE.md` §5 (probe) and §6 (pre-registered kills K1/K2/K3).
Corpus frozen before any generation; never changed after.

## Verdict in one paragraph

**PROCEED to SPEC.md.** Candidate divergence (Q8_0 vs Q4_K_M) is 51.56%
exact-match on the primary (server) dataset with a 0.00% null control —
the candidate clearly exceeds null noise on every deterministic measure,
which is exactly the §5 decision rule. No kill fired. One scope narrowing
is recorded: speculative decoding is byte-exact (0/64 divergent), so it
leaves the scope, as §5 anticipated. The remaining gap is quantization
plus the agent-workload gate and the rollout-gate shape — the
quantdiff-differentiation question from the scope's open questions is
carried into the spec stage, not decided here.

## Setup (measured; setup time is separate from the K3 gate-run bar)

- Runner: llama.cpp, built from source (ggml-org/llama.cpp, commit
  `e95426f`), `llama-cli` 0.9.0-dev and `llama-server`. No prebuilt
  binaries exist in current releases, so the source build was the path.
  Build log: `outputs/build.log`, `outputs/server_build.log`.
- Models (Hugging Face, public, no account): Qwen2.5-0.5B-Instruct-GGUF.
  Reference Q8_0: 675,710,816 bytes, sha256
  `ca59ca7f13d0e15a8cfa77bd17e65d24f6844b554a7b6c12e07a5f89ff76844e`.
  Candidate Q4_K_M: 491,400,032 bytes, sha256
  `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db`.
  No model substitution was needed.
- Generation settings, identical across arms: greedy decoding
  (temperature 0, seed 0), 128 max tokens, stop at `<|im_end|>`,
  context 1024, 4 threads, same ChatML prompt on both arms.
- Corpus: `prompts.json`, 64 prompts, 16 per kind (factual short answer,
  structured JSON, tool-call-shaped, open-ended), frozen Nov 7 before
  any generation. sha256
  `d839618c8c65b53ec739606071dadcba5c1a071349d5447ab84eda0d7f386f9d`.
- Cost: **$0**. No paid calls, no accounts, no GPU rental. Downloads
  only from GitHub and Hugging Face (public).

### Timing (measured wall clock, UTC)

| Phase | Wall |
|---|---|
| git clone (llama.cpp) | 52 s |
| llama-cli build | 11 min 05 s (17:36:29–17:47:34) |
| GGUF downloads (both) | 3 min 57 s (17:37:12–17:41:09) |
| llama-server build | 2 s (18:22:59–18:23:01; objects already built as cli dependencies) |
| Generation, server path (primary): ref1 143.1 s, ref2 163.7 s, cand 150.8 s, spec 140.5 s | 598.1 s total for 4 arms |
| Generation, cli path (cross-check): ref1 230.2 s, ref2 233.1 s, cand 250.4 s | 713.7 s total for 3 arms |
| **Gate run (ref1 + cand), server path** | **293.9 s = 4.9 min** |
| Gate run (ref1 + cand), cli path | 480.6 s = 8.0 min |
| Total probe wall (17:35–~18:35, incl. debugging below) | ~60 min |

## Primary dataset: server path (complete, clean)

`llama-server` `/completion`, `cache_prompt: false` (each request
reprocesses its prompt from scratch), one fresh server per arm.
All 64 prompts captured on all four arms; zero parse failures.

### Candidate divergence: reference Q8_0 vs candidate Q4_K_M
(`ref1_server` vs `cand_server`, n=64)

| Kind | Exact divergent | Correct ref → cand | Flips c→w | Flips w→c | Mean sim (triage only) |
|---|---|---|---|---|---|
| factual | 6/16 (37.50%) | 16 → 16 | 0 | 0 | 0.895 |
| structured JSON | 7/16 (43.75%) | 16 → 16 | 0 | 0 | 0.955 |
| tool-call | 6/16 (37.50%) | 10 → 7 | 3 | 0 | 0.900 |
| open-ended | 14/16 (87.50%) | — | — | — | 0.626 |
| **ALL** | **33/64 (51.56%)** | **42 → 39** | **3** | **0** | **0.844** |

Correctness definitions (deterministic only): factual = expected answer
(normalized) present in output; JSON = parses and contains all expected
keys; tool-call = tool name plus arguments match (strings compared
case-insensitively after whitespace collapse; numbers numerically).
The 3 flips are all tool-call correct→wrong; no wrong→correct flips
anywhere, so the candidate only loses, never gains.

### Null control: reference run twice
(`ref1_server` vs `ref2_server`, n=64)

| Kind | Exact divergent | Correct run1 → run2 | Flips |
|---|---|---|---|
| factual | 0/16 (0.00%) | 16 → 16 | 0 |
| structured JSON | 0/16 (0.00%) | 16 → 16 | 0 |
| tool-call | 0/16 (0.00%) | 10 → 10 | 0 |
| open-ended | 0/16 (0.00%) | — | 0 |
| **ALL** | **0/64 (0.00%)** | **42 → 42** | **0** |

Mean similarity 1.0 on every kind. The null control is perfectly quiet:
same config twice gives byte-identical output on all 64 prompts.

### Should-be-exact axis: speculative decoding on vs off
(`ref1_server` vs `spec_server`: Q8_0 target, Q4_K_M draft, n=64)

| Kind | Exact divergent | Correct | Flips |
|---|---|---|---|
| ALL | **0/64 (0.00%)** | 42 → 42 | 0 |

Byte-exact on every prompt, every kind. Speculative decoding under
greedy decoding is exact, as the scope predicted. **Per §5, this axis
leaves the scope** — a narrowing, recorded, not a kill.

## Cross-check dataset: llama-cli path

`llama-cli` one process per prompt, same settings. Kept as a cross-check
after the server path replaced it as primary (see the parse incident
below). 62/64 prompts clean on all arms; t04/t10 (the two send_email
prompts) produced no capturable output through the cli interactive path
on any arm (see below).

| Comparison | Exact divergent | Correct | Flips c→w / w→c |
|---|---|---|---|
| ref1 vs cand (Q8_0 vs Q4_K_M) | 40/64 (62.50%) | 38 → 37 | 1 / 0 |
| ref1 vs ref2 (null control) | 0/64 (0.00%) | 38 → 38 | 0 / 0 |

The cli path agrees with the server path on the headline (candidate
divergence far above the K1 bar, null at zero) while differing in the
exact percentage (62.50% vs 51.56%). See the path-sensitivity finding.

## Kill verdicts (bars as pre-registered in SCOPE.md §6; bars did not move)

- **K1 — NOT FIRED.** Bar: candidate divergence < 2% exact-match AND
  zero structured-validity or tool-call differences. Measured:
  51.56% exact-match divergence (server) / 62.50% (cli), with 7/16
  structured-JSON divergent and 6/16 tool-call divergent including 3
  correct→wrong flips. The gate would fire often.
- **K2 — NOT FIRED.** Bar: null-control divergence ≥ half the
  candidate divergence. Measured: null 0.00% vs candidate 51.56%
  (server). 0% is not ≥ 25.78%. The gate cleanly separates a real
  config change from run noise — within one serving path (see below).
- **K3 — NOT FIRED.** Bar: v1 demo cannot be produced $0, or the full
  gate run exceeds 10 min on VM CPU. Measured: produced $0 (see setup);
  gate run (ref1 + cand generation) 4.9 min on the server path, 8.0 min
  on the cli path — both under 10 min.

**Decision rule (§5):** proceed to spec only if candidate divergence
clearly exceeds null noise on at least one deterministic measure.
51.56% vs 0.00% on exact-match, plus structured and tool-call
differences with 3 flips: **proceed to SPEC.md.**

## Findings that constrain the spec

1. **Null control must share the candidate's serving path.** Same model,
   same prompt, same greedy settings, but `llama-cli` vs `llama-server`
   diverge on 41/64 prompts (64.06%) for Q8_0 and 49/64 (76.56%) for
   Q4_K_M — including 16/16 tool-call prompts on both models. The
   mechanism is unconfirmed (suspected tokenization/BOS or batching
   difference between the two invocation paths; not investigated further
   because the verdict does not depend on it). Within either path, the
   null control is 0%. Rule for the spec: reference, candidate, and null
   control all run through the same serving path, or the gate measures
   path noise, not config change.
2. **Speculative decoding is out of scope** (0/64 divergent, §5
   narrowing). Prefix caching was not tested (llama-cli has no usable
   on/off knob for it in this path; the server path was not asked to).
   Backend swap (vLLM vs SGLang) was not tested (no GPU; both need one
   for a meaningful run). The scope's serving-config breadth therefore
   narrows to quantization as the only axis shown to move outputs here.
3. **The quantdiff question is still open, and it is now sharper.**
   The probe proves the quantization axis diverges a lot (51.56%) and
   the null is quiet — so the measurement is real. It does not prove
   ServeDiff differs enough from quantdiff: the differentiators are the
   agent-workload gate (tool-call accuracy, structured-output validity
   as first-class measures — the probe shows these DO move: 3 flips)
   and the rollout-gate shape (CI pass/fail, latency + cost in one
   table). Whether that is enough is the spec stage's question, for
   Yuriy's go, not this probe's.
4. **No judge model was used.** All measures are deterministic;
   difflib similarity is reported as triage only and never gated on.

## Incidents (recorded honestly; the numbers above are post-fix)

1. **Wrong GGUF filenames, then a bad parse — first scoring was wrong.**
   The first model download used capitalized filenames that 404'd (the
   repo uses lowercase `qwen2.5-0.5b-instruct-q8_0.gguf`); fixed and
   re-downloaded with size + sha256 verification. Then the first
   scoring showed a 20.31% null-control divergence concentrated in
   tool-call prompts. Root cause was a harness bug, not model noise:
   my `llama-cli` output parser anchored on the full prompt string,
   but llama-cli's interactive echo drops the trailing assistant
   header for some prompts, so the parse fell back to returning the
   whole stdout — including the per-run timing line, whose numbers
   differ every run. The 20.31% was timing-line text, not model
   output. Fixed the parser to anchor on the user turn, deleted the
   39 affected records (13 per arm), re-ran them. Post-fix null
   control: 0.00% on both paths. The pre-fix score files were
   overwritten by the post-fix runs; the incident is recorded here
   instead of kept as data.
2. **t04/t10 (send_email prompts) never parsed through llama-cli.**
   They reproducibly produced no capturable output through the cli
   interactive path on all arms and in both flag variants tried
   (with and without `--reverse-prompt`, prompt via `-p` and via `-f`).
   Root cause unconfirmed; the cli echo truncates long prompts
   (the raw stdout contains a literal ` ... (truncated)` where the
   user question should continue), and t04/t10 have the longest
   prompts in the corpus. The server path captured them cleanly
   (t04: 93 chars ref / 186 cand; t10: 84 / 170), which is why the
   server dataset is primary. The cli dataset keeps them as empty
   records on all arms (0 flips, counted as exact matches) — they do
   not change any verdict.
3. **One 144 s outlier.** The candidate arm's t04 run through llama-cli
   took 143.9 s (typical: 4–9 s). Cause: CPU/RAM contention from a
   concurrent manual test process running at the same time. No other
   run exceeded 10 s. Not a model or runner property; recorded so the
   wall-clock tables are not misread.

## Files

- `prompts.json` — frozen corpus (64 prompts, 4 kinds × 16)
- `scripts/gen.py` — llama-cli generation driver (fixed parser)
- `scripts/score.py` — deterministic scoring (exact match, JSON
  validity, tool-call accuracy, flips, difflib triage)
- `scripts/gen_server.py` — llama-server generation driver (primary)
- `scripts/run_missing.py`, `scripts/run_missing_f.py` — t04/t10
  re-run attempts (cli path; superseded by the server data)
- `outputs/ref1.jsonl`, `ref2.jsonl`, `cand.jsonl` — cli raw outputs
- `outputs/ref1_server.jsonl`, `ref2_server.jsonl`, `cand_server.jsonl`,
  `spec_server.jsonl` — server raw outputs (primary)
- `outputs/score_*.json` — per-comparison tables with per-prompt rows
- `outputs/setup_times.txt`, `outputs/build.log`,
  `outputs/cmake_config.log`, `outputs/server_build.log` — setup record
- `models/` — the two GGUF files (see sha256 above)
- `llama.cpp-src/` — llama.cpp source (commit `e95426f`) and build

Raw-output file hashes (sha256):
`ref1_server 5033ef8b882c77302b32b7c3453c5f6029b2d64b5a19b9214b8e2fb9a2fbd89d`,
`ref2_server ae7c4845c430ed396d2bb2a498b32dfdca855140a0b951ef6b02c75108e393e7`,
`cand_server cd58f6514f7c571afcda26c9defee6437490d786694af2d7c2dfc6612f4853e3`,
`spec_server 5713a00d28908986d455ed5478431484929e1ada023efe7a58c638bf1fc9b70b`,
`ref1 1fcd5509c2f3934ef8d49ff6ce8245b7880410fe7cb11341ef956acd5db3fcc5`,
`ref2 26cf4e9c94b65b6c3e094dd49b9d5b0bfa1f86cfd178ffdb3ea4e4b8bf5e475c`,
`cand f58eaf294a50f90aa1f765b05dc59e18f19c6173977b4688f596f2c0bc65bd85`.

## What is owed next

SPEC.md (stage 3 of SCOPE.md §7) — exact measures, corpus, config
axes, gate thresholds, report format — for Yuriy's approval. Open
questions carried from the scope: (a) does the agent-workload angle or
the serving-config breadth lead; (b) is the 2% K1 bar right; (c) if the
probe leaves only quantization, is a quantdiff-differentiated build
still worth doing, or is that a STOP. New from this probe: (d) the
same-path rule for null vs candidate; (e) spec decoding is out of
scope; (f) prefix caching and backend swap remain untested (need GPU
for a meaningful backend comparison).
