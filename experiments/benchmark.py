#!/usr/bin/env python3
"""Measure the public command line on a manifest of unmodified local files."""
import argparse
import csv
import json
from pathlib import Path
import sys
import tempfile
import time

from measure import ROOT, batch, check, receipt, run, sha, verify


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("destination", type=Path)
    p.add_argument("--source", type=Path, default=ROOT / "samples")
    p.add_argument("--manifest", type=Path, default=ROOT / "samples/manifest.json")
    p.add_argument("--format", choices=("KPA9", "KPA5"), default="KPA9")
    p.add_argument("--jobs", type=int, default=1)
    p.add_argument("--stages", nargs="+", choices=("encode", "decode"), default=("encode", "decode"))
    p.add_argument("--offline", action="store_true", help="filter sockets during KPA9 verification")
    modes = p.add_mutually_exclusive_group()
    modes.add_argument("--replay", action="store_true", help="retrain the recorded public winners")
    modes.add_argument("--all-trials", action="store_true", help="retest the recorded public candidates")
    modes.add_argument("--quick", action="store_true", help="try a smaller set of candidates")
    a = p.parse_args()
    if a.jobs < 1:
        p.error("--jobs must be positive")
    if a.format != "KPA9" and (a.replay or a.all_trials or a.quick or a.offline):
        p.error("search settings and --offline require KPA9")
    folder = a.destination.resolve()
    folder.mkdir(parents=True, exist_ok=True)
    cli = [sys.executable, "-B", ROOT / "agent_codec.py"]
    offline = ["--offline"] if a.offline else []
    jobs = []
    seen = set()
    for meta in json.loads(a.manifest.read_text()):
        name = meta.get("file") or meta["dataset"] + ".txt"
        check(name == Path(name).name and Path(name).stem not in seen, "duplicate or invalid filename")
        seen.add(Path(name).stem)
        if a.format == "KPA9" and meta["bytes"] <= 400000:
            continue
        src = (a.source / name).resolve()
        check(src.stat().st_size == meta["bytes"] and sha(src) == meta["sha256"], name)
        jobs.append((src, meta))
    check(jobs, "no eligible input")
    references = {}
    plans = {}
    if a.replay or a.all_trials:
        references = {r["file"]: r for r in json.loads((ROOT / "experiments/kpa9.json").read_text())}
        if a.all_trials:
            with (ROOT / "experiments/kpa9-trials.csv").open(encoding="utf-8-sig", newline="") as stream:
                for row in csv.DictReader(stream):
                    check(row["sha256"] == references[row["file"]]["sha256"], "trial input mismatch")
                    plans.setdefault(row["file"], []).append([row["recipe"], row["model"]])

    def encode_one(job):
        src, meta = job
        path = folder / (src.stem + "." + a.format.lower())
        args = [*cli, "compress", src, path, "--format", a.format, *offline]
        if a.quick:
            args.append("--quick")
        with tempfile.TemporaryDirectory() as tmp:
            if references:
                winner = references.get(src.name)
                check(winner and winner["sha256"] == meta["sha256"], "no matching recorded experiment")
                if a.replay:
                    args.extend(["--recipe", winner["recipe"], "--model", winner["model"]])
                else:
                    plan = Path(tmp) / "plan.json"
                    plan.write_text(json.dumps({"initial": plans[src.name]}))
                    args.extend(["--plan", plan])
            output, seconds, rss = run(args)
        row = json.loads(output)
        check(row["sha256"] == meta["sha256"] and row["original_bytes"] == meta["bytes"], "wrong input")
        check(row["compressed_bytes"] == path.stat().st_size == sum(row["parts"].values()), "accounting")
        check(sha(path) == row["archive_sha256"], "archive hash")
        # Timings here cover the entire CLI call, including KPA9's candidate verification.
        row.update(file=src.name, cli_encode_seconds=seconds, cli_encode_rss_kib=rss)
        receipt(folder, src.stem + ".encoded", row)

    def decode_one(job):
        src, meta = job
        path = folder / (src.stem + "." + a.format.lower())
        row = json.loads((folder / (src.stem + ".encoded.json")).read_text())
        check(row["sha256"] == meta["sha256"] and row["archive_sha256"] == sha(path), "archive changed")
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "restored"
            _, seconds, rss = run([*cli, "decompress", path, dest, *offline], cwd=tmp)
            verify(src, dest, meta["sha256"])
        row.update(cli_decode_seconds=seconds, cli_decode_rss_kib=rss, verified=True)
        receipt(folder, src.stem, row)

    for stage in a.stages:
        start = time.monotonic()
        batch(jobs, encode_one if stage == "encode" else decode_one, a.jobs)
        print("batch", stage, round(time.monotonic() - start, 4), flush=True)


if __name__ == "__main__":
    main()
