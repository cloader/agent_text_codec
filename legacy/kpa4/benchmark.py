#!/usr/bin/env python3
"""Rebuild the public archives in a new directory and verify each decoded file."""
import argparse
from pathlib import Path

from measure import ROOT, batch, cases, receipt
from trial import trial


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output', type=Path)
    parser.add_argument('--jobs', type=int, default=1)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error('--jobs must be positive')
    inputs = list(cases(ROOT.parents[1] / 'samples'))
    dest = args.output.resolve()
    dest.mkdir(parents=True, exist_ok=False)

    def run_one(job):
        src, meta = job
        result = trial(src, dest / (src.stem + '.kpa4'))
        if result['sha256'] != meta['sha256']:
            raise ValueError('source changed during run')
        receipt(dest, src.stem, result)

    batch(inputs, run_one, args.jobs)


if __name__ == '__main__':
    main()
