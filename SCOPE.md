# ServeDiff — Scope (desk check)

**Status: scope stage only. No code, no build, no paid calls.**
Written Nov 6, 2026. Next gate: Yuriy's go on this scope (stage 1 of §7).

**Sources.** The definition in §1 is recovered from the "AI Ideas To Build" side
chat, Nov 3, 2026 — the original ServeDiff pitch (assistant message of
17:44 UTC) and the ServeCompact-vs-ServeDiff comparison (17:48 UTC). The
desk check in §4 is web search only, Nov 6, 2026. Nothing here is invented
from the name alone.

## 1. What ServeDiff is (one paragraph)

A serving-configuration integrity harness. The question it answers, in the
Nov 3 wording: *when you flip a serving optimization on, what did it cost
in output behavior?* Same model, same prompts, run across serving
configurations — FP8 vs BF16 quantization, speculative decoding on vs off,
prefix caching on vs off, different backends (vLLM vs SGLang) — reporting
three things per config: output divergence from the baseline (exact-match
rate, semantic similarity on open-ended outputs, structured-output validity,
tool-call accuracy), latency (TTFT, TPOT, P95), and cost per thousand
tokens. The verdict per config is a gate: pass, or "this optimization
changed answers on X% of prompts, here are the examples."

It is a gate, not a leaderboard. That distinction is the Nov 3 rule
(Yuriy: "No benchmarks, linters, etc.") applied to this build: the output
is a pass/fail per config on your own prompts, not a score table ranking
models.

## 2. The problem, and who feels it

Inference benchmarks measure speed *or* quality. Nobody ships the delta
between serving configs as a first-class measurement. A team that flips on
FP8, or swaps backends, or turns on speculative decoding currently learns
what it cost in one of two bad ways: aggregate benchmark scores, or users
reporting wrong answers in production.

Aggregate scores cannot answer the question. Red Hat's W8A8 quantization
write-up (Llama 3.1 8B, lm-eval-harness, MMLU/ARC/HellaSwag/IFEval) found
every benchmark delta smaller than its standard error — MMLU moved
−0.0011 against ±0.0038 — "indistinguishable from noise." And Dutta et
al., "Accuracy is Not All You Need" (arXiv 2407.09141), measured *flips*:
questions whose answer changes correct→incorrect or the reverse between
baseline and compressed model, with substantial flip rates hiding under
unchanged accuracy totals. Averages hide the change; per-prompt paired
divergence is the measurement.

Who feels it:

- **Inference-platform / eval-platform engineers gating a rollout** — the
  Fireworks Evals Platform audience this build was picked for. They sign
  off on a serving change and need proof it didn't change answers.
- **Serving teams** (vLLM/SGLang operators, anyone deploying quantized
  models) validating a quantization or backend change before it reaches
  traffic.
- **Agent developers** whose tool calls or structured outputs break under
  a serving change — the failure mode that is silent until production.

The pain is priced in wrong answers shipped silently, not in points.

## 3. How it differs from ServeCompact — and why it is a separate build

ServeCompact rewrites the **input** (the prompt) before serving, to save
tokens. ServeDiff measures the **output** across serving configurations
without touching the prompt, to price a config change. Different layer,
different question (what did we save vs what did we change), different
artifact (a proxy in the request path vs an offline/CI harness run before
a rollout), different user moment (every request vs a config change).

It is a separate build, not a feature, because a proxy and a harness share
almost no code — one compacts prompts deterministically, the other runs
paired generations and scores divergence — and they serve different users
at different times. Folding it into ServeCompact would bolt a second
product onto the proxy.

The pairing, noted in the Nov 3 comparison and kept as a later step, not
v1: ServeDiff is the gate that could verify ServeCompact's preservation
claims on served models. That story is available only because both tools
are yours; it is not the v1 justification.

## 4. What already exists (desk check, Nov 6, 2026)

The premise holds, but the gap narrowed since Nov 3. The honest picture:

| Tool | What it does | How close, and where ServeDiff still differs |
|---|---|---|
| **quantdiff** (PyPI 0.1.0rc1) | Compares quantized variants of the same model (Ollama tag, GGUF, LM Studio, vLLM) against a higher-precision reference on your own prompts, same greedy decoding; scorecard + USABLE/AVOID verdict; logit metrics (top-1 agreement, KLD); task suites; paired statistics. | **Closest.** Overlap: the quantization axis, the paired method, the verdict. Difference: it answers "which local download to run," not "is this serving config safe to roll out." It does not cover serving-config knobs (speculative decoding, prefix caching, backend swap, KV/chunked-prefill settings), and it is a download picker, not a rollout gate. **If ServeDiff v1 were quantization-only, it would be a me-too.** |
| **modeldiffr** (PyPI 0.9.0, preview) | Audits a base model vs a derivative (fine-tune, quantized build, merge, edited checkpoint): paired deltas with 95% bootstrap intervals, output-divergence KL, 13 standard benchmarks, fingerprinting, signed reports. | Close in spirit (paired delta, statistical rigor). Difference: model-vs-model, not config-vs-config; benchmark-flavored, which is a ruled-out shape here; a heavyweight audit, not a small gate. |
| **promptfoo** (open source; reported as joining OpenAI, Mar 2026) | Runs the same prompts across providers/models with assertions from deterministic string checks to LLM rubrics; side-by-side matrix; cost and latency per provider. | Model/provider comparison for prompt testing, not serving-config comparison of the same model. LLM-graded by default. No per-config gate verdict with divergence examples as its product. |
| **lm-eval-harness pattern** (Red Hat W8A8 post; Arm learning path) | The standard way teams compare base vs quantized today: same tasks, aggregate accuracy, standard errors. | This is the method ServeDiff replaces, not a competitor to it. The Red Hat result itself shows the failure mode: deltas inside noise. |
| **vLLM-Omni output-similarity tool** | Compares a reference diffusion run with a quantized candidate on the same prompt/seed; reports similarity, latency, memory. | Diffusion/image models only. Not LLM serving. |
| **cozy-eval** (PyPI) | Image/video model quantization quality, with paired fidelity plus separate quality instruments. | Methodological cousin only. Its lesson transfers directly: a compile-only **null control consumed the entire LPIPS budget** (0.196–0.249 against 0.25) — a gate without a null control cannot tell signal from noise. ServeDiff's design must include one. |
| **dev.to method post, "Did FP8 make the model dumber?"** (Qwen3-8B, vLLM) | The method as a blog post: 20 prompts, greedy decoding, byte equality → similarity triage → human rubric review. Found 7/20 byte-identical, 9 wording-only, 3 minor regressions, 0 wrong facts; FP8's 1.5x throughput "free for this workload." | Not a tool. This is the method ServeDiff would productize, with the human review replaced by deterministic checks where possible. |

**The remaining gap is threefold:** (a) serving-config axes quantdiff
doesn't touch — speculative decoding, prefix caching, backend swap,
KV/chunked-prefill settings; (b) the agent-workload gate — tool-call
accuracy and structured-output validity as first-class measures; (c) the
rollout-gate shape — CI pass/fail per config, latency + cost in the same
table, examples attached to every failure. If the probe in §5 shows (a)
is empty, the gap closes and the build should stop.

## 5. Riskiest open question, and the cheapest measurement (probe before spike)

**RQ1 — which serving knobs actually move outputs?** This is the question
that can kill the build. Speculative decoding under greedy decoding is
exact by construction (the draft is verified against the target model's
distribution); prefix-cache reuse is exact in exact arithmetic. The knobs
that genuinely move outputs are quantization and backend/kernel numerics.
If the named config axes are mostly divergence-free, "serving-configuration
integrity" collapses to "quantization divergence" — which quantdiff
already covers.

**RQ2 — is the null control quiet?** The same config run twice must
diverge far less than a real config change, or the gate cannot distinguish
a change from run noise (the cozy-eval lesson, §4).

**RQ3 — can two configs of the same model with known, differing knobs run
$0 on this VM?** Checked Nov 6: the VM has no GPU and no Ollama,
llama.cpp, torch, or transformers installed — but it has gcc/make/cmake/
curl/pip and 104 GB free disk, so a CPU runner (llama.cpp build or Ollama
install) is installable at $0. A 0.5–1B model (e.g. Qwen2.5-0.5B-Instruct,
the model quantdiff and modeldiffr use in their examples) runs on 4 vCPUs
/ 7 GB RAM.

**The probe ($0, CPU, no paid calls, throwaway scripts only):**

1. Install a CPU runner (llama.cpp or Ollama); load one small open model
   in two quantization levels (e.g. Q8_0 reference vs Q4_K_M candidate) —
   the axis that should diverge.
2. Fixed prompt set, ~50–100 prompts: factual short answers, structured
   JSON, tool-call-shaped, open-ended. Greedy decoding (temperature 0),
   fixed token cap, same chat template on both arms.
3. Deterministic measures only: byte-exact-match rate; structured-output
   validity (JSON parses + expected keys); tool-call accuracy (name +
   arguments match). String similarity (difflib ratio) is triage only,
   never the verdict.
4. Null control: run the reference config twice; report its divergence on
   the same measures.
5. If the runner supports it, also test one should-be-exact axis
   (speculative decoding on/off, or prefix caching on/off) and record
   whether it diverges at all.
6. Report: per-measure divergence tables, null vs candidate comparison,
   wall-clock runtime.

**Decision rule (pre-registered):** proceed to spec only if candidate
divergence clearly exceeds null noise on at least one deterministic
measure (see K1/K2). If the should-be-exact axes show zero divergence,
they leave the scope — a narrowing, recorded, not a kill. If
quantization shows no divergence either, the gate is vacuous: STOP.

**The v2 lesson, carried over:** no judge model in v1. Semantic
similarity is triage, not verdict. ServeCompact v2 failed exactly here —
a model judging a model, 15% → 49% against an 80% bar across two fix
rounds, at $0.47 and 36–46s median latency. A judge-model comparison is
a separately approved v2, not v1.

## 6. Pre-registered kill criteria

Written **before** the probe and before any build. The bars below do not
move after the numbers land. If a bar is hit, the verdict is STOP or
RESCOPE, not a retune-and-rerun until it passes.

| # | Bar | Verdict if hit |
|---|---|---|
| K1 | On the probe corpus (≥50 prompts), paired divergence between two genuinely different configs is **< 2% exact-match divergence AND zero structured-validity or tool-call differences** | STOP or RESCOPE: the gate would never fire. |
| K2 | Null-control divergence (same config, two runs) is **≥ half the candidate divergence** on the same measures | STOP or RESCOPE: the gate cannot tell a config change from run noise. Rescope options: logit-level measurement (e.g. llama.cpp `llama-perplexity --kl-divergence`) or a larger prompt set. |
| K3 | The v1 demo cannot be produced **$0** — no two runnable configs of the same model with known differing knobs on available hardware, or the full gate run exceeds **10 minutes on VM CPU** for the probe corpus | STOP or RESCOPE: e.g. to a provider-only comparison, with the attribution limit disclosed (providers don't expose which quantization they run). |

**What counts as what.**

- **Probe corpus** = ~50–100 fixed prompts in four kinds (factual short
  answer, structured JSON, tool-call-shaped, open-ended), greedy decoding,
  fixed token cap, same chat template on both arms. Composition is fixed
  before the probe runs.
- **Divergence is reported paired, never as aggregate accuracy alone.**
  Flips are counted separately in both directions (correct→wrong and
  wrong→correct): a config that fixes as many answers as it breaks has
  not "kept accuracy," it has changed behavior.
- **Measured figures and estimates are never printed apart** (the
  ServeCompact meter rule, carried over). Cost per 1k tokens is modeled
  from the provider's rate or a stated local estimate, and labelled as
  such. Latency on VM CPU is indicative only — the deployment hardware is
  where a latency comparison means anything, and the scope says so.
- **Semantic similarity is never the verdict.** It triages divergent
  pairs for review; the gate fires on deterministic measures.

## 7. Staged plan

1. **This scope → Yuriy's go on the scope.** ← THE GATE NOW
2. **Probe ($0, CPU)** as specified in §5 → go/no-go on the probe numbers
   vs K1/K2/K3.
3. **SPEC.md** — exact measures, corpus, config axes, gate thresholds,
   report format → approval.
4. **Build plan + caps** — v1 is $0, deterministic, no model calls, no
   GPU; repo creation is Yuriy's click, tree stays push-ready → approval.
5. **Build v1 → validation vs the kills → publish** (`jurayh/servediff`).

**Out of scope for v1 (not silently added later):** multi-model comparison
(promptfoo/modeldiffr territory); benchmark suites (ruled out Nov 3);
any hosted component; judge-model verdicts (v2, separately approved); the
ServeCompact pairing (named later step, §3).

## Open questions for Yuriy's go

- Is the **agent-workload angle** (tool calls + structured outputs) the
  lead, or the **serving-config breadth** (spec decoding, prefix caching,
  backend swap)? The probe tests both, but the spec will lead with one.
- Is the **K1 bar (2% exact-match divergence)** the right bar for "the
  gate would never fire," or should it be higher?
- If the probe kills the serving-config axes and leaves only quantization:
  is a quantdiff-differentiated build still worth doing, or is that a
  STOP?

## References (desk check, Nov 6, 2026)

- quantdiff — https://pypi.org/project/quantdiff/0.1.0rc1/
- modeldiffr — https://pypi.org/project/modeldiffr/0.9.0/
- promptfoo — https://promptfoo.dev (model-graded metrics:
  https://www.promptfoo.dev/docs/configuration/expected-outputs/model-graded/)
- Red Hat, "Understanding W8A8 INT8 LLM quantization" —
  https://developers.redhat.com/articles/2026/09/14/understanding-w8a8-int8-llm-quantization-accuracy-and-performance-results
- "Did FP8 make the model dumber?" (dev.to) —
  https://dev.to/conatusai/did-fp8-make-the-model-dumber-a-per-prompt-regression-check-for-quantized-serving-595f
- "Quantization Evaluation Methodology, in depth" (KL divergence, flips,
  paired statistics) —
  https://www.aicassindra.com/blogs/quantization/quantization_eval_methodology.html
- vLLM-Omni output-similarity comparison tool —
  https://github.com/liunix61/vllm-omni/blob/HEAD/docs/user_guide/quantization/overview.md
- cozy-eval — https://pypi.org/project/cozy-eval/
- Dutta et al., "Accuracy is Not All You Need," arXiv 2407.09141 (via the
  methodology article above).
- Ideas-chat sources: "AI Ideas To Build," Nov 3, 2026 — the ServeDiff
  pitch and the ServeCompact-vs-ServeDiff comparison; ServeCompact
  KILLS.md (`~/workspace/servecompact/KILLS.md`) for the kill format this
  scope mirrors.
