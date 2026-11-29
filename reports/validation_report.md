# ServeDiff v1 — validation report (BK1–BK4)

**Status: validation complete Nov 9, 2026. All four build kills PASS.**
**Cost: $0.** No paid calls, no GPU, no accounts. 17/17 unit tests pass.
Validation run through the shipped CLI (`python3 -m servediff run`),
not the probe scripts.

## Verdict

**PROCEED to publish.** The v1 demo reproduces the probe headline
exactly (not just within tolerance): candidate 51.56% (33/64), null
0/64, 3 tool-call correct→wrong flips, gate run 5.5 min, full run
8.2 min. No kill fired. The next step is the push + tag v0.1.0, which
waits on Yuriy creating the empty public `jurayh/servediff` repo.

## BK1 — reproduce the probe headline: PASS

Demo run (server path, frozen corpus, pinned settings), 2026-11-09
08:20–08:28 UTC:

| Measure | Probe (Nov 7) | Validation (shipped CLI) | Bar |
|---|---|---|---|
| Candidate exact divergence | 51.56% (33/64) | **51.56% (33/64)** | 51.56% ± 5pp |
| Null control | 0/64 (0.00%) | **0/64 (0.00%)** | 0/64 |
| Tool-call correct→wrong flips | 3 | **3** | 3 |
| Gate run (ref + cand) | 4.9 min | **5.5 min (330.0 s)** | ≤ 10 min |

Per-kind candidate divergence matches the probe exactly: factual
6/16 (37.50%), structured JSON 7/16 (43.75%), tool-call 6/16
(37.50%), open-ended 14/16 (87.50%). Correctness 42 → 39, flips
3/0, mean sim 0.844 — all identical to the probe.

Stronger than the bar: all 192 generated outputs (64 prompts × 3
arms) are **byte-identical** to the probe's raw outputs
(`probe/outputs/*_server.jsonl`), verified by direct comparison.
Deviation from the probe headline is 0.00pp, not just within ±5pp.
Zero generation failures in any arm.

Command:

```
python3 -m servediff run \
  --reference probe/models/qwen2.5-0.5b-instruct-q8_0.gguf \
  --candidate probe/models/qwen2.5-0.5b-instruct-q4_k_m.gguf \
  --corpus corpus/prompts.json --path server \
  --out reports/validation \
  --llama-server llama.cpp/build/bin/llama-server \
  --llama-src llama.cpp
```

Verdict of the demo run itself: FAIL (exit 1), as designed — the
demo corpus is a FAIL case (51.56% ≥ 2%), firing on exact divergence
and on the 3 tool-call flips. Raw outputs and reports are in
`reports/validation/` (`ref.jsonl`, `cand.jsonl`, `null.jsonl`,
`report.md`, `report.json`).

## BK2 — same-path enforcement: PASS

Both negative tests refuse with exit code 3, no verdict, no output
directory created:

- (a) Mixed paths (`--path server --candidate-path cli`):
  `REFUSED: same-path rule: reference, candidate, and null must run
  through the same serving path, got {'reference': 'server',
  'candidate': 'cli', 'null': 'server'}` — exit 3.
- (b) Null on a different path (`--path server --null-path cli`):
  same refusal naming the null arm — exit 3.

## BK3 — full gate run time: PASS

Full three-arm run on VM CPU, 64-prompt corpus: **493.0 s = 8.2 min**,
under the 10 min bar. Per-arm generation wall: ref 161.3 s, cand
168.7 s, null 163.0 s. Gate run (ref + cand) 330.0 s = 5.5 min.
(The plan's expectation was ~7.6 min; the run came in at 8.2 min,
still inside the bar.)

## BK4 — the report is the product: PASS

Independent check (`/tmp/check_bk4.py`, run against
`reports/validation/report.md` + `report.json`):

- 33/33 exact-divergent candidate prompts have an attached example
  (prompt, reference output, candidate output), and every example's
  outputs match the scored rows.
- The Markdown and JSON reports agree on every number
  (`servediff.report.check_md_json_agreement` returns no
  disagreements). The CLI also runs this self-check on every run and
  refuses (exit 3) if it ever fails.

## Incident: probe binaries SIGILL on this VM — rebuilt, then verified

The first validation attempt (07:48–07:50 UTC, Nov 9) failed before
any generation: `llama-server did not become ready`.
The probe's `llama.cpp` binaries die with SIGILL (exit 132) on model
load — `--help` and `--version` work, but any model load faults
immediately, in both `llama-server` and `llama-cli`. Root cause: the
probe build used `GGML_NATIVE=ON`, so it was compiled with
`-march=native` for the CPU the VM had on Nov 7; the current VM's
CPU (AMD EPYC 9D64) evidently differs, and the binary executes an
instruction this CPU lacks. The model files are intact (sha256
verified), and the CLI binary is intact (`--version` works).

Fix: rebuilt llama.cpp from source on this machine at the same pinned
commit `e95426f`, using the shipped `scripts/setup_runner.sh`
(`JOBS=2`; the script takes a `JOBS` override, default `nproc`).
Setup wall ~26.5 min: the full `git clone` was slow (~15 min, the
repo's history is large), the build ~11 min. The rebuilt binary runs
the model cleanly, and — the verification that matters — its outputs
are byte-identical to the probe's on all 192 prompts. The probe's
build directory (`probe/llama.cpp-src/`) is untouched; the fresh
build lives in `llama.cpp/` (gitignored, never committed).

## Provenance (validation run)

- Runner: llama.cpp commit `e95426f` (rebuilt on this VM;
  `llama.cpp/build/bin/llama-server`), serving path `server`.
- Models: Qwen2.5-0.5B-Instruct-GGUF, Q8_0 sha256
  `ca59ca7f…` (675,710,816 bytes), Q4_K_M sha256 `74a4da8c…`
  (491,400,032 bytes) — both verified on load.
- Corpus: `corpus/prompts.json`, sha256
  `d839618c8c65b53ec739606071dadcba5c1a071349d5447ab84eda0d7f386f9d`.
- Generation: greedy, temperature 0, seed 0, 128 max tokens, stop
  `<|im_end|>`, context 1024, ChatML, `cache_prompt: false`.
- Gate: FAIL at exact divergence ≥ 2%, any structured-JSON validity
  loss, or any tool-call correct→wrong flip; INCONCLUSIVE if null
  divergence ≥ half the candidate's.
- Unit tests: 17/17 pass (`python3 -m unittest discover -s tests -v`).
- Cost: $0. No paid calls, no GPU, no accounts, no new dependencies
  (stdlib-only Python + the llama.cpp build).

## What remains

- Yuriy creates the empty public `jurayh/servediff` repo (his click).
  Then: push main, verify the remote tree SHA matches local, tag
  `v0.1.0`, verify the tag — the ServeCompact pattern.
