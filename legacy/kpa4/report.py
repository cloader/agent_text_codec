#!/usr/bin/env python3
"""Rebuild the public results from the checked-in inputs, archives and measurements."""
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT.parents[1] / "samples"
METHODS = ["ZIP-9", "gzip-9", "bzip2-9", "zstd-19", "xz-6", "xz-9",
           "7z-ultra", "7z-maxfb", "7z-ppmd", "KPA1", "KPA2", "KPB2", "KPA3", "KPA4"]


def check(valid, message):
    if not valid:
        raise ValueError(message)


def table(headers, rows):
    def line(values):
        return "| " + " | ".join(values) + " |"
    return "\n".join([line(headers), line([":---"] + ["---:"] * (len(headers) - 1)),
                      *(line(row) for row in rows)])


def main():
    files = {item["file"]: item for item in json.loads((PUBLIC / "manifest.json").read_text())}
    books = [key for key in files if files[key]["url"].startswith("https://www.gutenberg.org/")]
    check(len(files) == 11 and len(books) == 10, "unexpected public manifest")
    for name, item in files.items():
        data = (PUBLIC / name).read_bytes()
        check(len(data) == item["bytes"] and hashlib.sha256(data).hexdigest() == item["sha256"], name)
    results = {}
    with (ROOT / "comparison.csv").open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            name, method = row["file"], row["algorithm"]
            meta = files[name]
            check(row["group"] == "public" and row["sha256"] == meta["sha256"], name)
            check(row["verified"] == "True" and int(row["original_bytes"]) == meta["bytes"], name)
            check(method in METHODS and (name, method) not in results, method)
            results[name, method] = row
    expected = {(n, m) for n in files for m in METHODS if m != "KPB2" or n in books}
    check(set(results) == expected, "incomplete comparison table")

    def size(n, m):
        return int(results[n, m]["compressed_bytes"])

    for name in files:
        archive = (PUBLIC / "archives/kpa4" / Path(name).with_suffix(".kpa4")).read_bytes()
        row = results[name, "KPA4"]
        check(hashlib.sha256(archive).hexdigest() == row["archive_sha256"], name)
        charge = sum(int(row[key]) for key in ("header", "python_z", "cpp_z", "dictionary_z", "payload"))
        check(len(archive) == charge == size(name, "KPA4"), name)

    total = sum(files[n]["bytes"] for n in books)
    totals = {m: sum(size(n, m) for n in books) for m in METHODS}
    wins = sum(size(n, "KPA4") < size(n, "KPA3") for n in books)
    summary = table(["算法", "合计归档 B", "压缩率"],
                    [[m, f"{v:,}", f"{v/total:.3%}"] for m, v in totals.items()])
    detail, times = [], []
    for n, meta in files.items():
        raw = meta["bytes"]
        prev, curr = size(n, "KPA3"), size(n, "KPA4")
        detail.append([meta["dataset"], f"{raw:,}", f"{size(n, '7z-ppmd'):,}", f"{prev:,}",
                       f"{curr:,}", f"{curr/raw:.3%}", f"{1-curr/prev:+.2%}"])
        times.append([meta["dataset"]] + [f"{float(results[n, m]['decode_seconds']):.3f}" for m in ("7z-ppmd", "KPA3", "KPA4")]
                     + [f"{float(results[n, m]['decode_rss_kib'])/1024:.2f}" for m in ("KPA3", "KPA4")])
    report = f"""# KPA4 公开样本实测

## 十部作品合计

十部 Project Gutenberg 中文作品共 **{total:,} 字节**，KPA4 独立归档合计 **{totals['KPA4']:,} 字节**。各档均计入解码源码、封装、词典和负载。压缩率为归档合计除以原文合计，越低越好。合成排版样本单列，不计入本表。

{summary}

## 逐份归档

KPA4 在十部作品中有 {wins} 部小于 KPA3。末列以 KPA3 为分母，正值表示节省，负值表示变大。短文本受到源码和词典固定开销的影响更大。

{table(["输入", "原文 B", "7z-ppmd B", "KPA3 B", "KPA4 B", "KPA4 压缩率", "相对 KPA3 节省"], detail)}

## 解压时间与内存

{table(["输入", "7z-ppmd 秒", "KPA3 秒", "KPA4 秒", "KPA3 MiB", "KPA4 MiB"], times)}

时间为单次命令行实测，包含 KPA 运行时的本地编译。内存为 Linux wait4 的最高单进程峰值，包含子进程中最大的峰值，不能当作并发驻留总和。不同轮次的并发负载可能不同，耗时只供参考。

## 数据与方法

- [公开清单](../../samples/manifest.json) 给出原始地址、长度与哈希。[对照表](comparison.csv) 共 {len(results)} 项，空白表示缺少记录。KPB2 只用于 UTF-8 输入，合成排版对照为 GB18030。
- KPA4 与 7-Zip 在同一批原文上分别完整编码、独立解码并校验。旧版与其他基线沿用同一 SHA-256 的已验证记录。三种 7-Zip 26.07 配置均使用最高等级 -mx=9，包含默认 LZMA2、扩展匹配 LZMA2 和 16 阶 PPMd，未穷举参数。
- [KPA4 分项字节与耗时](../../experiments/kpa4.json) 和 [7-Zip 设置](../../experiments/seven.json) 保留了原始记录。复现实测请见 [使用说明](README.md)。
"""
    (ROOT / "RESULTS.md").write_text(report, encoding="utf-8")
    print(f"Checked {len(results)} measurements, {len(files)} inputs and archives")


if __name__ == "__main__":
    main()
