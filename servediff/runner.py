"""ServeDiff v1: runner.

Hardened from probe/scripts/gen_server.py (server path, primary) and
probe/scripts/gen.py (cli path, cross-check only). Generation settings,
the ChatML prompt builder, and the cli output parser are identical to
the probe; the hardening is: model resolution with sha256 verification,
one fresh server per arm, resume-safe checkpointing, and refusal
instead of a verdict whenever the run is not trustworthy.

Pinned values (SPEC.md sections 3-4): greedy decoding (temperature 0,
seed 0), 128 max tokens, stop at <|im_end|>, context 1024, same ChatML
prompt on both arms. Primary path is llama-server /completion with
cache_prompt: false. The same-path rule is hard: reference, candidate,
and null control all run through the same serving path, or the run is
refused with exit code 3 and no verdict.
"""
import hashlib
import json
import os
import re
import socket
import subprocess
import time
import urllib.request

LLAMA_CPP_COMMIT = "e95426f"
LLAMA_CPP_REPO = "https://github.com/ggml-org/llama.cpp"

TEMP = 0
SEED = 0
MAX_TOKENS = 128
CTX = 1024
THREADS = 4
STOP = ["<|im_end|>"]
REQUEST_TIMEOUT_S = 300
SERVER_READY_TIMEOUT_S = 120

# Pinned demo models (SPEC.md section 4). Sizes are exact byte counts.
KNOWN_MODELS = {
    "qwen2.5-0.5b-instruct-q8_0": {
        "repo": "Qwen/Qwen2.5-0.5B-Instruct-GGUF",
        "filename": "qwen2.5-0.5b-instruct-q8_0.gguf",
        "size_bytes": 675710816,
        "sha256": "ca59ca7f13d0e15a8cfa77bd17e65d24f6844b554a7b6c12e07a5f89ff76844e",
    },
    "qwen2.5-0.5b-instruct-q4_k_m": {
        "repo": "Qwen/Qwen2.5-0.5B-Instruct-GGUF",
        "filename": "qwen2.5-0.5b-instruct-q4_k_m.gguf",
        "size_bytes": 491400032,
        "sha256": "74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db",
    },
}

# Filenames that identify a pinned model even when given as a bare path.
_KNOWN_BY_FILENAME = {v["filename"]: k for k, v in KNOWN_MODELS.items()}


class RefusedError(Exception):
    """The run is refused: no verdict. Exit code 3."""


class ModelInfo:
    def __init__(self, name, path, size_bytes, sha256):
        self.name = name
        self.path = path
        self.size_bytes = size_bytes
        self.sha256 = sha256

    def as_dict(self):
        return {"name": self.name, "path": self.path,
                "size_bytes": self.size_bytes, "sha256": self.sha256}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_file(path, size_bytes, sha256):
    """Verify a model file's size and sha256. Raises RefusedError."""
    actual_size = os.path.getsize(path)
    if size_bytes is not None and actual_size != size_bytes:
        raise RefusedError(
            f"model size mismatch for {path}: expected {size_bytes} bytes, "
            f"got {actual_size}")
    actual_sha = sha256_file(path)
    if sha256 is not None and actual_sha != sha256:
        raise RefusedError(
            f"model sha256 mismatch for {path}: expected {sha256}, got {actual_sha}")
    return actual_sha


def _download(repo, filename, dest_path):
    """Download a public GGUF from Hugging Face (no account)."""
    url = f"https://huggingface.co/{repo}/resolve/main/{filename}"
    req = urllib.request.Request(url, headers={"User-Agent": "servediff/0.1.0"})
    with urllib.request.urlopen(req, timeout=300) as r, open(dest_path, "wb") as f:
        while True:
            chunk = r.read(1 << 20)
            if not chunk:
                break
            f.write(chunk)


def resolve_model(spec, models_dir):
    """Resolve a model spec to a verified local file.

    spec is one of:
    - a local path to a GGUF file (verified against the pinned
      size+sha256 when the filename matches a known model);
    - a known short name (e.g. qwen2.5-0.5b-instruct-q8_0), downloaded
      from Hugging Face into models_dir when absent;
    - "repo:filename" (e.g. Qwen/Qwen2.5-0.5B-Instruct-GGUF:
      qwen2.5-0.5b-instruct-q4_k_m.gguf), downloaded when absent and
      verified when the filename is a known model.
    Returns a ModelInfo. Raises RefusedError on any mismatch.
    """
    os.makedirs(models_dir, exist_ok=True)
    if os.path.isfile(spec):
        name = _KNOWN_BY_FILENAME.get(os.path.basename(spec))
        path = spec
        if name is not None:
            known = KNOWN_MODELS[name]
            verify_file(path, known["size_bytes"], known["sha256"])
            return ModelInfo(name, path, known["size_bytes"], known["sha256"])
        size = os.path.getsize(path)
        return ModelInfo(os.path.basename(path), path, size, sha256_file(path))

    if spec in KNOWN_MODELS:
        known = KNOWN_MODELS[spec]
        path = os.path.join(models_dir, known["filename"])
        if not os.path.isfile(path):
            _download(known["repo"], known["filename"], path)
        verify_file(path, known["size_bytes"], known["sha256"])
        return ModelInfo(spec, path, known["size_bytes"], known["sha256"])

    if ":" in spec:
        repo, filename = spec.split(":", 1)
        path = os.path.join(models_dir, filename)
        if not os.path.isfile(path):
            _download(repo, filename, path)
        known_name = _KNOWN_BY_FILENAME.get(filename)
        if known_name is not None:
            known = KNOWN_MODELS[known_name]
            verify_file(path, known["size_bytes"], known["sha256"])
            return ModelInfo(known_name, path, known["size_bytes"], known["sha256"])
        size = os.path.getsize(path)
        return ModelInfo(filename, path, size, sha256_file(path))

    raise RefusedError(
        f"cannot resolve model {spec!r}: not a local file, a known model "
        f"({', '.join(sorted(KNOWN_MODELS))}), or a repo:filename pair")


def build_prompt(item, systems):
    """ChatML prompt, identical to the probe (probe/scripts/gen.py)."""
    system = systems[item["system"]]
    return (
        "<|im_start|>system\n" + system + "<|im_end|>\n"
        "<|im_start|>user\n" + item["prompt"] + "<|im_end|>\n"
        "<|im_start|>assistant\n"
    )


def get_llama_cpp_commit(src_dir):
    """Short commit of a llama.cpp checkout, or 'unverified'."""
    if not src_dir or not os.path.isdir(os.path.join(src_dir, ".git")):
        return "unverified"
    try:
        out = subprocess.run(
            ["git", "-C", src_dir, "rev-parse", "--short=7", "HEAD"],
            capture_output=True, text=True, timeout=30)
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip()
    except Exception:
        pass
    return "unverified"


def _free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _read_done(out_path):
    done = {}
    if os.path.exists(out_path):
        with open(out_path) as f:
            for line in f:
                line = line.strip()
                if line:
                    rec = json.loads(line)
                    done[rec["id"]] = rec
    return done


def _wait_ready(base, timeout_s=SERVER_READY_TIMEOUT_S):
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        try:
            with urllib.request.urlopen(base + "/health", timeout=5) as r:
                if r.status == 200:
                    body = json.loads(r.read().decode())
                    if body.get("status") == "ok":
                        return True
        except Exception:
            pass
        time.sleep(2)
    return False


def _complete(base, prompt):
    body = json.dumps({
        "prompt": prompt,
        "temperature": TEMP,
        "seed": SEED,
        "n_predict": MAX_TOKENS,
        "stop": STOP,
        "cache_prompt": False,
    }).encode()
    req = urllib.request.Request(
        base + "/completion", data=body,
        headers={"Content-Type": "application/json"}, method="POST")
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT_S) as r:
        data = json.loads(r.read().decode())
    return data, time.time() - t0


def run_server_arm(model_path, items, systems, server_bin, out_path, arm):
    """Run one arm through a fresh llama-server. Returns record dicts.

    Resume-safe: prompt ids already present in out_path are skipped.
    Raises RefusedError if the server never becomes ready.
    """
    done = _read_done(out_path)
    port = _free_port()
    base = f"http://127.0.0.1:{port}"
    log_path = out_path + f".server-{arm}.log"
    cmd = [server_bin, "-m", model_path, "--port", str(port),
           "-c", str(CTX), "-t", str(THREADS), "--log-disable"]
    with open(log_path, "w") as log:
        server = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT)
    try:
        if not _wait_ready(base):
            raise RefusedError(
                f"llama-server did not become ready for arm {arm} "
                f"(model {os.path.basename(model_path)})")
        records = dict(done)
        with open(out_path, "a") as out:
            for item in items:
                if item["id"] in records:
                    continue
                prompt = build_prompt(item, systems)
                try:
                    data, wall = _complete(base, prompt)
                    content = data.get("content", "")
                    timings = data.get("timings", {})
                    rc = 0
                except Exception as e:
                    content, timings, rc, wall = "", {}, -1, 0.0
                    print(f"  {item['id']} ERROR {e}", flush=True)
                rec = {
                    "id": item["id"], "kind": item["kind"], "arm": arm,
                    "model": os.path.basename(model_path),
                    "output": content,
                    "exit_code": rc, "wall_s": round(wall, 2),
                    "prompt_tps": None, "gen_tps": None, "parse_ok": True,
                    "server_timings": timings,
                    "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                }
                out.write(json.dumps(rec) + "\n")
                out.flush()
                records[rec["id"]] = rec
        return records
    finally:
        server.terminate()
        try:
            server.wait(timeout=15)
        except subprocess.TimeoutExpired:
            server.kill()


def parse_stdout(stdout, prompt, user_turn):
    """Extract the completion from llama-cli interactive chrome.

    Identical to the probe (probe/scripts/gen.py). Anchor on the user
    turn, which is always echoed verbatim, then strip an optional
    assistant header and leading newlines. Never return the whole
    stdout on failure: return "" with parse_ok False so bad records
    are visible, not silent.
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


def run_cli_arm(model_path, items, systems, cli_bin, out_path, arm):
    """Run one arm through llama-cli, one process per prompt.

    Cross-check path only (SPEC.md section 4): never mixed into a
    verdict with a server arm. Same semantics as the probe.
    """
    done = _read_done(out_path)
    records = dict(done)
    with open(out_path, "a") as out:
        for item in items:
            if item["id"] in records:
                continue
            prompt = build_prompt(item, systems)
            user_turn = "<|im_start|>user\n" + item["prompt"] + "<|im_end|>"
            cmd = [cli_bin, "-m", model_path, "-p", prompt,
                   "--temp", str(TEMP), "-n", str(MAX_TOKENS),
                   "-c", str(CTX), "-t", str(THREADS),
                   "--no-display-prompt", "--log-disable", "--simple-io",
                   "--single-turn", "--reverse-prompt", "<|im_end|>"]
            t0 = time.time()
            try:
                proc = subprocess.run(cmd, capture_output=True, text=True,
                                      timeout=REQUEST_TIMEOUT_S)
                wall = time.time() - t0
                output, prompt_tps, gen_tps, parse_ok = parse_stdout(
                    proc.stdout, prompt, user_turn)
                stderr, rc = proc.stderr, proc.returncode
            except subprocess.TimeoutExpired:
                output, stderr, rc, wall = "", "TIMEOUT after 300s", -1, 300.0
                prompt_tps, gen_tps, parse_ok = None, None, False
            rec = {
                "id": item["id"], "kind": item["kind"], "arm": arm,
                "model": os.path.basename(model_path),
                "output": output,
                "stderr_tail": stderr[-500:],
                "exit_code": rc, "wall_s": round(wall, 2),
                "prompt_tps": prompt_tps, "gen_tps": gen_tps,
                "parse_ok": parse_ok,
                "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            }
            out.write(json.dumps(rec) + "\n")
            out.flush()
            records[rec["id"]] = rec
    return records


def run_arm(path, model_path, items, systems, bins, out_path, arm):
    """Run one arm on the given serving path ('server' or 'cli')."""
    if path == "server":
        if not bins.get("server"):
            raise RefusedError("no llama-server binary configured for path 'server'")
        return run_server_arm(model_path, items, systems, bins["server"], out_path, arm)
    if path == "cli":
        if not bins.get("cli"):
            raise RefusedError("no llama-cli binary configured for path 'cli'")
        return run_cli_arm(model_path, items, systems, bins["cli"], out_path, arm)
    raise RefusedError(f"unknown serving path {path!r} (want 'server' or 'cli')")


def check_records(records, arm):
    """Refuse the run if any record failed to generate.

    A record with a nonzero exit code or a failed parse is missing
    data, not a divergence: a gate must not verdict on it. Returns the
    list of failing record ids (empty when the arm is clean).
    """
    bad = [r["id"] for r in records.values()
           if r.get("exit_code") != 0 or not r.get("parse_ok", True)]
    if bad:
        raise RefusedError(
            f"arm {arm} has {len(bad)} failed generation(s): "
            + ", ".join(sorted(bad)[:10])
            + (" ..." if len(bad) > 10 else ""))
    return []
