#!/usr/bin/env python3
"""ServeDiff probe: re-run t04/t10 via llama-cli -f (prompt from file).

The -p path reproducibly produced unparseable output for t04/t10 (rc=0,
empty parsed output) in gen.py and in the no-reverse variant, while a
shell run with -f produced a clean completion. This script uses -f for
just these two prompts on all arms, parsing with the same user-turn
anchor as gen.py. Throwaway probe script.
Usage: python3 run_missing_f.py
"""
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gen

TARGETS = ["t04", "t10"]


def run_one_f(item, systems, arm_cfg):
    prompt = gen.build_prompt(item, systems)
    user_turn = "<|im_start|>user\n" + item["prompt"] + "<|im_end|>"
    prompt_file = f"/tmp/probe_prompt_{item['id']}.txt"
    with open(prompt_file, "w") as f:
        f.write(prompt)
    cmd = [
        gen.LLAMA_CLI,
        "-m", arm_cfg["model"],
        "-f", prompt_file,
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
    corpus = json.load(open(os.path.join(gen.PROBE, "prompts.json")))
    systems = corpus["systems"]
    items = {p["id"]: p for p in corpus["prompts"]}
    for arm in ["ref1", "ref2", "cand"]:
        out_path = os.path.join(gen.PROBE, "outputs", f"{arm}.jsonl")
        rows = [json.loads(l) for l in open(out_path)]
        rows = [r for r in rows if r["id"] not in TARGETS]
        for tid in TARGETS:
            item = items[tid]
            out, err, rc, wall, pt, gt, ok = run_one_f(item, systems, gen.ARMS[arm])
            print(f"{arm} {tid} rc={rc} parse_ok={ok} prompt_tps={pt} out_len={len(out)}", flush=True)
            rows.append({
                "id": tid, "kind": item["kind"], "arm": arm,
                "model": os.path.basename(gen.ARMS[arm]["model"]),
                "output": out, "stderr_tail": err[-500:], "exit_code": rc,
                "wall_s": round(wall, 2), "prompt_tps": pt, "gen_tps": gt,
                "parse_ok": ok, "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "note": "prompt-from-file (-f) rerun",
            })
        rows.sort(key=lambda r: r["id"])
        with open(out_path, "w") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
        print(f"{arm}: rewrote {out_path}", flush=True)


if __name__ == "__main__":
    main()
