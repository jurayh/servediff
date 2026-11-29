# ServeDiff

A serving-configuration integrity harness. When you flip a serving
optimisation on, what did it cost in output behaviour?

ServeDiff answers that as a **gate, not a leaderboard**: same model,
same prompts, two serving configs, one pass/fail verdict per config on
your own prompts, with the divergent examples attached.

v1 is a quantization gate with an agent-workload verdict. It runs a
reference model and a candidate model (for example Q8_0 vs Q4_K_M) on
the same prompts through the same serving path, plus a null control
(the reference run twice), and scores the outputs with deterministic
measures only. No judge model. No benchmark suites.

## Install

Python 3.10+, no pip dependencies (stdlib only). The runner is
llama.cpp, built from source at the pinned commit:

```sh
scripts/setup_runner.sh        # clones ggml-org/llama.cpp at e95426f, builds llama-server + llama-cli
```

Models are never stored in this repo (the demo files are 676 MB and
491 MB, over GitHub's 100 MB limit). The CLI downloads them from
Hugging Face (public, no account) when absent locally and verifies
size + sha256 on load.

## Demo (one command)

```sh
python3 -m servediff run \
  --reference qwen2.5-0.5b-instruct-q8_0 \
  --candidate qwen2.5-0.5b-instruct-q4_k_m \
  --corpus corpus/prompts.json \
  --path server \
  --out reports/demo
```

Or with local model files:

```sh
python3 -m servediff run \
  --reference /path/to/qwen2.5-0.5b-instruct-q8_0.gguf \
  --candidate /path/to/qwen2.5-0.5b-instruct-q4_k_m.gguf \
  --corpus corpus/prompts.json \
  --path server \
  --out reports/demo \
  --llama-server /path/to/llama-server
```

The demo corpus is 64 prompts (16 each: factual short answer,
structured JSON, tool-call-shaped, open-ended), frozen before the
probe ran. Expected result on the demo: **FAIL**, candidate exact
divergence 51.56% (33/64) against a 0/64 null control, with 3
tool-call correct-to-wrong flips — the probe headline, reproduced
through the shipped CLI.

## The gate

Per config, from the paired candidate-vs-reference table plus the null
table:

| Verdict | Condition |
|---|---|
| FAIL | exact-match divergence ≥ 2%, **or** any structured-JSON validity loss, **or** any tool-call correct→wrong flip |
| PASS | none of the above fire |
| INCONCLUSIVE | null divergence ≥ half the candidate divergence (overrides PASS/FAIL) |

Exit codes: 0 PASS, 1 FAIL, 2 INCONCLUSIVE, 3 refused/invalid run.
CI reads the exit code; humans read the report.

One run produces `report.md` + `report.json` in the output directory,
generated from the same scored rows: verdict line first, per-kind
tables and an ALL row for the candidate comparison and the null
control, latency + cost, and an example (prompt, reference output,
candidate output) attached to every divergent prompt that fires the
gate. A FAIL with no attached examples is a broken report.

## Measures (deterministic only)

- **Exact-match divergence** (primary gate measure): byte-identical
  output, yes/no, paired reference vs candidate.
- **Factual correctness**: expected answer (normalised) present in output.
- **Structured-JSON validity**: output parses as JSON and contains all
  expected keys.
- **Tool-call accuracy**: tool name plus arguments match (strings
  compared case-insensitively after whitespace collapse; numbers
  numerically).
- **Flips**, counted separately in both directions: correct→wrong and
  wrong→correct. A config that fixes as many answers as it breaks has
  not "kept accuracy" — it has changed behaviour.
- **String similarity (difflib ratio)**: triage only, never gated on.
- **Latency**: per-request wall time plus gate-run total. Latency on
  VM CPU is indicative only; the report says so. Latency is reported,
  not gated, in v1.
- **Cost**: the demo is $0 (local CPU run, no paid calls). Modelled
  costs are labelled as estimates, never printed apart from measured
  figures.

## The same-path rule

Reference, candidate, and null control **must** run through the same
serving path, or the run is refused with exit code 3 and no verdict.
The probe measured why: same model, same prompts, same greedy
settings, but `llama-cli` vs `llama-server` diverge on 64–77% of
prompts, while the null within either path is 0%. The mechanism is
unconfirmed (suspected tokenization/BOS or batching difference); the
rule enforces the behaviour without needing it. `llama-cli` is kept
as a cross-check path (`--path cli`), never mixed into a verdict.

Generation settings are pinned and identical across arms: greedy
decoding (temperature 0, seed 0), 128 max tokens, stop at
`<|im_end|>`, context 1024, same ChatML prompt. Changing any of
these is a new corpus/settings version, recorded in the report.

## What v1 does not cover

- Prefix caching and backend swap (vLLM vs SGLang): untested, out
  of v1. Speculative decoding is out of scope: byte-exact by
  construction, confirmed 0/64 in the probe.
- Multi-model comparison, benchmark suites, any hosted component,
  judge-model verdicts, the ServeCompact pairing.
- Larger models and user corpora: the v1 demo is a 0.5B model on 64
  prompts. The gate's value there is unproven in v1; the spec claims
  only what the probe measured.

## Layout

```
servediff/        # package: cli, runner, scoring, gate, report
scripts/          # setup_runner.sh (llama.cpp build)
corpus/           # frozen demo corpus (sha256-pinned)
tests/            # gate + report unit tests (no model needed)
probe/            # the $0 CPU probe: report, scripts, raw outputs
SCOPE.md SPEC.md BUILD_PLAN.md   # scope, spec, build plan
```

Run the tests with `python3 -m unittest discover -s tests -v`.

## License

MIT. See LICENSE.
