#!/usr/bin/env python3
"""ServeDiff probe: server-based generation driver (throwaway probe script).

The llama-cli interactive path truncates long prompt echoes, which broke
output parsing for the two longest prompts (t04, t10). llama-server's
/completion endpoint returns the completion as clean JSON, with no echo
to parse. Same model, same ChatML prompt, same greedy settings
(temperature 0, 128 tokens, stop at <|im_end|>), cache_prompt off so each
request reprocesses its prompt from scratch (closest match to a fresh
llama-cli process). One fresh server instance per arm.

Usage: python3 gen_server.py <arm>   (arm in ref1, ref2, cand, spec)
Writes outputs/<arm>_server.jsonl (kept separate from the cli files).
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
PROBE = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import gen

SERVER = os.path.join(PROBE, "llama.cpp-src", "build", "bin", "llama-server")
PORT = 18080
BASE = f"http://127.0.0.1:{PORT}"

ARMS = {
    "ref1": {"model": gen.Q8, "extra": []},
    "ref2": {"model": gen.Q8, "extra": []},
    "cand": {"model": gen.Q4, "extra": []},
    "spec": {"model": gen.Q8, "extra": ["--model-draft", gen.Q4]},
}


def wait_ready(timeout_s=120):
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        try:
            with urllib.request.urlopen(BASE + "/health", timeout=5) as r:
                if r.status == 200:
                    body = json.loads(r.read().decode())
                    if body.get("status") == "ok":
                        return True
        except Exception:
            pass
        time.sleep(2)
    return False


def complete(prompt):
    body = json.dumps({
        "prompt": prompt,
        "temperature": 0,
        "seed": 0,
        "n_predict": 128,
        "stop": ["<|im_end|>"],
        "cache_prompt": False,
    }).encode()
    req = urllib.request.Request(
        BASE + "/completion", data=body,
        headers={"Content-Type": "application/json"}, method="POST")
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=300) as r:
        data = json.loads(r.read().decode())
    return data, time.time() - t0


def main():
    arm = sys.argv[1]
    assert arm in ARMS, f"unknown arm {arm}"
    corpus = json.load(open(os.path.join(PROBE, "prompts.json")))
    systems = corpus["systems"]
    items = corpus["prompts"]
    out_path = os.path.join(PROBE, "outputs", f"{arm}_server.jsonl")
    done = set()
    if os.path.exists(out_path):
        with open(out_path) as f:
            for line in f:
                line = line.strip()
                if line:
                    done.add(json.loads(line)["id"])
    print(f"arm={arm} model={ARMS[arm]['model']} already_done={len(done)}/{len(items)}", flush=True)

    cmd = [
        SERVER,
        "-m", ARMS[arm]["model"],
        "--port", str(PORT),
        "-c", gen.CTX,
        "-t", gen.THREADS,
        "--log-disable",
    ] + ARMS[arm]["extra"]
    print("starting server:", " ".join(cmd), flush=True)
    server = subprocess.Popen(cmd, stdout=open(os.path.join(PROBE, "outputs", f"server_{arm}.log"), "w"),
                              stderr=subprocess.STDOUT)
    try:
        if not wait_ready():
            print("server did not become ready", flush=True)
            return 1
        print("server ready", flush=True)
        arm_start = time.time()
        with open(out_path, "a") as out:
            for item in items:
                if item["id"] in done:
                    continue
                prompt = gen.build_prompt(item, systems)
                try:
                    data, wall = complete(prompt)
                    content = data.get("content", "")
                    timings = data.get("timings", {})
                    rc = 0
                except Exception as e:
                    content, timings, rc, wall = "", {}, -1, 0.0
                    print(f"  {item['id']} ERROR {e}", flush=True)
                rec = {
                    "id": item["id"], "kind": item["kind"], "arm": arm,
                    "model": os.path.basename(ARMS[arm]["model"]),
                    "output": content,
                    "exit_code": rc, "wall_s": round(wall, 2),
                    "prompt_tps": None, "gen_tps": None, "parse_ok": True,
                    "server_timings": timings,
                    "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                }
                out.write(json.dumps(rec) + "\n")
                out.flush()
                print(f"  {item['id']} rc={rc} wall={wall:.1f}s out_len={len(content)}", flush=True)
        print(f"arm={arm} done in {time.time() - arm_start:.1f}s wall", flush=True)
    finally:
        server.terminate()
        try:
            server.wait(timeout=15)
        except subprocess.TimeoutExpired:
            server.kill()
    return 0


if __name__ == "__main__":
    sys.exit(main())
