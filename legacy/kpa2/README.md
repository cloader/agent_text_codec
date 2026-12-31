# KPA2 与 KPB2

KPA2 对码点排序，在字典中保存相邻码点的差值。压缩与解压需要 Python 及 C++17 编译器。命令在本目录运行。

## KPA2

单份原文上限 64 MiB，支持 UTF-8 和可逆 GB18030。

```sh
python3 codec2.py compress ../../samples/custom_demo.txt demo.kpa2
python3 decode2.py demo.kpa2 restored.txt
cmp ../../samples/custom_demo.txt restored.txt
```

## KPB2

分块版与 KPA2 共享解码器源码。仅支持 UTF-8，在字符边界上划分不超过 8 MiB 的块，分别建模并校验整个文件。

```sh
python3 compress_large.py ../../samples/nahan_pg27166.txt book.kpb2
python3 decode_large.py book.kpb2 original.txt
cmp ../../samples/nahan_pg27166.txt original.txt
```

[全部版本](../) · [公开对照](../../experiments/)
