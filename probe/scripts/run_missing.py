#!/usr/bin/env python3
"""ServeDiff probe: re-run t04/t10 without --reverse-prompt (throwaway probe script).

t04/t10 (the two send_email prompts) reproducibly produced empty output
through the llama-cli interactive path in gen.py (rc=0, empty stdout parse).
This variant drops --reverse-prompt and relies on the model's EOS
(<|im_end|>) to stop, then parses with the same user-turn anchor.
Writes records in the same JSONL format as gen.py.
Usage: python3 run_missing.py <arm>
"""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen

TARGETS = ["t04", "t10"]


def run_one_noreverse(item, systems, arm_cfg):
    prompt = gen.build_prompt(item, systems)
    user_turn = "<|im_start|>user\n" + item["prompt"] + "<|im_end|>"
    cmd = [
        gen.LLAMA_CLI,
        "-m", arm_cfg["model"],
        "-p", prompt,
        "--temp", gen.TEMP,
        "-n", gen.MAX_TOKENS,
        "-c", gen.CTX,
        "-t", gen.THREADS,
        "--no-display-prompt",
        "--log-disable",
        "--simple-io",
        "--single-turn",
    ] + arm_cfg["extra"]
    t0 = time.time()
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    wall = time.time() - t0
    output, prompt_tps, gen_tps, parse_ok = gen.parse_stdout(proc.stdout, prompt, user_turn)
    return output, proc.stderr, proc.returncode, wall, prompt_tps, gen_tps, parse_ok


def main():
    arm = sys.argv[1]
    assert arm in gen.ARMS
    corpus = json.load(open(os.path.join(gen.PROBE, "prompts.json")))
    systems = corpus["systems"]
    items = {p["id"]: p for p in corpus["prompts"]}
    out_path = os.path.join(gen.PROBE, "outputs", f"{arm}.jsonl")
    rows = [json.loads(l) for l in open(out_path)]
    rows = [r for r in rows if r["id"] not in TARGETS]
    for tid in TARGETS:
        item = items[tid]
        out, err, rc, wall, pt, gt, ok = run_one_noreverse(item, systems, gen.ARMS[arm])
        print(f"{tid} rc={rc} parse_ok={ok} prompt_tps={pt} out_len={len(out)}", flush=True)
        rows.append({
            "id": tid, "kind": item["kind"], "arm": arm,
            "model": os.path.basename(gen.ARMS[arm]["model"]),
            "output": out, "stderr_tail": err[-500:], "exit_code": rc,
            "wall_s": round(wall, 2), "prompt_tps": pt, "gen_tps": gt,
            "parse_ok": ok, "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "note": "no-reverse-prompt rerun",
        })
    rows.sort(key=lambda r: r["id"])
    with open(out_path, "w") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")
    print(f"{arm}: rewrote {out_path} with {len(rows)} records", flush=True)


if __name__ == "__main__":
    main()
