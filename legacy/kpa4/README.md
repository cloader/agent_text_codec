# KPA4 中文文本无损压缩

[实测结果](RESULTS.md) 汇总十部中文作品和一份合成排版样本。[完整对照表](comparison.csv) 按输入、算法列出大小、计时及可用的内存数据。旧格式入口见 [KPA1 使用说明](../kpa1/)。

## 一分钟上手

在本目录运行以下命令。需要 Linux 小端 x86-64、支持 AVX2 / BMI / BMI2 / LZCNT / POPCNT 的处理器、Python 3.11+ 和支持 C++17 的 g++。编码还需要 NumPy。实测 Python 3.12.16、g++ 14.2、NumPy 2.3.5。其余架构和版本未验证。编码、解码和校验全程离线。

```sh
python3 encode.py ../../samples/nahan_pg27166.txt book.kpa4
python3 decode.py book.kpa4 restored.txt
cmp ../../samples/nahan_pg27166.txt restored.txt
```

不要提前创建输出文件。程序拒绝覆盖，写出时使用同一文件系统的临时文件及硬链接。先按严格 UTF-8 解码，否则尝试逐字节往返无损的 GB18030，不删空白、标点、BOM 或换行。需要本机可执行临时文件。如临时分区设了 noexec，请设置 TMPDIR 到允许执行且有空间的目录。建议大文件逐份处理，临时空间和内存需求随内容变化。

### 从归档中恢复独立解码源码

```sh
python3 recover.py ../../samples/archives/kpa4/hongloumeng_pg24264.kpa4 clean
python3 -I -S clean/decode.py ../../samples/archives/kpa4/hongloumeng_pg24264.kpa4 clean/output.txt
cmp ../../samples/hongloumeng_pg24264.txt clean/output.txt
python3 audit.py
python3 verify.py --recover --exact
python3 selftest.py
```

前两条只需要 recover.py 和指定归档。恢复工具只提取与本版本两份源码 SHA-256 匹配的程序，不执行归档中的未知代码。已安装本包时可直接运行 decode.py。它逐字节校验归档中携带的两个源码段，编译可信本地副本，从归档中的字典及编码流独立恢复原文。请保持源码原样，包括换行。恢复目录不得提前存在。校验值不能替代签名或来源信任。研究原型未经安全审计，未知归档应在资源受限的隔离环境处理。

## 设计

本次采用 [Data Compression via Coding Agents](https://arxiv.org/abs/2612.43157) 的实验思路。编程 Agent 根据真实样本编写、运行和淘汰候选程序，最终依据实际计入重建成本的完整归档、耗时和内存选型。这里没有重复论文的全部任务或预算。发布版固定为一套可复用程序，每份文件均从自身学习，解码时不调用 Agent、预训练模型或外部词典。

1. **学习词组。** learn.cpp 在符合条件的汉字和前一轮词组中，取频次至少 10 的前 6400 个单元，统计相邻对。用 `sqrt(n_ab) × (n_ab/n_a) × (n_ab/n_b)` 评分，按分数选取，按原文顺序从左向右合并不重叠的出现。默认第一轮预算为 `min(4500, 原始字节数 // 5600)`，达到 4000 时增加第二轮，预算减半。大文件默认使用 `--limit 4500 --rounds 2 --rule 0 --cut 10 --tree left`。没有把每个归档的训练数据放进外部文件。实际使用的词组展开为明文后写入词典，代价见 [逐档记录](../../experiments/kpa4.json)。
2. **按前文分布构建码树。** features.py 为每个单元统计左一、右一、左二邻居的频率桶。对开方分布分别乘 1.5、0.48、0.9，以加权主方向和约束簇质量的二分聚类排序。encode.py 按此顺序构建容量受限的 Shannon–Fano 树，最多 16 位。归档直接携带叶子顺序和码长。编码时 NumPy 浮点排序可能随环境变化，解码只用整数。
3. **预测历史。** engine.cpp 用压缩前缀树维护 0 至 4 阶、跳过前一单元及类别序列七种上下文。另有 512 与 8192 的滑窗、分支距离上次出现的时间、最近后继。按最近 3、6、12 个单元查找历史候选，核对连续匹配，从 13 个单元起先编码是否沿匹配位置复制。复制成功且长度至少 16 时省去逐位模型更新。历史贯穿单文件，没有 8 MiB 的重置点。
4. **在线预测与混合。** 到达每个前缀时，用上一单元、上上单元和两者组合哈希的 64 维整数向量，与上一隐状态的一半相加。与当前树节点向量求点积得到额外预测，逐位用预测误差更新。两端以相同确定性规则初始化并同步更新，无须传输权重。五组由不同上下文选择的权重混合 32 项整数特征，再做置信度校正，交给 32 位区间编码器。长期统计和重复位置索引有容量上限，哈希碰撞可能损害压缩率。相比 KPA3，减少上下文树数量、紧凑存储分支并缩短序列，以限制内存和计算成本。

### 格式与限制

所有整数小端。Python struct 固定头 `<4sBBIIIIII32s32s` 共 94 B。依次为魔数 KPA4、模式 7、编码编号（0 为 UTF-8，1 为 GB18030）、原文大小、单元数、四段长度、原文 SHA-256 及四段拼接的 SHA-256。头后为 zlib 压缩的 decode.py、engine.cpp、词典，以及自写二元区间编码负载。解开词典先读 u32 叶数，再读每叶一个字节的码长，最后按叶序读一个字节的字串长度和 UTF-8 字串。空输入和单一字符用最少两个叶子。每叶至多 16 个码点。

单输入最多 192 MiB、64,000,000 码点、65,536 种实际单元，单档至多 256 MiB。分支池最多 78,000,000 个节点，耗尽后停止新增分支，仍更新已有路径。只支持顺序解压。过大或极端输入可能先耗尽机器资源。

## 复现实测

[语料清单](../../samples/manifest.json) 固定每份原文的来源、长度与 SHA-256。十部 Project Gutenberg 作品保留各自的原始声明和许可，custom_demo.txt 为合成排版对照。下面的命令只读取本地文件，不下载数据。

```sh
python3 benchmark.py my-run --jobs 2
python3 audit.py my-run --individual
python3 verify.py --archives my-run --recover
python3 report.py
```

新输出目录须事先不存在。benchmark.py 从命令行分别执行编码和独立解码，进行 SHA-256 和逐字节比对。不同版本的数值库可能影响编码端的聚类排序。要求与本次发布的归档逐字节相同时，在 verify.py 后追加 `--exact`。report.py 从随附的公开记录重建 RESULTS.md，并检查每个公开文件及归档与记录是否一致。

### 旧版与传统算法

```sh
python3 baseline.py ../../samples/journey_to_the_west_pg23962.txt
python3 baseline.py ../../samples/journey_to_the_west_pg23962.txt --methods KPA1 KPA2 KPB2
python3 ../kpa3/encode.py ../../samples/nahan_pg27166.txt my-test.kpa3
python3 ../kpa3/unpack.py my-test.kpa3 my-test.txt
cmp ../../samples/nahan_pg27166.txt my-test.txt
```

传统基准的 zstd-19 需要本机 zstd。../kpa1/、../kpa2/ 和 ../kpa3/ 保留旧版实现。KPA2 演示沿用历史设置逐一验证并选择最小归档。KPB2 只支持 UTF-8，不能用于 GB18030 合成样本。

### 7-Zip 对照

使用 [7-Zip 官方发行版](https://www.7-zip.org/download.html) 26.07 Linux x64。第三方可执行文件不随仓库分发。

```sh
python3 seven.py ../../samples my-7z --exe /path/to/7zz
```

每份单独压缩，固定 `-t7z -mx=9 -mmt=1`。ultra 使用默认 LZMA2，maxfb 追加 `-m0=LZMA2:d=128m:fb=273:mf=bt4:mc=1000`，ppmd 追加 `-m0=PPMd:o=16:mem=1024m`。用独立的 `7zz x` 进程解包后外部校验。详见 [7-Zip 测量记录](../../experiments/seven.json)。默认文件元数据会影响重新打包后的归档哈希。
