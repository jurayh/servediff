"""ServeDiff v1: command-line interface.

One command runs a config pair against a corpus and emits the report:

    servediff run --reference <model> --candidate <model> \\
        --corpus <prompts.json> --path server --out <dir>

Exit codes (SPEC.md section 6): 0 PASS, 1 FAIL, 2 INCONCLUSIVE,
3 refused/invalid run (mixed paths, sha mismatch, corpus changed
after freezing, failed generations).
"""
import argparse
import json
import os
import shutil
import sys
import time

from . import __version__
from . import gate as gate_mod
from . import report as report_mod
from . import runner
from . import scoring

DEMO_CORPUS_NAME = "ServeDiff probe corpus v1"
DEMO_CORPUS_SHA256 = ("d839618c8c65b53ec739606071dadcba5c1a071349d5447ab84eda0d7f386f9d")

GENERATION_DESC = ("greedy, temperature 0, seed 0, 128 max tokens, "
                   "stop <|im_end|>, context 1024, ChatML")
GATE_THRESHOLDS_DESC = ("FAIL if exact divergence >= 2%, any "
                        "structured-JSON validity loss, or any tool-call "
                        "correct->wrong flip; INCONCLUSIVE if null "
                        "divergence >= half the candidate divergence")


def _load_corpus(path):
    with open(path, "rb") as f:
        raw = f.read()
    sha = runner.sha256_file(path)
    corpus = json.loads(raw.decode())
    for key in ("meta", "systems", "prompts"):
        if key not in corpus:
            raise runner.RefusedError(f"corpus {path} missing top-level key {key!r}")
    if not isinstance(corpus["prompts"], list) or not corpus["prompts"]:
        raise runner.RefusedError(f"corpus {path} has no prompts")
    for item in corpus["prompts"]:
        for key in ("id", "kind", "prompt", "system"):
            if key not in item:
                raise runner.RefusedError(
                    f"corpus prompt {item.get('id', '?')} missing key {key!r}")
        if item["kind"] not in scoring.KINDS:
            raise runner.RefusedError(
                f"corpus prompt {item['id']} has unknown kind {item['kind']!r}")
        if item["system"] not in corpus["systems"]:
            raise runner.RefusedError(
                f"corpus prompt {item['id']} has unknown system {item['system']!r}")
        if item["kind"] == "factual" and "expected" not in item:
            raise runner.RefusedError(f"factual prompt {item['id']} missing 'expected'")
        if item["kind"] == "structured_json" and "expected_keys" not in item:
            raise runner.RefusedError(
                f"structured_json prompt {item['id']} missing 'expected_keys'")
        if item["kind"] == "tool_call" and (
                "expected_tool" not in item or "expected_args" not in item):
            raise runner.RefusedError(
                f"tool_call prompt {item['id']} missing 'expected_tool'/'expected_args'")
    if corpus["meta"].get("name") == DEMO_CORPUS_NAME and sha != DEMO_CORPUS_SHA256:
        raise runner.RefusedError(
            "frozen demo corpus changed after freezing: "
            f"sha256 {sha} != pinned {DEMO_CORPUS_SHA256}")
    return corpus, sha


def _find_binary(explicit, env_name, prog, fallback_rel):
    if explicit:
        return explicit
    if os.environ.get(env_name):
        return os.environ[env_name]
    found = shutil.which(prog)
    if found:
        return found
    if fallback_rel and os.path.isfile(fallback_rel):
        return fallback_rel
    return None


def _derive_src_dir(server_bin):
    """llama.cpp source dir from a .../build/bin/llama-server path."""
    if not server_bin:
        return None
    parts = os.path.normpath(server_bin).split(os.sep)
    if len(parts) >= 3 and parts[-2] == "bin" and parts[-3] == "build":
        return os.sep.join(parts[:-3])
    return None


def _arm_latency(records):
    walls = [r["wall_s"] for r in records.values()]
    total = sum(walls)
    return {"wall_s": round(total, 1),
            "mean_request_s": round(total / len(walls), 2) if walls else 0.0,
            "n": len(walls)}


def run_command(args):
    started = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    t_start = time.time()
    paths = {
        "reference": args.reference_path or args.path,
        "candidate": args.candidate_path or args.path,
        "null": args.null_path or args.path,
    }
    if len(set(paths.values())) != 1:
        raise runner.RefusedError(
            "same-path rule: reference, candidate, and null must run "
            f"through the same serving path, got {paths}")
    serving_path = paths["reference"]

    corpus, corpus_sha = _load_corpus(args.corpus)
    items, systems = corpus["prompts"], corpus["systems"]
    reference = runner.resolve_model(args.reference, args.models_dir)
    candidate_model = runner.resolve_model(args.candidate, args.models_dir)

    bins = {
        "server": _find_binary(args.llama_server, "SERVEDIFF_LLAMA_SERVER",
                               "llama-server", "llama.cpp/build/bin/llama-server"),
        "cli": _find_binary(args.llama_cli, "SERVEDIFF_LLAMA_CLI",
                            "llama-cli", "llama.cpp/build/bin/llama-cli"),
    }
    if serving_path == "server" and not bins["server"]:
        raise runner.RefusedError("no llama-server binary found (use --llama-server)")
    if serving_path == "cli" and not bins["cli"]:
        raise runner.RefusedError("no llama-cli binary found (use --llama-cli)")
    src_dir = args.llama_src or _derive_src_dir(bins["server"])
    runner_commit = runner.get_llama_cpp_commit(src_dir)

    os.makedirs(args.out, exist_ok=True)
    out_paths = {
        "ref": os.path.join(args.out, "ref.jsonl"),
        "cand": os.path.join(args.out, "cand.jsonl"),
        "null": os.path.join(args.out, "null.jsonl"),
    }
    print(f"servediff {__version__}  path={serving_path} "
          f"reference={reference.name} candidate={candidate_model.name} "
          f"corpus={len(items)} prompts", flush=True)

    ref_records = runner.run_arm(
        serving_path, reference.path, items, systems, bins,
        out_paths["ref"], "ref")
    print(f"  ref arm done: {len(ref_records)} records", flush=True)
    cand_records = runner.run_arm(
        serving_path, candidate_model.path, items, systems, bins,
        out_paths["cand"], "cand")
    print(f"  cand arm done: {len(cand_records)} records", flush=True)
    null_records = runner.run_arm(
        serving_path, reference.path, items, systems, bins,
        out_paths["null"], "null")
    print(f"  null arm done: {len(null_records)} records", flush=True)

    runner.check_records(ref_records, "ref")
    runner.check_records(cand_records, "cand")
    runner.check_records(null_records, "null")

    candidate = scoring.score_pair(ref_records, cand_records, items, "ref", "cand")
    null = scoring.score_pair(ref_records, null_records, items, "ref", "null")
    verdict = gate_mod.evaluate(candidate, null)
    examples = report_mod.collect_examples(candidate, null, verdict["verdict"])

    lat_arms = {"ref": _arm_latency(ref_records),
                "cand": _arm_latency(cand_records),
                "null": _arm_latency(null_records)}
    latency = {
        "arms": lat_arms,
        "gate_run_s": round(lat_arms["ref"]["wall_s"] + lat_arms["cand"]["wall_s"], 1),
        "total_wall_s": round(time.time() - t_start, 1),
    }
    cost = {"usd": 0.0,
            "basis": "local CPU run, no paid calls; $0 measured spend"}
    provenance = {
        "reference": reference.as_dict(),
        "candidate": candidate_model.as_dict(),
        "runner": f"llama-server ({bins['server']})" if serving_path == "server"
                  else f"llama-cli ({bins['cli']})",
        "runner_commit": runner_commit,
        "serving_path": serving_path,
        "corpus_name": corpus["meta"].get("name", "?"),
        "corpus_sha256": corpus_sha,
        "generation": GENERATION_DESC,
        "gate_thresholds": GATE_THRESHOLDS_DESC,
        "started_utc": started,
        "finished_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "raw_output_hashes": report_mod.raw_output_hashes({
            "ref": out_paths["ref"],
            "cand": out_paths["cand"],
            "null": out_paths["null"],
        }),
    }
    report = report_mod.build_report(verdict, candidate, null, latency,
                                     cost, provenance, examples)
    md_path = os.path.join(args.out, "report.md")
    json_path = os.path.join(args.out, "report.json")
    with open(md_path, "w") as f:
        f.write(report_mod.render_markdown(report))
    with open(json_path, "w") as f:
        f.write(report_mod.render_json(report))

    problems = report_mod.check_md_json_agreement(
        report_mod.render_markdown(report), report)
    if problems:
        raise runner.RefusedError(
            "report self-check failed (markdown/JSON disagreement): "
            + "; ".join(problems))

    print(f"verdict: {verdict['verdict']} (exit {verdict['exit_code']})", flush=True)
    for cond in verdict["firing_conditions"]:
        print(f"  fires: {cond}", flush=True)
    if verdict["inconclusive_reason"]:
        print(f"  {verdict['inconclusive_reason']}", flush=True)
    print(f"candidate divergence: "
          f"{candidate['table']['ALL']['exact_divergence_pct']:.2f}% "
          f"({candidate['table']['ALL']['exact_divergent']}/{candidate['table']['ALL']['n']}), "
          f"null: {null['table']['ALL']['exact_divergence_pct']:.2f}%", flush=True)
    print(f"gate run: {latency['gate_run_s']:.1f}s, "
          f"full run (3 arms): "
          f"{lat_arms['ref']['wall_s'] + lat_arms['cand']['wall_s'] + lat_arms['null']['wall_s']:.1f}s",
          flush=True)
    print(f"report: {md_path}  {json_path}", flush=True)
    return verdict["exit_code"]


def build_parser():
    parser = argparse.ArgumentParser(
        prog="servediff",
        description="Serving-config integrity harness: same model, same "
                    "prompts, two configs, one pass/fail gate.")
    parser.add_argument("--version", action="version",
                        version=f"%(prog)s {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="run a config pair against a corpus")
    run.add_argument("--reference", required=True,
                     help="reference model: local path, known short name, "
                          "or repo:filename")
    run.add_argument("--candidate", required=True,
                     help="candidate model: local path, known short name, "
                          "or repo:filename")
    run.add_argument("--corpus", required=True, help="prompts.json corpus file")
    run.add_argument("--path", choices=["server", "cli"], default="server",
                     help="serving path for all arms (default: server)")
    run.add_argument("--reference-path", choices=["server", "cli"],
                     help="per-arm path override (any mismatch refuses the run)")
    run.add_argument("--candidate-path", choices=["server", "cli"],
                     help="per-arm path override (any mismatch refuses the run)")
    run.add_argument("--null-path", choices=["server", "cli"],
                     help="per-arm path override (any mismatch refuses the run)")
    run.add_argument("--out", required=True, help="output directory for reports")
    run.add_argument("--models-dir", default=os.path.expanduser("~/.cache/servediff/models"),
                     help="directory for downloaded models")
    run.add_argument("--llama-server", help="path to the llama-server binary")
    run.add_argument("--llama-cli", help="path to the llama-cli binary")
    run.add_argument("--llama-src", help="llama.cpp source dir (for the commit)")
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "run":
            return run_command(args)
        parser.error(f"unknown command {args.command}")
        return 2
    except runner.RefusedError as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return gate_mod.EXIT_REFUSED
    except FileNotFoundError as e:
        print(f"REFUSED: missing file: {e}", file=sys.stderr)
        return gate_mod.EXIT_REFUSED
    except ValueError as e:
        print(f"REFUSED: {e}", file=sys.stderr)
        return gate_mod.EXIT_REFUSED
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return gate_mod.EXIT_REFUSED


if __name__ == "__main__":
    raise SystemExit(main())
