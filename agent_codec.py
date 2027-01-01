#!/usr/bin/env python3
"""Use KPA9 for long texts and KPA5 for files up to 400,000 bytes. Decode by signature."""
import argparse
import json
import os
from pathlib import Path
import struct
import sys

ROOT = Path(__file__).resolve().parent
DEFAULT = "KPA9"
SHORT_LIMIT = 400_000
ENCODE = {
    "KPA1": ("legacy/kpa1/agent_codec.py", "compress"),
    "KPA2": ("legacy/kpa2/codec2.py", "compress"),
    "KPB2": ("legacy/kpa2/compress_large.py",),
    "KPA3": ("legacy/kpa3/encode.py",),
    "KPA4": ("legacy/kpa4/encode.py",),
    "KPA5": ("legacy/kpa5/encode.py",),
    "KPA9": ("src/encode.py",),
}
DECODE = {
    "KPA1": ("legacy/kpa1/agent_codec.py", "decompress"),
    "KPA2": ("legacy/kpa2/decode2.py",),
    "KPB2": ("legacy/kpa2/decode_large.py",),
    "KPA3": ("legacy/kpa3/unpack.py",),
    "KPA4": ("legacy/kpa4/decode.py",),
    "KPA5": ("legacy/kpa5/decode.py",),
    "KPA9": ("src/decode.py",),
}
# KPA9 retains the original KOLM v1 wire format and archive digests.
FORMATS = {k: k for k in DECODE if k != "KPA9"}
FORMATS["KOLM"] = "KPA9"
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
    if version == "KPA9":
        sys.path.insert(0, str(ROOT / "src"))
        from framing import open_checked
        record, _, _ = open_checked(path)
        info.update(source_bytes=record["original_bytes"], sha256=record["sha256"],
                    parts_bytes=record["parts"], model=record["model"], tokens=record["tokens"],
                    alphabet=record["alphabet"], order=record["order"], container_version=1)
        return info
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
    show = sub.add_parser("inspect", help="inspect archive metadata without executing the decoder")
    for parser in (compress, decompress, show):
        parser.add_argument("input", type=Path)
        if parser != show:
            parser.add_argument("output", type=Path)
    compress.add_argument("--format", choices=tuple(ENCODE), type=str.upper, help="default KPA9 for long texts, KPA5 up to 400,000 bytes")
    compress.add_argument("--profile", choices=("auto", "model", "micro", "page", "repeat"), help="KPA5 only")
    research = compress.add_argument_group("KPA9 per-file modeling")
    research.add_argument("--quick", action="store_true", help="search a smaller candidate set")
    research.add_argument("--minutes", type=float, help="soft search budget in minutes (default: unlimited)")
    research.add_argument("--work-dir", type=Path, help="persist or resume a trusted search directory")
    research.add_argument("--plan", type=Path, help="replay a local JSON search plan")
    research.add_argument("--recipe", help="fixed tokenization and layout, requires --model")
    research.add_argument("--model", help="fixed eight-field model, requires --recipe")
    research.add_argument("--offline", action="store_true", help="restrict network access during verification")
    decompress.add_argument("--offline", action="store_true", help="Linux socket filter for the KPA9 decoder")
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
        options = {"--work-dir": args.work_dir, "--plan": args.plan, "--minutes": args.minutes,
                   "--recipe": args.recipe, "--model": args.model}
        per_file = args.quick or args.offline or any(v is not None for v in options.values())
        version = args.format
        if not version:
            if extra:
                version = "KPA1"
            elif args.profile or (not per_file and args.input.stat().st_size <= SHORT_LIMIT):
                version = "KPA5"
            else:
                version = DEFAULT
        if extra and version != "KPA1":
            cli.error("legacy options require KPA1")
        if args.profile:
            if version != "KPA5":
                cli.error("--profile requires KPA5")
            extra.extend(["--profile", args.profile])
        if per_file and version != "KPA9":
            cli.error("per-file search options require KPA9")
        if version == "KPA9":
            if args.input.stat().st_size <= SHORT_LIMIT:
                cli.error("KPA9 requires more than 400,000 bytes. Omit --format or choose KPA5 for short files.")
            if args.offline:
                extra.append("--offline")
            if args.quick:
                extra.append("--quick")
            for flag, value in options.items():
                if value is not None:
                    extra.extend([flag, str(value)])
        execute(ENCODE[version], args.input, args.output, extra)
    else:
        magic, version = identify(args.input)
        if args.action == "inspect":
            print(json.dumps(inspect(args.input, magic, version), indent=2))
        else:
            if args.offline and version != "KPA9":
                cli.error("--offline requires a KPA9 archive")
            execute(DECODE[version], args.input, args.output, ["--offline"] if args.offline else [])


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, struct.error) as error:
        sys.exit(str(error))
