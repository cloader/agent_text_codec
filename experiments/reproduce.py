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


def compare(folder, fresh=False):
    with (HERE / "comparison.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    index = {(r["file"], r["algorithm"]): r for r in rows}
    check(len(rows) == len(index), "duplicate measurement")
    total = compressed = best = wins = code = books = 0
    print("book | original B | best recorded setting | baseline B | decoder B | full KPA B | saved B")
    for path, meta in cases(ROOT / "samples"):
        if not meta["url"]:  # Keep the synthetic control separate.
            continue
        name = path.name
        for method in (*BASELINES, "KPA5"):
            row = index[name, method]
            check(row["verified"] == "True" and row["sha256"] == meta["sha256"]
                  and int(row["original_bytes"]) == meta["bytes"], f"wrong input for {method}: {name}")
        size = lambda m: int(index[name, m]["compressed_bytes"])
        winner = min(BASELINES, key=size)
        baseline = size(winner)
        arc = folder / (path.stem + ".kpa5")
        measured = arc.stat().st_size
        if not fresh:
            row = index[name, "KPA5"]
            check(measured == size("KPA5") and sha(arc) == row["archive_sha256"], "wrong archive")
        info = json.loads(subprocess.check_output([sys.executable, "-B", ROOT / "agent_codec.py", "inspect", arc]))
        parts = info["parts_bytes"]
        check(info["version"] == "KPA5" and info["sha256"] == meta["sha256"]
              and sum(parts.values()) == measured, "inconsistent archive")
        source = parts["python_z"] + parts["native_z"]
        print(f"{meta['dataset']} | {meta['bytes']} | {winner} | {baseline} | {source} | {measured} | {baseline-measured:+d}")
        books += 1
        total += meta["bytes"]
        best += baseline
        compressed += measured
        wins += measured < baseline
        code += source
    check(books == 10, "missing public book")
    print(f"books={books} wins={wins} original={total} baseline={best} KPA={compressed} decoder={code}")
    print(f"archive/raw={compressed/total:.3%} saved={best-compressed} relative_saving={1-compressed/best:.3%}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rebuild", action="store_true",
                        help="re-encode KPA before comparison, retaining recorded baseline sizes")
    parser.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    with tempfile.TemporaryDirectory() as temp:
        folder = ROOT / "samples/archives/kpa5"
        jobs = ["--jobs", str(args.jobs)]
        if args.rebuild:
            folder = Path(temp) / "run"
            subprocess.run([sys.executable, "-B", HERE / "benchmark.py", folder, *jobs],
                           check=True, stdout=subprocess.DEVNULL)
        command = [sys.executable, "-B", HERE / "verify.py", "--archives", folder, *jobs]
        if args.rebuild:
            command.append("--allow-new")
        # Extract trusted source files from the archive and decode in fresh directories.
        subprocess.run(command, check=True)
        compare(folder, args.rebuild)


if __name__ == "__main__":
    main()
