# 版本与归档

日常使用只需[根目录入口](../agent_codec.py)。压缩时可用 `--format` 指定版本，解压时按归档前四字节识别，扩展名可以自定。

| 编码格式 | 文件头 | 本版独立入口 | 用途 |
|---|---|---|---|
| [KPA9](../src/) | KOLM v1 | encode.py、decode.py | 长文本逐文件建模 |
| [KPA5](kpa5/) | KPA5、K5MC、K5RT、K5LP | encode.py、decode.py | 按文本结构选择编码方式 |
| [KPA4](kpa4/) | KPA4 | encode.py、decode.py | 词组、邻字分布与整数向量预测 |
| [KPA3](kpa3/) | KPA3、KPG3 | encode.py、unpack.py | 连续上下文与长距离匹配 |
| [KPB2](kpa2/#kpb2) | KPB2 | compress_large.py、decode_large.py | 大型 UTF-8 文件分块 |
| [KPA2](kpa2/) | KPA2 | codec2.py、decode2.py | 码点差分字典 |
| [KPA1](kpa1/) | KPA1 | agent_codec.py | 初版标记化和算术编码 |

各目录保留匹配归档的编解码源码。KPB2 需要使用 KPA2 的解码程序，两者保存在同一目录。在根目录也可直接读取旧档。

```sh
python3 agent_codec.py inspect samples/archives/kpa1/journey_to_the_west_pg23962.kpa
python3 agent_codec.py decompress samples/archives/kpa1/journey_to_the_west_pg23962.kpa old.txt
cmp samples/journey_to_the_west_pg23962.txt old.txt
```

旧版命令中的 `--order`、`--all-context-updates`、`--phrases` 会选择 KPA1。KPA1、KPA2 在检查输出时保留原有的模型参数。KPB2 的 `payload` 包含所有块头和块内字典。归档中的源码需要与本地可信版本匹配，不要转换行尾或跳过校验。

[项目首页](../) · [语料与归档](../samples/) · [实测记录](../experiments/)
