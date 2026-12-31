# KPA1

KPA1 是一种专门面向 UTF-8/GB18030 文本的无损压缩格式，设计灵感来自 Google Research 的 [Data Compression via Coding Agents](https://arxiv.org/abs/2612.43157)。Agent 分析文本中的排版规律与字符上下文，合成可复用的专用编码器。核心负载使用自行实现的 C++ 自适应上下文预测（PPM-D 思路）和整数算术编码；仅用 zlib 压缩字典及解码源码，所有字节均计入归档大小。

## 安装与运行

以下命令在 `legacy/kpa1/` 目录运行。也可以在根目录使用 `python3 agent_codec.py compress 输入文件 输出文件 --format KPA1`。

需要 Python 3.10+、C++17 编译器（g++ 或 clang++，在 PATH 中）。本次在 Linux Python 3.12 / g++ 实测；Windows 推荐 WSL 或 MSYS2 装 g++，未在 Windows 原生验证。默认模型无需 NumPy；可选 --phrases 使用 NumPy。

```
python3 agent_codec.py compress ../../samples/custom_demo.txt custom.kpa
python3 agent_codec.py decompress custom.kpa restored.txt
python3 agent_codec.py inspect custom.kpa
```

压缩时会自动编译自己的编码器，输出归档前再次调用解码器，按原始字节和 SHA-256 校验。解压也将原始长度与 SHA-256 校验通过后才写文件。支持精确 UTF-8/GB18030 文本；上限 64 MiB 原文（非流式，内存可能明显超过文件大小）。输出路径必须不存在。

高级实验参数：`--order 2`、`--order 4`、`--all-context-updates`、`--phrases 4000`。默认三阶上下文+更新排除是在《凡人修仙传》样本实际试验后确定的。词组候选不一定更好。

## 归档设计

KPA1 = 76字节固定头 + zlib压缩的完整 Python 解码/封装源码 + zlib压缩的 C++ 算术解码源码 + zlib压缩的可逆词典 + 算术编码流。头字段为 magic、原字节数、SHA-256、符号数、字母表大小、上下文阶数、更新排除标志、三个段长度和负载长度（大端）。所有字段占用均计入实验大小。固定的 Python 与 C++ 编译器运行时未计入，正如论文共享运行时不计入。
 
`agent_codec.py` 默认只接受嵌入程序和本地已审查的源码逐字节一致的归档，编译已知本地源码，而不是执行任意嵌入程序。不接受不匹配的程序。SHA-256 防静默损坏，不是签名；本代码未经生产级安全审计，对不可信输入应隔离执行并限制 CPU/内存。解压完全离线，不需要原文、大模型、互联网、第三方词典或 NumPy。

## 本包内容

- agent_codec.py：创建、解压、检查 KPA1。
- ppm.cpp：完整上下文更新模式。
- ppm_ue.cpp：更新排除版本，默认；每个 token 只更新命中上下文及更高阶上下文，避免低阶预测被高阶成功事件污染。
- [公共样本](../../samples/)　原创合成文本、公共领域《西游记》实际原件与 KPA1 归档。来源 [Project Gutenberg #23962](https://www.gutenberg.org/ebooks/23962)，保留原始文本说明。
- [实测报告](RESULTS_zh.md) 和 [对比表](comparison.csv)　KPA1 与 ZIP、gzip、bzip2、xz、Zstandard 在相同原始文件上的实测压缩率对照。

测试数据可自行提供。公开样本归档可直接解压；现代小说仅记录指标，不随软件分发正文或可逆压缩副本。
