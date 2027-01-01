#!/usr/bin/env python3
"""Measure the cost of each applicable representation on the same small inputs."""
import argparse
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from measure import ROOT, cases, check, sha, verify


def run():
    cli = [sys.executable, "-B", ROOT / "agent_codec.py"]
    for src, meta in cases(ROOT / "samples"):
        if meta["bytes"] > 400000:
            continue
        # No filename switches. Try the numeric template only on the synthetic control.
        profiles = ["model", "micro"]
        if meta["bytes"] <= 65536:
            profiles.append("page")
        if not meta["url"]:
            profiles.append("repeat")
        for profile in profiles:
            with tempfile.TemporaryDirectory() as tmp:
                archive = Path(tmp) / "a.kpa"
                out = Path(tmp) / "output"
                stats = json.loads(subprocess.check_output(
                    [*cli, "compress", src, archive, "--format", "KPA5", "--profile", profile]))
                subprocess.run([*cli, "decompress", archive, out], check=True, stdout=subprocess.DEVNULL)
                verify(src, out, meta["sha256"])
                parts = stats["parts"]
                size = archive.stat().st_size
                check(stats["profile"] == profile and sum(parts.values()) == stats["compressed_bytes"] == size,
                      "incorrect archive accounting")
                check(sha(archive) == stats["archive_sha256"], "archive checksum")
                yield dict(file=src.name, original_bytes=meta["bytes"], profile=profile, **parts,
                           compressed_bytes=size, sha256=meta["sha256"], archive_sha256=sha(archive), verified=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output file exists")
    rows = list(run())
    with args.output.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for row in rows:
        print(row["file"], row["profile"], row["compressed_bytes"])
