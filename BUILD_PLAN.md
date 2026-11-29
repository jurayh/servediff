# ServeDiff — Build plan (stage 4)

**Status: plan for Yuriy's approval. No build, no repo, no paid calls.**
Written Nov 8, 2026, after Yuriy approved SPEC.md as written in the main
chat (agent-workload leads, 2% K1 bar stays, build on the
quantdiff-differentiation question). This plan is the stage-4 gate in
`SCOPE.md` §7: approval here authorises the build (stage 5). The build
does not start until this plan is approved.

**Sources.** `SPEC.md` (v1, approved Nov 8) and
`probe/PROBE_REPORT.md` (probe run Nov 7, $0, PROCEED, no kills fired).
Every number below is copied from the spec or the probe report, not
re-estimated.

## 0. Caps — read first

- **Cost: $0 total.** No paid Model API use, no GPU, no GPU rental,
  no accounts, no new candidate families.
- **No new model downloads for the demo.** The two GGUF files are
  already in `probe/models/` (Qwen2.5-0.5B-Instruct-GGUF, Q8_0 and
  Q4_K_M, sha256-verified by the probe). The shipped CLI fetches from
  Hugging Face only when a model is not already present locally, and
  verifies sha256 on load either way.
- **No judge model.** All measures deterministic, as in the probe.
  Semantic similarity stays triage-only, never gated on.
- **No new dependencies.** Stdlib-only Python plus llama.cpp built
  from source at the pinned commit. No pip installs.
- **No claims beyond the spec.** Nothing about prefix caching or
  backend swap (untested, out of v1); no ServeCompact pairing; no
  multi-model comparison; no benchmark suites.
- **Time cap.** Full gate run (reference + candidate + null) ≤ 10 min
  on VM CPU for the 64-prompt corpus (BK3). The llama.cpp build
  (~11 min in the probe) is setup, not gate time, and is not counted
  against it.
- **The only open cost is Yuriy's time** to create the repo (step 1).

## 1. What gets built

One small CLI that hardens the probe scripts into a shippable tool:

- `probe/scripts/gen_server.py` (llama-server generation driver) →
  the runner: starts one fresh `llama-server` per arm, same serving
  path for every arm, pinned generation settings, output parsing
  anchored on the user turn.
- `probe/scripts/score.py` (deterministic scoring) → the scorer and
  gate: exact-match divergence, factual correctness, structured-JSON
  validity, tool-call accuracy, flips in both directions, difflib
  triage, thresholds, exit codes, and the Markdown + JSON reports
  generated from the same scored rows.

One command runs a config pair against a corpus and emits the report:

```
servediff run --reference <model> --candidate <model> \
  --corpus <prompts.json> --path server --out <dir>
```

The CLI resolves each model by local path or Hugging Face id, verifies
size + sha256 on load, and refuses a substitution without a recorded
corpus/settings change. A run whose arms use different serving paths
exits with code 3 and no verdict (BK2).

## 2. Repo and layout

- Repo: public `jurayh/servediff`, created **empty** by Yuriy (his
  click; no README, license, or gitignore from GitHub, or the push
  collides). Same pattern as ServeCompact: he creates, Levko pushes
  and verifies from GitHub's side, tag `v0.1.0` only after validation
  passes (step 5).
- Proposed description (paste-ready):
  `Serving-config integrity harness: same model, same prompts, two configs, one pass/fail gate — with the divergent examples attached.`
  Suggested topics: `llm`, `evals`, `quantization`, `llama-cpp`.
- Layout (all inside the repo; nothing from `probe/` is copied
  blindly, the scripts are hardened into the package):

```
servediff/
  __init__.py        # __version__ = "0.1.0"
  __main__.py        # `python -m servediff` entry
  cli.py             # argument parsing, exit codes
  runner.py          # llama-server arms, same-path enforcement, sha256 checks
  scoring.py         # deterministic measures, flips, triage
  gate.py            # thresholds, PASS/FAIL/INCONCLUSIVE, exit codes
  report.py          # Markdown + JSON from the same scored rows
scripts/
  setup_runner.sh    # clone llama.cpp at the pinned commit, build llama-server
corpus/
  prompts.json       # frozen demo corpus (sha256 d839618c…), unchanged
tests/
  test_gate.py       # threshold + exit-code unit tests (no model needed)
  test_report.py     # MD/JSON agreement test on fixed scored rows
README.md            # what it is, install, one-command demo, gate table
LICENSE              # MIT, contributors
```

- **Models are never committed.** The two GGUF files (676 MB and
  491 MB) exceed GitHub's 100 MB file limit and cannot be pushed.
  The repo carries no `models/` directory; the CLI downloads from
  Hugging Face (public, no account) when a model is absent locally
  and verifies sha256. The validation run reuses the local copies in
  `probe/models/`.
- **llama.cpp is never committed either.** `scripts/setup_runner.sh`
  clones `ggml-org/llama.cpp` at the pinned commit `e95426f` (the
  commit the probe validated against) and builds `llama-server`;
  the build records its commit in the report. No prebuilt binaries
  are used.

## 3. Pinned values (copied from SPEC.md §3–§4, not re-decided)

- Corpus: `probe/prompts.json`, 64 prompts, 16 per kind, sha256
  `d839618c8c65b53ec739606071dadcba5c1a071349d5447ab84eda0d7f386f9d`.
- Models: Qwen2.5-0.5B-Instruct-GGUF. Reference Q8_0, sha256
  `ca59ca7f13d0e15a8cfa77bd17e65d24f6844b554a7b6c12e07a5f89ff76844e`.
  Candidate Q4_K_M, sha256
  `74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db`.
- Runner: llama.cpp commit `e95426f`; primary path `llama-server`
  `/completion` with `cache_prompt: false`, one fresh server per arm.
  `llama-cli` stays a cross-check path only, never mixed into a
  verdict.
- Generation: greedy decoding (temperature 0, seed 0), 128 max
  tokens, stop at `<|im_end|>`, context 1024, same ChatML prompt on
  both arms.
- Gate: FAIL if exact-match divergence ≥ 2%, or any structured-JSON
  validity loss, or any tool-call correct→wrong flip. PASS if none
  fire. INCONCLUSIVE (overrides PASS/FAIL) if null divergence ≥ half
  the candidate divergence. Exit codes: 0 PASS, 1 FAIL,
  2 INCONCLUSIVE, 3 refused/invalid run.

## 4. Steps, in order

1. **Yuriy creates the empty public repo** `jurayh/servediff`
   (description above, or his own wording). This is the only step
   that is his click.
2. **Levko builds the tree locally** at `~/workspace/servediff/`
   (the scope, spec, and probe stay in place; the package, CLI,
   setup script, tests, README, and LICENSE are added): harden the
   two probe scripts into the package in §2, keeping the probe's
   scoring semantics byte-for-byte where the spec pins them.
3. **Levko pushes main and verifies from GitHub's side** that the
   remote tree SHA matches the local tree exactly (the ServeCompact
   pattern: contents-API first file on an empty repo, then the
   push helper, then ref + commit verification). No tag yet.
4. **Levko runs validation (BK1–BK4, §5)** on the VM, $0, against
   the frozen corpus and the local model copies. Any kill hit stops
   the line per its verdict; the tag does not go up and Yuriy is
   told which bar fired with the numbers.
5. **On validation pass: tag `v0.1.0`** and verify the tag points at
   the pushed commit. Report back to Yuriy with the validation
   numbers and the live repo link.

## 5. Validation — BK1–BK4, exact procedure

Written before the build in SPEC.md §8; the bars do not move after
the numbers land. Validation is $0, deterministic, no paid calls,
no GPU.

- **BK1 — reproduce the probe headline.** Run the v1 demo through
  the shipped CLI (not the probe scripts) on the frozen corpus with
  pinned settings, server path. Expected: candidate exact divergence
  51.56% (33/64) ± 5pp, null 0/64, 3 tool-call correct→wrong flips,
  gate run (ref + cand) ≤ 10 min. The demo is a FAIL case by design
  (51.56% ≥ 2%), which is what exercises BK4. If the headline does
  not reproduce: STOP or fix the runner — the build does not measure
  what the probe measured.
- **BK2 — same-path enforcement, negative tests.** (a) Attempt a
  run with arms on different serving paths (one cli arm, one server
  arm): the CLI must refuse with exit code 3 and produce no verdict.
  (b) Attempt a null control on a different path from the candidate:
  same refusal. Any verdict from a mixed-path run hits BK2: STOP.
- **BK3 — full gate run time.** Time the full three-arm run
  (reference + candidate + null) on VM CPU for the 64-prompt corpus.
  Must be ≤ 10 min. (Probe expectation: ref + cand 4.9 min on the
  server path; the null arm adds ~2.7 min, so ~7.6 min total.)
- **BK4 — the report is the product.** On the demo FAIL run:
  (a) every divergent prompt that fires the gate has its examples
  attached (prompt, reference output, candidate output); a FAIL with
  no attached examples hits BK4. (b) A programmatic check compares
  the Markdown and JSON reports on every number; any disagreement
  hits BK4. Verdict if hit: STOP.

## 6. What approval of this plan authorises — and what it does not

Approval authorises: the build in §4 (repo creation, CLI hardening,
validation against BK1–BK4, publish on validation pass), at the caps
in §0. It does not authorise: any paid Model API use (none is
needed); any judge-model verdict; any claim about prefix caching or
backend swap; the ServeCompact pairing; any change to the frozen
corpus, the pinned models, the pinned settings, or the gate
thresholds — a change to any of those is a new corpus/settings
version, recorded in the report, not a silent edit.

## 7. Open points and risks (recorded, not blocking)

- The cli-vs-server divergence mechanism is unconfirmed (suspected
  tokenization/BOS or batching difference). The plan does not need
  the mechanism: the same-path rule (§1, BK2) enforces the
  behaviour. If the build finds a mixed-path run cannot be refused
  cleanly, that is a BK2 hit, not a redesign.
- The llama.cpp source build took ~11 min in the probe. It is setup
  time, done once, and is not counted against the BK3 gate-run bar.
- The v1 demo corpus is 64 prompts on a 0.5B model. The gate's value
  on larger models and user corpora is unproven in v1; the spec
  claims only what the probe measured, and the report says so.
