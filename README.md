# KPA4 中文无损文本压缩

KPA4 用每份文本自身的词组、上下文和重复片段预测后续内容。每个归档自带解码源码、词典和校验值，可在本地离线还原，无需预训练模型或外部词表。仓库保留了 KPA1 的原始入口与样本。

[使用与格式](kpa4/README.md) · [实测报告](kpa4/RESULTS.md) · [公开样本对照 CSV](kpa4/comparison.csv) · [KPA1 使用说明](README_zh.md)

## 快速上手

从仓库根目录运行。实测平台为小端 Linux x86-64，CPU 需支持 AVX2、BMI、BMI2、LZCNT 和 POPCNT。使用 Python 3.11+、支持 C++17 的 g++。编码另需 NumPy，解码仅使用 Python 标准库和本机编译器。输入支持 UTF-8 和可逐字节还原的 GB18030。程序拒绝覆盖已有输出。

```sh
python3 kpa4/encode.py kpa4/public/inputs/journey_to_the_west_pg23962.txt book.kpa4
python3 kpa4/decode.py book.kpa4 restored.txt
cmp kpa4/public/inputs/journey_to_the_west_pg23962.txt restored.txt
```

也可以直接解压仓库中的 [《西游记》示例归档](kpa4/public/archives/journey_to_the_west_pg23962.kpa4)。以下命令验证两个版本的归档，检查发布文件的完整性，再逐一还原 11 份公开样本。

```sh
python3 tests/test_compatibility.py
cd kpa4
sha256sum -c SHA256SUMS
python3 verify.py --recover --exact
python3 selftest.py
```

## 公开样本实测

十部 Project Gutenberg 中文作品共 **13,312,832 字节**。每部作品独立压缩，KPA4 合计 **3,575,933 字节（26.861%）**，比 KPA3 小 1.17%，比本次测得的最小 7-Zip 配置小 8.21%。电子书原有声明与许可、换行和空白均保留。另有一份合成排版样本，不计入十部作品合计。

| 方法 | 十部作品合计 | 合计压缩率 | 《西游记》归档 | 《西游记》压缩率 |
|---|---:|---:|---:|---:|
| xz-9 | 4,572,076 B | 34.343% | 760,036 B | 33.58% |
| 7-Zip Ultra | 4,572,050 B | 34.343% | 760,178 B | 33.59% |
| 7-Zip LZMA2 增强 | 4,571,989 B | 34.343% | 760,191 B | 33.59% |
| 7-Zip PPMd | 3,895,981 B | 29.265% | 633,194 B | 27.98% |
| KPA1 | 3,991,587 B | 29.983% | 646,840 B | 28.58% |
| KPA2 | 3,771,001 B | 28.326% | 618,157 B | 27.31% |
| KPB2 | 3,793,168 B | 28.493% | 620,440 B | 27.41% |
| KPA3 | 3,618,199 B | 27.178% | 591,851 B | 26.15% |
| **KPA4** | **3,575,933 B** | **26.861%** | **584,393 B** | **25.82%** |

压缩率按完整归档字节除以原文字节计算，越低越好。KPA4 每份都计入解码源码、词典、文件头和负载。三种 7-Zip 26.07 设置都使用单线程和最高等级 `-mx=9`。详细配置和所有 153 项记录见 [实测报告](kpa4/RESULTS.md)。

KPA4 在十部作品中有七部比 KPA3 小。《呐喊》《唐诗三百首》《天工开物》及合成排版样本反而变大。压缩率提升也有运行成本，例如《西游记》的解码用时由 5.08 秒增至 5.47 秒，单进程峰值内存由 90.36 MiB 增至 184.36 MiB，包含临时编译开销。

## 其他测试文本

[《凡人修仙传》TXT 下载（外部链接）](https://www.sudugu.cc/modules/article/packdown.php?aid=191)

该链接指向第三方站点。仓库不托管该书原文或可逆归档，下载内容不计入上面的公开样本统计。

## 设计与复现

实验借鉴 Google Research 的 [Data Compression via Coding Agents](https://arxiv.org/abs/2612.43157)。KPA4 在编码时从原文中学习词组，按邻字分布构造前缀树，再结合长距离匹配、七套上下文和在线更新的整数向量预测每个分支。解码器根据已恢复的符号同步更新状态。研究原型未经安全审计，请只运行可信代码，并在隔离环境中处理未知归档。

- [KPA4 发布目录](kpa4/) 包含可运行源码、复现实验脚本、各项实测记录及 [公开语料清单](kpa4/public/manifest.json)。各版本解码器独立，`.kpa` 使用根目录的 `python3 agent_codec.py decompress 输入.kpa 输出.txt`，`.kpa4` 使用 `kpa4/decode.py`。
- [KPA1 实测](RESULTS_zh.md) 与 [原始 CSV](comparison.csv) 保持原样。旧目录 `samples/` 中的《西游记》文本使用 LF。对照实验及两个版本的归档对应 [保留 CRLF 的原始 TXT](kpa4/public/inputs/journey_to_the_west_pg23962.txt)，两份文本相差 27,170 个回车字节。
- 本次新增的实测数据只对应目录内的十一份公开输入，未收录私有语料或其可逆归档。
