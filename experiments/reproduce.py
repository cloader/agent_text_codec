#!/usr/bin/env python3
"""Test whether complete KPA archives beat the smallest recorded baseline per book."""
import argparse
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from measure import ROOT, cases, check, sha

HERE = ROOT / "experiments"
BASELINES = ("ZIP-9", "gzip-9", "bzip2-9", "zstd-19", "xz-6", "xz-9",
             "7z-ultra", "7z-maxfb", "7z-ppmd")


def compare(folder, version, fresh=False):
    with (HERE / "comparison.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    index = {(r["file"], r["algorithm"]): r for r in rows}
    check(len(rows) == len(index), "duplicate measurement")
    total = compressed = best = wins = code = books = 0
    print("book | original B | best recorded setting | baseline B | decoder B | full KPA B | saved B")
    for path, meta in cases(ROOT / "samples"):
        if not meta["url"] or (version == "KPA9" and meta["bytes"] <= 400000):  # Keep the synthetic control separate.
            continue
        name = path.name
        for method in (*BASELINES, version):
            row = index[name, method]
            check(row["verified"] == "True" and row["sha256"] == meta["sha256"]
                  and int(row["original_bytes"]) == meta["bytes"], f"wrong input for {method}: {name}")
        size = lambda m: int(index[name, m]["compressed_bytes"])
        winner = min(BASELINES, key=size)
        baseline = size(winner)
        arc = folder / (path.stem + "." + version.lower())
        measured = arc.stat().st_size
        if not fresh:
            row = index[name, version]
            check(measured == size(version) and sha(arc) == row["archive_sha256"], "wrong archive")
        info = json.loads(subprocess.check_output([sys.executable, "-B", ROOT / "agent_codec.py", "inspect", arc]))
        parts = info["parts_bytes"]
        check(info["version"] == version and info["sha256"] == meta["sha256"]
              and sum(parts.values()) == measured, "inconsistent archive")
        source = (parts["python"] + parts["native_lzma"] if version == "KPA9"
                  else parts["python_z"] + parts["native_z"])
        print(f"{meta['dataset']} | {meta['bytes']} | {winner} | {baseline} | {source} | {measured} | {baseline-measured:+d}")
        books += 1
        total += meta["bytes"]
        best += baseline
        compressed += measured
        wins += measured < baseline
        code += source
    check(books == (7 if version == "KPA9" else 10), "missing public book")
    print(f"books={books} wins={wins} original={total} baseline={best} KPA={compressed} decoder={code}")
    print(f"archive/raw={compressed/total:.3%} saved={best-compressed} relative_saving={1-compressed/best:.3%}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", action="store_true",
                        help="re-encode KPA before comparison, retaining recorded baseline sizes")
    parser.add_argument("--jobs", type=int, default=1)
    parser.add_argument("--format", choices=("KPA9", "KPA5"), default="KPA9")
    parser.add_argument("--offline", action="store_true", help="Linux socket filter for KPA9 reconstruction")
    parser.add_argument("--all-trials", action="store_true", help="repeat all recorded KPA9 searches")
    args = parser.parse_args()
    if args.format == "KPA5" and (args.all_trials or args.offline):
        parser.error("--all-trials and --offline are only available for KPA9")
    if args.all_trials:
        args.rebuild = True
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    with tempfile.TemporaryDirectory() as temp:
        folder = ROOT / "samples/archives" / args.format.lower()
        jobs = ["--jobs", str(args.jobs), "--format", args.format]
        if args.offline:
            jobs.append("--offline")
        if args.rebuild:
            folder = Path(temp) / "run"
            mode = [] if args.format == "KPA5" else ["--all-trials" if args.all_trials else "--replay"]
            subprocess.run([sys.executable, "-B", HERE / "benchmark.py", folder, *jobs, *mode],
                           check=True, stdout=subprocess.DEVNULL)
        command = [sys.executable, "-B", HERE / "verify.py", "--archives", folder, *jobs]
        if args.rebuild:
            command.append("--allow-new")
        # Extract trusted source files from the archive and decode in fresh directories.
        subprocess.run(command, check=True)
        compare(folder, args.format, args.rebuild)


if __name__ == "__main__":
    main()
