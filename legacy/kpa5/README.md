# KPA5

根据文件结构和大小选择编码器。完整测试环境为小端 Linux x86-64、Python 3.12、NumPy 2.3、GCC 和 G++ 14.2。使用模型分支时，CPU 需要 AVX2、BMI、BMI2、LZCNT、POPCNT。

## 独立运行

在 `legacy/kpa5/` 目录中运行。输出路径须不存在。

```sh
python3 encode.py ../../samples/nahan_pg27166.txt book.kpa5
python3 -I -S decode.py book.kpa5 restored.txt
cmp ../../samples/nahan_pg27166.txt restored.txt
```

## 编码方式

自动选择按表格从上到下判断。可用 `--profile` 显式选择，部分模式对长度或输入结构有要求。

| 模式 | 标识 | 自动选择条件 | 编码方法 |
|---|---|---|---|
| repeat | K5RT | 至多 8 MiB，至少三个等宽十进制数满足等差规律，间隔文本完全相同。若原文不超过 65,536 B，还须小于短页方案 | 记录首尾、间隔和编号规则 |
| page | K5LP | 其余不超过 32,768 B | 使用标准库 bzip2 保存字面内容，极短文本可能膨胀 |
| micro | K5MC | 其余不超过 400,000 B 且不同码点不超过 65,535 | 按码点逆序建表，结合四阶上下文、逐级排除和自适应算术编码，需要 gcc |
| model | KPA5 | 其余文本 | 学习相邻词组，按邻字分布建树，合并出现次数至多两次的单字，结合长距离匹配与整数向量预测。编码需要 NumPy 和 g++，解码只需 Python 与 g++ |

输入上限为 192 MiB 和 6,400 万码点，model 的最终符号表限 65,536 项。按完整文件处理，实际内存与文本内容有关。

## 归档结构

micro 和 model 都使用 94 B 小端头，记录魔数、阶数或模式、编码、原文长度、符号数、四段长度、原文及主体 SHA-256。四段依次为经 zlib 压缩的 Python 源码、C 或 C++ 源码、字典，以及算术编码负载。micro 使用 64 位区间和 128 位中间量。model 将词长和树深各存为四位，解码时按遇见次序取回低频字。

repeat 使用 70 B 头，附 Python 解码器和模板。page 使用 42 B 头，附 Python 解码器和字面负载。page 的头部只保存原文摘要和负载 CRC32 等信息，未记录原始长度，所以 `inspect` 的 `source_bytes` 为 `null`。这两个分支会复核本地解码源码压缩后的字节，需要兼容的 zlib 版本。

## 从归档提取解码程序

```sh
arc=../../samples/archives/kpa5/nahan_pg27166.kpa5
entry=$(python3 -I -S recover.py "$arc" extracted)
python3 -I -S "$entry" "$arc" original.txt
cmp ../../samples/nahan_pg27166.txt original.txt
python3 -B selftest.py
```

`recover.py` 只提取与可信源码摘要相符的文件。解压不需要 AI、网络、原文、外部字典或 NumPy。使用干净的输出目录，未知归档应在隔离环境中处理。

[公开样本和归档](../../samples/) · [实测与复现](../../experiments/) · [返回项目首页](../../)
