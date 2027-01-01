# 测试语料与归档

从表格打开所需文件，选择 GitHub 的 **Download raw file**。复制网页文字可能改变换行或空格。每一行对应一份固定原文，表中的版本链接可以直接下载归档。

| 语料 | TXT | 原文 B | 来源 | KPA1 | KPA4 | KPA5 | KPA9 |
|---|---|---:|---|---:|---:|---:|---:|
| 合成排版文本 | [原文](custom_demo.txt) | 28,024 | 项目合成样本 | [6,649 B](archives/kpa1/custom_demo.kpa) | [8,375 B](archives/kpa4/custom_demo.kpa4) | [586 B](archives/kpa5/custom_demo.kpa5) | — |
| 西游记 | [原文](journey_to_the_west_pg23962.txt) | 2,263,209 | [Project Gutenberg](https://www.gutenberg.org/ebooks/23962) | [646,840 B](archives/kpa1/journey_to_the_west_pg23962.kpa) | [584,393 B](archives/kpa4/journey_to_the_west_pg23962.kpa4) | [579,671 B](archives/kpa5/journey_to_the_west_pg23962.kpa5) | [541,530 B](archives/kpa9/journey_to_the_west_pg23962.kpa9) |
| 凡人修仙传 | [外部下载](https://www.sudugu.cc/modules/article/packdown.php?aid=191) | 16,070,242 | 外部站点 | — | — | — | — |
| 红楼梦 | [原文](hongloumeng_pg24264.txt) | 2,663,455 | [Project Gutenberg](https://www.gutenberg.org/cache/epub/24264/pg24264.txt) | — | [675,450 B](archives/kpa4/hongloumeng_pg24264.kpa4) | [670,644 B](archives/kpa5/hongloumeng_pg24264.kpa5) | [631,662 B](archives/kpa9/hongloumeng_pg24264.kpa9) |
| 三国演义 | [原文](sanguo_pg23950.txt) | 1,863,656 | [Project Gutenberg](https://www.gutenberg.org/cache/epub/23950/pg23950.txt) | — | [487,288 B](archives/kpa4/sanguo_pg23950.kpa4) | [482,566 B](archives/kpa5/sanguo_pg23950.kpa5) | [448,969 B](archives/kpa9/sanguo_pg23950.kpa9) |
| 水浒传 | [原文](shuihu_pg23863.txt) | 1,632,003 | [Project Gutenberg](https://www.gutenberg.org/cache/epub/23863/pg23863.txt) | — | [408,309 B](archives/kpa4/shuihu_pg23863.kpa4) | [405,714 B](archives/kpa5/shuihu_pg23863.kpa5) | [375,525 B](archives/kpa9/shuihu_pg23863.kpa9) |
| 聊斋志异 | [原文](liaozhai_pg51828.txt) | 1,473,883 | [Project Gutenberg](https://www.gutenberg.org/cache/epub/51828/pg51828.txt) | — | [459,705 B](archives/kpa4/liaozhai_pg51828.kpa4) | [455,279 B](archives/kpa5/liaozhai_pg51828.kpa5) | [443,704 B](archives/kpa9/liaozhai_pg51828.kpa9) |
| 儒林外史 | [原文](rulin_pg24032.txt) | 853,632 | [Project Gutenberg](https://www.gutenberg.org/cache/epub/24032/pg24032.txt) | — | [218,435 B](archives/kpa4/rulin_pg24032.kpa4) | [215,513 B](archives/kpa5/rulin_pg24032.kpa5) | [208,809 B](archives/kpa9/rulin_pg24032.kpa9) |
| 史记 | [原文](shiji_pg24226.txt) | 1,977,089 | [Project Gutenberg](https://www.gutenberg.org/cache/epub/24226/pg24226.txt) | — | [522,664 B](archives/kpa4/shiji_pg24226.kpa4) | [517,494 B](archives/kpa5/shiji_pg24226.kpa5) | [486,813 B](archives/kpa9/shiji_pg24226.kpa9) |
| 呐喊 | [原文](nahan_pg27166.txt) | 281,093 | [Project Gutenberg](https://www.gutenberg.org/cache/epub/27166/pg27166.txt) | — | [91,325 B](archives/kpa4/nahan_pg27166.kpa4) | [85,356 B](archives/kpa5/nahan_pg27166.kpa5) | — |
| 唐诗三百首 | [原文](tangshi_pg52323.txt) | 107,805 | [Project Gutenberg](https://www.gutenberg.org/cache/epub/52323/pg52323.txt) | — | [49,269 B](archives/kpa4/tangshi_pg52323.kpa4) | [40,898 B](archives/kpa5/tangshi_pg52323.kpa5) | — |
| 天工开物 | [原文](tiangong_pg25273.txt) | 197,007 | [Project Gutenberg](https://www.gutenberg.org/cache/epub/25273/pg25273.txt) | — | [79,095 B](archives/kpa4/tiangong_pg25273.kpa4) | [72,084 B](archives/kpa5/tiangong_pg25273.kpa5) | — |

十部作品保留 Project Gutenberg 原件、声明和许可。合成文本单独测试。《凡人修仙传》仅列外部链接，仓库不保存原文或可逆档，未计入十部作品的公开实验。「—」表示未随仓库提供该归档。

《西游记》的原文保留 CRLF，共 2,263,209 B。旧仓库中一份同名 TXT 的换行被转成 LF，少了 27,170 B。这里统一使用与各版归档解压结果一致的原始字节，旧文件仍可在[历史提交](https://github.com/cloader/agent_text_codec/blob/6e27af4d62a5c0d6f5daf10fd5e1bb62a89125b2/samples/journey_to_the_west_pg23962.txt)中查看。

逐文件建模只覆盖大于 400,000 B 的完整文本。外部站点的文件可能随时间变化。

## 百兆语料

| 语料 | 测试文件 | 原文 B | 记录数 | 固定版本下载 |
|---|---|---:|---:|---|
| 体育新闻 | `news_sports.txt` | 115,345,481 | 38,635 | [THUCNews · JSONL](https://huggingface.co/datasets/Tongjilibo/THUCNews/resolve/ae77e363396e90b54cdaa9eafdbc5e102a3d4019/%E4%BD%93%E8%82%B2.jsonl) |
| 科技新闻 | `news_tech.txt` | 115,346,414 | 61,953 | [THUCNews · JSONL](https://huggingface.co/datasets/Tongjilibo/THUCNews/resolve/ae77e363396e90b54cdaa9eafdbc5e102a3d4019/%E7%A7%91%E6%8A%80.jsonl) |
| 中文维基 | `wiki_zh.txt` | 115,344,001 | 129,232 | [中文维基百科 · Parquet](https://huggingface.co/datasets/wikimedia/wikipedia/resolve/b04c8d1ceb2f5cd4588862100d08de323dccfbaa/20231101.zh/train-00002-of-00006.parquet) |
| **合计** | | **346,035,896** | **229,820** | |

表中大小是提取后用于测试的 TXT 字节数。下载链接指向上游数据文件。仓库不分发这三份 TXT 或其可逆归档。

1. 按源文件顺序读取记录。两份新闻取 JSONL 的 `content` 字段，中文维基取 Parquet 的 `text` 列。
2. 跳过非字符串、空字符串和仅含空白的记录。其余文本原样保留，每条末尾追加两个 LF，按 UTF-8 写入对应的 TXT 文件。
3. 每份文件独立累计，写完一条记录后首次达到或超过 110 MiB 即停止。保留最后一条完整记录，核对上表中的记录数与字节数。

可用[导出脚本](../experiments/fetch.py)按[固定版本](../experiments/sources.json)生成三份输入。首次导出中文维基需要安装 PyArrow。请在仓库根目录运行。

```sh
python3 experiments/fetch.py data/large --fetch --manifest data/large/manifest.json
python3 experiments/fetch.py data/large --expected data/large/manifest.json
```

第一条命令记录本地文件的 SHA-256，已有文件仅检查长度。第二条命令在离线环境核对这份本地记录。需要重建原文时请使用新目录。使用 `--only news_sports`、`--only news_tech` 或 `--only wiki_zh` 可以单独导出一份。

[查看三份百兆语料的完整压缩率对比](../README.md#百兆语料对比)

[11 份随仓库提供的原文 SHA-256](manifest.json) · [实验方法与数据](../experiments/) · [项目首页](../)
