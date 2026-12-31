# KPA3

使用文件内学习的字符聚类、长距离匹配及多上下文预测。编码需要 Python、NumPy 和 g++，解码无需 NumPy。命令在本目录运行。

```sh
python3 encode.py ../../samples/nahan_pg27166.txt book.kpa3
python3 unpack.py book.kpa3 restored.txt
cmp ../../samples/nahan_pg27166.txt restored.txt
```

`unpack.py` 根据归档前四字节，在 UTF-8 的 `decode.py` 和 GB18030 的 `decode_gb.py` 之间选择。两者共用 `engine.cpp`。

[全部版本](../) · [公开对照](../../experiments/)
