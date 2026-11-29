#!/usr/bin/env python3
"""ServeDiff probe: generation driver (throwaway probe script, not product code).

Runs llama-cli per prompt per arm, checkpointing to outputs/<arm>.jsonl.
Resume-safe: prompt ids already present in the arm file are skipped.
Usage: python3 gen.py <arm>   (arm in ref1, ref2, cand, spec)
"""
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
PROBE = os.path.dirname(HERE)
LLAMA_CLI = os.path.join(PROBE, "llama.cpp-src", "build", "bin", "llama-cli")
MODELS = os.path.join(PROBE, "models")
Q8 = os.path.join(MODELS, "qwen2.5-0.5b-instruct-q8_0.gguf")
Q4 = os.path.join(MODELS, "qwen2.5-0.5b-instruct-q4_k_m.gguf")

# Fixed generation settings, identical across arms (scope §5).
TEMP = "0"
MAX_TOKENS = "128"
CTX = "1024"
THREADS = "4"

ARMS = {
    "ref1": {"model": Q8, "extra": []},                      # reference, Q8_0
    "ref2": {"model": Q8, "extra": []},                      # null control: reference run twice
    "cand": {"model": Q4, "extra": []},                      # candidate, Q4_K_M
    "spec": {"model": Q8, "extra": ["--model-draft", Q4]},   # should-be-exact: speculative decoding on
}


def build_prompt(item, systems):
    system = systems[item["system"]]
    return (
        "<|im_start|>system\n" + system + "<|im_end|>\n"
        "<|im_start|>user\n" + item["prompt"] + "<|im_end|>\n"
        "<|im_start|>assistant\n"
    )


def parse_stdout(stdout, prompt, user_turn):
    """Extract the completion from llama-cli interactive chrome.

    stdout layout: banner + commands + '> ' + echoed prompt + completion +
    '[ Prompt: ... | Generation: ... ]' + 'Exiting...'.
    The echo is unreliable as a search needle: llama-cli drops the trailing
    assistant header from the echo for some prompts (observed on tool-call
    prompts), so the full prompt string is not always present. Anchor on
    the user turn instead, which is always echoed verbatim, then strip an
    optional assistant header and leading newlines. Never return the whole
    stdout on failure: return "" with parse_ok False so bad records are
    visible, not silent.
    """
    idx = stdout.find(user_turn)
    if idx == -1:
        return "", None, None, False
    rest = stdout[idx + len(user_turn):]
    rest = rest.lstrip("\n")
    hdr = "<|im_start|>assistant"
    if rest.startswith(hdr):
        rest = rest[len(hdr):].lstrip("\n")
    m = re.search(r"\[ Prompt:\s*([\d.]+) t/s \| Generation:\s*([\d.]+) t/s \]", rest)
    prompt_tps = float(m.group(1)) if m else None
    gen_tps = float(m.group(2)) if m else None
    if m:
        rest = rest[:m.start()]
    else:
        j = rest.find("Exiting...")
        if j != -1:
            rest = rest[:j]
    return rest.strip(), prompt_tps, gen_tps, True


def run_one(item, systems, arm_cfg):
    prompt = build_prompt(item, systems)
    user_turn = "<|im_start|>user\n" + item["prompt"] + "<|im_end|>"
    cmd = [
        LLAMA_CLI,
        "-m", arm_cfg["model"],
        "-p", prompt,
        "--temp", TEMP,
        "-n", MAX_TOKENS,
        "-c", CTX,
        "-t", THREADS,
        "--no-display-prompt",
        "--log-disable",
        "--simple-io",
        "--single-turn",
        "--reverse-prompt", "<|im_end|>",
    ] + arm_cfg["extra"]
    t0 = time.time()
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    wall = time.time() - t0
    output, prompt_tps, gen_tps, parse_ok = parse_stdout(proc.stdout, prompt, user_turn)
    return output, proc.stderr, proc.returncode, wall, prompt_tps, gen_tps, parse_ok


def main():
    arm = sys.argv[1]
    assert arm in ARMS, f"unknown arm {arm}, choose from {sorted(ARMS)}"
    with open(os.path.join(PROBE, "prompts.json")) as f:
        corpus = json.load(f)
    systems = corpus["systems"]
    items = corpus["prompts"]

    out_path = os.path.join(PROBE, "outputs", f"{arm}.jsonl")
    done = set()
    if os.path.exists(out_path):
        with open(out_path) as f:
            for line in f:
                line = line.strip()
                if line:
                    done.add(json.loads(line)["id"])
    print(f"arm={arm} model={ARMS[arm]['model']} already_done={len(done)}/{len(items)}", flush=True)
    arm_start = time.time()
    with open(out_path, "a") as out:
        for item in items:
            if item["id"] in done:
                continue
            try:
                stdout, stderr, rc, wall, prompt_tps, gen_tps, parse_ok = run_one(item, systems, ARMS[arm])
            except subprocess.TimeoutExpired:
                stdout, stderr, rc, wall, prompt_tps, gen_tps, parse_ok = "", "TIMEOUT after 300s", -1, 300.0, None, None, False
            rec = {
                "id": item["id"],
                "kind": item["kind"],
                "arm": arm,
                "model": os.path.basename(ARMS[arm]["model"]),
                "output": stdout,
                "stderr_tail": stderr[-500:],
                "exit_code": rc,
                "wall_s": round(wall, 2),
                "prompt_tps": prompt_tps,
                "gen_tps": gen_tps,
                "parse_ok": parse_ok,
                "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            }
            out.write(json.dumps(rec) + "\n")
            out.flush()
            print(f"  {item['id']} rc={rc} wall={wall:.1f}s out_len={len(stdout)}", flush=True)
    print(f"arm={arm} done in {time.time() - arm_start:.1f}s wall", flush=True)


if __name__ == "__main__":
    main()
