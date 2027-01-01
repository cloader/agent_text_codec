#!/usr/bin/env python3
"""Reconstruct public samples with only the archive, trusted hashes and common runtime."""
import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile

from measure import ROOT, batch, cases, check, run, sha, verify
from independent import independent


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archives", type=Path)
    p.add_argument("--source", type=Path, default=ROOT / "samples")
    p.add_argument("--format", choices=("KPA9", "KPA5"), default="KPA9")
    p.add_argument("--jobs", type=int, default=1)
    p.add_argument("--offline", action="store_true", help="limit network access during KPA9 decoding")
    p.add_argument("--allow-new", action="store_true", help="validate a newly created archive of a known input")
    a = p.parse_args()
    if a.jobs < 1:
        p.error("--jobs must be positive")
    if a.offline and a.format != "KPA9":
        p.error("--offline requires KPA9")
    version = a.format.lower()
    folder = (a.archives or ROOT / "samples/archives" / version).resolve()
    records = json.loads((ROOT / "experiments" / (version + ".json")).read_text())
    receipts = {row["file"]: row for row in records}
    jobs = [(src, meta) for src, meta in cases(a.source)
            if version == "kpa5" or meta["bytes"] > 400000]
    check(len(records) == len(receipts) == len(jobs) > 0, "missing or duplicate receipts")

    if version == "kpa5":
        sys.path.insert(0, str(ROOT / "legacy/kpa5"))
        from recover import extract
    elif a.allow_new:
        sys.path.insert(0, str(ROOT / "src"))
        from framing import open_checked

    def one(job):
        src, meta = job
        archive = folder / (src.stem + "." + version)
        row = receipts[src.name]
        check(meta["sha256"] == row["sha256"] and row["verified"], "receipt/input mismatch")
        pin = row["archive_sha256"]
        if not a.allow_new:
            check(sha(archive) == pin and archive.stat().st_size == row["compressed_bytes"]
                  == sum(row["parts"].values()), "archive accounting")
        elif version == "kpa9":
            # The independent reader is for trusted programs only. Validate unpublished inputs first.
            pin = sha(archive)
            info, _, _ = open_checked(archive)
            check(info["sha256"] == row["sha256"], "unexpected output digest")
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            dest = work / "out"
            if version == "kpa9":
                rec = independent(archive, pin, row["sha256"], dest, a.offline)
                seconds, rss = rec["seconds"], rec["rss_kib"]
            else:
                local = work / "input.kpa5"
                shutil.copyfile(archive, local)
                entry = extract(local, work / "src")
                _, seconds, rss = run([sys.executable, "-I", "-S", entry, local, dest], cwd=tmp)
            verify(src, dest, row["sha256"])
            print("PASS", src.name, archive.stat().st_size, seconds, rss, flush=True)

    batch(jobs, one, a.jobs)


if __name__ == "__main__":
    main()
