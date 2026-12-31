[项目首页](../README.md) · [公开样本](samples.md) · [KPA4 使用说明](../kpa4/README.md)

# 版本与旧档

新文件从 [KPA4](../kpa4/) 开始。读取已有归档时，先按文件头选择同版解码器。仓库根目录中的 [agent_codec.py](../agent_codec.py) 是 KPA1 的入口，旧命令继续可用。

## 识别版本

下面的命令都从仓库根目录执行。把 `file` 改成要检查的归档路径。

```sh
file=samples/journey_to_the_west_pg23962.kpa
head -c 4 "$file"
```

表中的命令使用上一步的 `$file`。只运行与文件头相符的一行，输出文件 `out.txt` 须事先不存在。

| 前四字节 | 解码命令 | 对应编码器 |
|---|---|---|
| `KPA4` | `python3 kpa4/decode.py "$file" out.txt` | [encode.py](../kpa4/encode.py) |
| `KPA3` 或 `KPG3` | `python3 kpa4/legacy3/unpack.py "$file" out.txt` | [legacy3/encode.py](../kpa4/legacy3/encode.py) |
| `KPB2` | `python3 kpa4/legacy/decode_large.py "$file" out.txt` | [compress_large.py](../kpa4/legacy/compress_large.py) |
| `KPA2` | `python3 kpa4/legacy/decode2.py "$file" out.txt` | [codec2.py](../kpa4/legacy/codec2.py) |
| `KPA1` | `python3 agent_codec.py decompress "$file" out.txt` | [agent_codec.py](../agent_codec.py) |

KPA3 用不同的文件头标识 UTF-8 和 GB18030，`unpack.py` 会自动选择解码器。KPB2 按 UTF-8 边界分块，每块最多 8 MiB。KPA4 在同一文件中连续学习，解码时从开头顺序还原。

使用与归档相匹配的可信源码版本。若校验报告源码不一致，请核对版本和源码换行。不要修改校验逻辑或直接执行不明归档中的代码。

## 对照两版《西游记》

```sh
python3 agent_codec.py inspect samples/journey_to_the_west_pg23962.kpa
python3 agent_codec.py decompress samples/journey_to_the_west_pg23962.kpa old.txt
python3 kpa4/decode.py kpa4/public/archives/journey_to_the_west_pg23962.kpa4 new.txt
cmp old.txt new.txt
cmp new.txt kpa4/public/inputs/journey_to_the_west_pg23962.txt
```

两份归档都还原为 **2,263,209 字节**。历史目录 [samples/](../samples/) 中的同名 TXT 使用 LF，少了 27,170 个回车字节。逐字节验证请使用 [KPA4 目录中的原始 TXT](../kpa4/public/inputs/journey_to_the_west_pg23962.txt)，它保留 CRLF。

运行 `python3 tests/test_compatibility.py` 会一并检查《西游记》和合成排版文本，核对两版解码结果、归档大小和原文哈希。

## 版本资料

| 版本 | 文档与实现 | 验证与数据 |
|---|---|---|
| KPA4 | [使用说明与归档结构](../kpa4/README.md) | [实测报告](../kpa4/RESULTS.md) · [逐项数据](../kpa4/comparison.csv) |
| KPA3 | [字符树编码与两种解码器](../kpa4/legacy3/) | [复现方法](../kpa4/README.md#旧版与传统算法) |
| KPA2 / KPB2 | [旧版单档和分块实现](../kpa4/legacy/) | [基准脚本](../kpa4/baseline.py) |
| KPA1 | [原版说明](../README_zh.md) · [原始样本](../samples/) | [历史报告](../RESULTS_zh.md) · [历史数据](../comparison.csv) |

比较不同版本时，使用 [KPA4 公开对照表](../kpa4/comparison.csv) 中同一输入、相同 SHA-256 的记录。根目录的历史表与 KPA4 的公开测试范围不同。
