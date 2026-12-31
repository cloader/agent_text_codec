# KPA4 中文无损文本压缩

[快速上手](#快速上手) · [样本与归档](docs/samples.md) · [实测报告](kpa4/RESULTS.md) · [算法与格式](kpa4/README.md) · [版本与旧档](docs/versions.md)

KPA4 从每份文本中学习词组和上下文，把解码源码、词典和编码数据装入同一份归档。解压可以离线完成，无需预训练模型或外部词表。

**《西游记》实测**　[原文 2,263,209 字节](kpa4/public/inputs/journey_to_the_west_pg23962.txt) → [归档 584,393 字节](kpa4/public/archives/journey_to_the_west_pg23962.kpa4)，压缩率 **25.82%**。下方命令可直接复现并逐字节验证。

## 快速上手

在仓库根目录运行。实测平台为小端 Linux x86-64，处理器需要支持 AVX2、BMI、BMI2、LZCNT 和 POPCNT。

- **压缩**需要 Python 3.11+、NumPy 和支持 C++17 的 g++。
- **解压**只需要 Python 标准库和 g++。已有归档时可跳过编码，直接把归档路径传给 `decode.py`。

```sh
src=kpa4/public/inputs/journey_to_the_west_pg23962.txt
python3 kpa4/encode.py "$src" book.kpa4
python3 kpa4/decode.py book.kpa4 restored.txt
cmp "$src" restored.txt
```

`cmp` 无输出且退出码为 0 表示字节完全相同。换用自己的文件时，输入须为 UTF-8 或可逐字节往返的 GB18030。输出路径应事先不存在。

> 手头有旧版 `.kpa` 文件？请用根目录的 [KPA1 入口](agent_codec.py)。其他版本请按[归档前四字节选择解码器](docs/versions.md)。

## 十部作品的压缩率

十部 Project Gutenberg 中文作品共 **13,312,832 字节**，逐部独立压缩后合计 **3,575,933 字节**。KPA4 比 KPA3 少 42,266 字节（1.17%），比本次三种 7-Zip 配置中最小的 PPMd 少 320,048 字节（8.21%）。

| 方法 | 十部作品归档合计 | 合计压缩率 | 《西游记》归档 | 《西游记》压缩率 |
|---|---:|---:|---:|---:|
| **KPA4** | **3,575,933 B** | **26.861%** | **584,393 B** | **25.82%** |
| KPA3 | 3,618,199 B | 27.178% | 591,851 B | 26.15% |
| KPB2 | 3,793,168 B | 28.493% | 620,440 B | 27.41% |
| KPA2 | 3,771,001 B | 28.326% | 618,157 B | 27.31% |
| KPA1 | 3,991,587 B | 29.983% | 646,840 B | 28.58% |
| 7-Zip PPMd | 3,895,981 B | 29.265% | 633,194 B | 27.98% |
| 7-Zip LZMA2 增强 | 4,571,989 B | 34.343% | 760,191 B | 33.59% |
| 7-Zip Ultra | 4,572,050 B | 34.343% | 760,178 B | 33.59% |
| xz-9 | 4,572,076 B | 34.343% | 760,036 B | 33.58% |

压缩率为完整归档字节数除以原文字节数，越低越好。合计按字节求和后计算。另有一份合成排版样本，单独列入[公开样本表](docs/samples.md)。三组 7-Zip 26.07 测试均为单线程、最高等级 `-mx=9`。

十部作品中有七部比 KPA3 更小。《呐喊》《唐诗三百首》《天工开物》及合成排版样本的归档有所增大。《西游记》节省了 7,458 字节，但单次解码耗时从 5.08 秒增至 5.47 秒，最高单进程内存从 90.36 MiB 增至 184.36 MiB。计时与内存包含本地编译的影响。

[逐份压缩率和资源用量](kpa4/RESULTS.md) · [153 项原始对照记录](kpa4/comparison.csv) · [7-Zip 配置](kpa4/public/seven.json)

## 验证与复现

```sh
python3 tests/test_compatibility.py
cd kpa4
sha256sum -c SHA256SUMS
python3 verify.py --recover --exact
python3 selftest.py
```

第一行对照 KPA1 与 KPA4 的两个共同样本。随后检查发布文件，验证 11 份归档的哈希，提取匹配的解码源码并逐字节比对原文。最后执行边界和损坏输入测试。若要自己测量耗时与归档大小，请按[复现实测说明](kpa4/README.md#复现实测)重新编码。

## 仓库导航

| 目标 | 入口 |
|---|---|
| 阅读新版实现 | [编码器](kpa4/encode.py) · [词组学习](kpa4/learn.cpp) · [整数预测引擎](kpa4/engine.cpp) · [解码器](kpa4/decode.py) |
| 选择测试文本 | [按书名找原文与归档](docs/samples.md) · [来源与原文校验值](kpa4/public/manifest.json) |
| 检查归档内部开销 | [各段字节与计时](kpa4/public/receipts.json) · [归档检查工具](kpa4/audit.py) |
| 读取旧档或查阅历史 | [版本索引](docs/versions.md) · [KPA1 使用说明](README_zh.md) · [KPA1 实测](RESULTS_zh.md) |

**其他测试文本**　[《凡人修仙传》TXT 下载（外部链接）](https://www.sudugu.cc/modules/article/packdown.php?aid=191)。该地址指向第三方站点，仓库不托管该书原文或可逆归档，该书不计入 KPA4 的公开样本统计。

## 实现思路

实验借鉴 Google Research 的 [Data Compression via Coding Agents](https://arxiv.org/abs/2612.43157)。KPA4 按邻字分布构造前缀树，结合长距离匹配、七套上下文和在线更新的整数向量预测分支。解码器用已还原的符号同步更新状态。[设计细节和格式限制](kpa4/README.md#设计)

研究原型未经安全审计。请使用可信版本的解码程序，并在隔离环境中处理来源不明的归档。
