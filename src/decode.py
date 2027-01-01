#!/usr/bin/env python3
"""Validate the generated KPA9 program before executing it in a new directory."""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import sys

from framing import restore


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    row = restore(args.archive, args.output, args.offline)
    print(json.dumps(dict(version="KPA9", magic="KOLM", **row)))


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, struct.error, subprocess.SubprocessError) as exc:
        sys.exit(str(exc))
