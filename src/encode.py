#!/usr/bin/env python3
"""KPA9 per-file search, or an explicit replay of a recipe and model."""
import argparse
from contextlib import redirect_stdout
import json
import math
import os
from pathlib import Path
import sys
import tempfile

from forge import Model
from framing import atomic, digest, manifest, need
from plans import automatic, wrap_hints
from search import Case, search


def encode(args, folder):
    case = Case(args.input, folder, args.offline)
    if args.recipe:
        # Refit this recipe on the input, never select a winner by filename or hash.
        model = Model.parse(args.model)
        result = case.attempt(args.recipe, model)
    else:
        if args.plan:
            plan = manifest(args.plan)
        else:
            plan = automatic(case.info, wrap_hints(case.src), deep=not args.quick)
        with redirect_stdout(sys.stderr):
            result = search(case, plan, seconds=args.minutes * 60)
    model = Model.parse(result["model"])
    directory, _ = case.dirs(result["recipe"], model)
    archive = directory / "archive.kolm"
    need(result["verified"] and result["sha256"] == digest(case.src), "input changed")
    need(not args.offline or result["offline"], "missing offline verification")
    need(result["archive_sha256"] == digest(archive), "archive changed")
    atomic(args.output, archive.read_bytes())
    return dict(version="KPA9", magic="KOLM", **result)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("output", type=Path)
    group = p.add_mutually_exclusive_group()
    group.add_argument("--quick", action="store_true")
    group.add_argument("--plan", type=Path)
    group.add_argument("--recipe")
    p.add_argument("--model")
    p.add_argument("--work-dir", type=Path)
    p.add_argument("--minutes", type=float, default=0)
    p.add_argument("--offline", action="store_true")
    a = p.parse_args()
    if bool(a.recipe) != bool(a.model):
        p.error("supply --recipe and --model together")
    if not math.isfinite(a.minutes) or a.minutes < 0 or (a.minutes and a.recipe):
        p.error("--minutes requires a nonnegative search budget and is not used for a fixed model")
    if os.path.lexists(a.output):
        p.error("output already exists")
    if a.work_dir is not None:
        info = encode(a, a.work_dir)
    else:
        with tempfile.TemporaryDirectory() as d:
            info = encode(a, Path(d))
    print(json.dumps(info, ensure_ascii=False))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError) as exc:
        sys.exit(str(exc))
