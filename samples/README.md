# 测试语料与归档

从表格打开所需文件，选择 GitHub 的 **Download raw file**。复制网页文字可能改变换行或空格。每一行对应一份固定原文，表中的版本链接可以直接下载归档。

| 语料 | TXT | 原文 B | 来源 | KPA1 | KPA4 | KPA5 |
|---|---|---:|---|---:|---:|---:|
| 合成排版文本 | [原文](custom_demo.txt) | 28,024 | 项目合成样本 | [6,649 B](archives/kpa1/custom_demo.kpa) | [8,375 B](archives/kpa4/custom_demo.kpa4) | [586 B](archives/kpa5/custom_demo.kpa5) |
| 西游记 | [原文](journey_to_the_west_pg23962.txt) | 2,263,209 | [Project Gutenberg](https://www.gutenberg.org/ebooks/23962) | [646,840 B](archives/kpa1/journey_to_the_west_pg23962.kpa) | [584,393 B](archives/kpa4/journey_to_the_west_pg23962.kpa4) | [579,671 B](archives/kpa5/journey_to_the_west_pg23962.kpa5) |
| 凡人修仙传 | [外部下载](https://www.sudugu.cc/modules/article/packdown.php?aid=191) | 16,070,242 | 外部站点 | — | — | — |
| 红楼梦 | [原文](hongloumeng_pg24264.txt) | 2,663,455 | [Project Gutenberg](https://www.gutenberg.org/cache/epub/24264/pg24264.txt) | — | [675,450 B](archives/kpa4/hongloumeng_pg24264.kpa4) | [670,644 B](archives/kpa5/hongloumeng_pg24264.kpa5) |
| 三国演义 | [原文](sanguo_pg23950.txt) | 1,863,656 | [Project Gutenberg](https://www.gutenberg.org/cache/epub/23950/pg23950.txt) | — | [487,288 B](archives/kpa4/sanguo_pg23950.kpa4) | [482,566 B](archives/kpa5/sanguo_pg23950.kpa5) |
| 水浒传 | [原文](shuihu_pg23863.txt) | 1,632,003 | [Project Gutenberg](https://www.gutenberg.org/cache/epub/23863/pg23863.txt) | — | [408,309 B](archives/kpa4/shuihu_pg23863.kpa4) | [405,714 B](archives/kpa5/shuihu_pg23863.kpa5) |
| 聊斋志异 | [原文](liaozhai_pg51828.txt) | 1,473,883 | [Project Gutenberg](https://www.gutenberg.org/cache/epub/51828/pg51828.txt) | — | [459,705 B](archives/kpa4/liaozhai_pg51828.kpa4) | [455,279 B](archives/kpa5/liaozhai_pg51828.kpa5) |
| 儒林外史 | [原文](rulin_pg24032.txt) | 853,632 | [Project Gutenberg](https://www.gutenberg.org/cache/epub/24032/pg24032.txt) | — | [218,435 B](archives/kpa4/rulin_pg24032.kpa4) | [215,513 B](archives/kpa5/rulin_pg24032.kpa5) |
| 史记 | [原文](shiji_pg24226.txt) | 1,977,089 | [Project Gutenberg](https://www.gutenberg.org/cache/epub/24226/pg24226.txt) | — | [522,664 B](archives/kpa4/shiji_pg24226.kpa4) | [517,494 B](archives/kpa5/shiji_pg24226.kpa5) |
| 呐喊 | [原文](nahan_pg27166.txt) | 281,093 | [Project Gutenberg](https://www.gutenberg.org/cache/epub/27166/pg27166.txt) | — | [91,325 B](archives/kpa4/nahan_pg27166.kpa4) | [85,356 B](archives/kpa5/nahan_pg27166.kpa5) |
| 唐诗三百首 | [原文](tangshi_pg52323.txt) | 107,805 | [Project Gutenberg](https://www.gutenberg.org/cache/epub/52323/pg52323.txt) | — | [49,269 B](archives/kpa4/tangshi_pg52323.kpa4) | [40,898 B](archives/kpa5/tangshi_pg52323.kpa5) |
| 天工开物 | [原文](tiangong_pg25273.txt) | 197,007 | [Project Gutenberg](https://www.gutenberg.org/cache/epub/25273/pg25273.txt) | — | [79,095 B](archives/kpa4/tiangong_pg25273.kpa4) | [72,084 B](archives/kpa5/tiangong_pg25273.kpa5) |

十部作品保留 Project Gutenberg 原件、声明和许可。合成文本单独测试。《凡人修仙传》仅列外部链接，仓库不保存原文或可逆档，未计入十部作品的公开实验。「—」表示未随仓库提供该归档。

《西游记》的原文保留 CRLF，共 2,263,209 B。旧仓库中一份同名 TXT 的换行被转成 LF，少了 27,170 B。这里统一使用与各版归档解压结果一致的原始字节，旧文件仍可在[历史提交](https://github.com/cloader/agent_text_codec/blob/6e27af4d62a5c0d6f5daf10fd5e1bb62a89125b2/samples/journey_to_the_west_pg23962.txt)中查看。

[公开原文 SHA-256](manifest.json) · [实验方法与数据](../experiments/) · [项目首页](../)
