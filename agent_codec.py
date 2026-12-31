#!/usr/bin/env python3
"""Compress with KPA5 by default. Resolve each archive by its four-byte signature."""
import argparse
import json
import os
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parent
DEFAULT = "KPA5"
ENCODE = {
    "KPA1": ("legacy/kpa1/agent_codec.py", "compress"),
    "KPA2": ("legacy/kpa2/codec2.py", "compress"),
    "KPB2": ("legacy/kpa2/compress_large.py",),
    "KPA3": ("legacy/kpa3/encode.py",),
    "KPA4": ("legacy/kpa4/encode.py",),
    "KPA5": ("src/encode.py",),
}
DECODE = {
    "KPA1": ("legacy/kpa1/agent_codec.py", "decompress"),
    "KPA2": ("legacy/kpa2/decode2.py",),
    "KPB2": ("legacy/kpa2/decode_large.py",),
    "KPA3": ("legacy/kpa3/unpack.py",),
    "KPA4": ("legacy/kpa4/decode.py",),
    "KPA5": ("src/decode.py",),
}
FORMATS = {k: k for k in DECODE}
FORMATS.update(KPG3="KPA3", K5RT="KPA5", K5LP="KPA5", K5MC="KPA5")


def identify(path):
    with path.open("rb") as stream:
        magic = stream.read(4).decode("ascii", errors="replace")
    if magic not in FORMATS:
        raise ValueError("unknown or truncated KPA archive")
    return magic, FORMATS[magic]


def inspect(path, magic, version):
    """Read sizes and the claimed digest without running embedded code."""
    length = path.stat().st_size

    def header(fmt):
        h = struct.Struct(fmt)
        with path.open("rb") as stream:
            return h.size, h.unpack(stream.read(h.size))

    info = {"version": version, "magic": magic, "archive_bytes": length}
    if version in ("KPA1", "KPA2"):
        n, (_, raw, digest, tokens, alphabet, order, option, py, native, book, data) = header(">4sQ32sQHBBIIIQ")
        info.update(tokens=tokens, alphabet=alphabet, order=order)
        if version == "KPA1":
            info["update_exclusion"] = bool(option)
        else:
            info["variant"] = option
    elif magic == "KPB2":
        n, (_, raw, digest, blocks, wrapper, py, native) = header(">4sQ32sIIII")
        if not 1 <= blocks <= 1000000:
            raise ValueError("invalid block count")
        py += wrapper
        book = 0
        data = length - n - py - native
        if data < blocks * 8:
            raise ValueError("invalid block lengths")
        info["blocks"] = blocks
    elif magic == "K5RT":
        n, (_, py, digest, prefix, gap, width, _, _, count) = header("<4sH32sIIIqqI")
        book, data, native = length - n - py, 0, 0
        if not 3 <= count <= 65536 or not 1 <= width <= 18 or prefix + gap > book:
            raise ValueError("invalid numeric template")
        raw = book + width * count + gap * (count - 2)
        info["profile"] = "repeat"
    elif magic == "K5LP":
        n, (_, py, digest, _) = header("<4sH32sI")
        data, native, book = length - n - py, 0, 0
        # The literal header does not store the raw length.
        raw = None
        info["profile"] = "page"
    else:
        fmt = "<4sBIIIIII32s32s" if version == "KPA3" else "<4sBBIIIIII32s32s"
        n, fields = header(fmt)
        raw, tokens, py, native, book, data, digest, _ = fields[-8:]
        info["tokens"] = tokens
        if version == "KPA5":
            info["profile"] = "micro" if magic == "K5MC" else "model"
    parts = dict(header=n, python_z=py, dictionary_z=book, payload=data)
    parts["cpp_z" if version in ("KPA1", "KPA2") else "native_z"] = native
    if sum(parts.values()) != length or min(parts.values()) < 0:
        raise ValueError("archive length mismatch")
    info.update(source_bytes=raw, sha256=digest.hex(), parts_bytes=parts)
    return info


def execute(command, source, output, extra=()):
    if os.path.lexists(output):
        raise FileExistsError(f"output already exists: {output}")
    entry, *args = command
    # Use absolute input and output names, including names starting with '-'.
    argv = [sys.executable, "-B", str(ROOT / entry), *args,
            str(source.absolute()), str(output.absolute()), *extra]
    os.execv(sys.executable, argv)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--version", action="version", version=DEFAULT)
    sub = cli.add_subparsers(dest="action", required=True)
    compress = sub.add_parser("compress", help="encode a text file")
    decompress = sub.add_parser("decompress", help="restore by signature, ignoring file extension")
    show = sub.add_parser("inspect", help="show header metadata without decoding or validating the payload")
    for parser in (compress, decompress, show):
        parser.add_argument("input", type=Path)
        if parser != show:
            parser.add_argument("output", type=Path)
    compress.add_argument("--format", choices=tuple(ENCODE), type=str.upper, help="default KPA5")
    compress.add_argument("--profile", choices=("auto", "model", "micro", "page", "repeat"), help="KPA5 only")
    legacy = compress.add_argument_group("KPA1 options (select KPA1 if --format is omitted)")
    legacy.add_argument("--order", type=int, choices=range(5))
    legacy.add_argument("--all-context-updates", action="store_true")
    legacy.add_argument("--phrases", type=int)
    args = cli.parse_args()
    if args.action == "compress":
        extra = []
        if args.order is not None:
            extra.extend(["--order", str(args.order)])
        if args.all_context_updates:
            extra.append("--all-context-updates")
        if args.phrases is not None:
            extra.extend(["--phrases", str(args.phrases)])
        version = args.format or ("KPA1" if extra else DEFAULT)
        if extra and version != "KPA1":
            cli.error("legacy options require KPA1")
        if args.profile:
            if version != "KPA5":
                cli.error("--profile requires KPA5")
            extra.extend(["--profile", args.profile])
        execute(ENCODE[version], args.input, args.output, extra)
    else:
        magic, version = identify(args.input)
        if args.action == "inspect":
            print(json.dumps(inspect(args.input, magic, version), indent=2))
        else:
            execute(DECODE[version], args.input, args.output)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, struct.error) as error:
        sys.exit(str(error))
