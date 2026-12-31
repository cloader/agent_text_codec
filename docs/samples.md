[项目首页](../README.md) · [版本与旧档](versions.md) · [逐项实测](../kpa4/RESULTS.md)

# 公开样本与归档

表中的 TXT 与 KPA4 链接分别指向仓库里的原始文件和对应归档。要下载单个文件，在 GitHub 文件页选择 **Download raw file**。复制网页显示的文本可能改变换行和空白，导致校验失败。

## 十部中文作品

每部作品单独编码，原文使用 UTF-8，保留 Project Gutenberg 的原始声明与许可。压缩率等于完整归档字节数除以原文字节数。

| 作品 | 原文 | 归档 | 原文 B | 归档 B | 压缩率 |
|---|---|---|---:|---:|---:|
| 红楼梦 | [TXT](../kpa4/public/inputs/hongloumeng_pg24264.txt) | [KPA4](../kpa4/public/archives/hongloumeng_pg24264.kpa4) | 2,663,455 | 675,450 | 25.360% |
| 三国演义 | [TXT](../kpa4/public/inputs/sanguo_pg23950.txt) | [KPA4](../kpa4/public/archives/sanguo_pg23950.kpa4) | 1,863,656 | 487,288 | 26.147% |
| 水浒传 | [TXT](../kpa4/public/inputs/shuihu_pg23863.txt) | [KPA4](../kpa4/public/archives/shuihu_pg23863.kpa4) | 1,632,003 | 408,309 | 25.019% |
| 聊斋志异 | [TXT](../kpa4/public/inputs/liaozhai_pg51828.txt) | [KPA4](../kpa4/public/archives/liaozhai_pg51828.kpa4) | 1,473,883 | 459,705 | 31.190% |
| 儒林外史 | [TXT](../kpa4/public/inputs/rulin_pg24032.txt) | [KPA4](../kpa4/public/archives/rulin_pg24032.kpa4) | 853,632 | 218,435 | 25.589% |
| 史记 | [TXT](../kpa4/public/inputs/shiji_pg24226.txt) | [KPA4](../kpa4/public/archives/shiji_pg24226.kpa4) | 1,977,089 | 522,664 | 26.436% |
| 呐喊 | [TXT](../kpa4/public/inputs/nahan_pg27166.txt) | [KPA4](../kpa4/public/archives/nahan_pg27166.kpa4) | 281,093 | 91,325 | 32.489% |
| 唐诗三百首 | [TXT](../kpa4/public/inputs/tangshi_pg52323.txt) | [KPA4](../kpa4/public/archives/tangshi_pg52323.kpa4) | 107,805 | 49,269 | 45.702% |
| 天工开物 | [TXT](../kpa4/public/inputs/tiangong_pg25273.txt) | [KPA4](../kpa4/public/archives/tiangong_pg25273.kpa4) | 197,007 | 79,095 | 40.148% |
| 西游记 | [TXT](../kpa4/public/inputs/journey_to_the_west_pg23962.txt) | [KPA4](../kpa4/public/archives/journey_to_the_west_pg23962.kpa4) | 2,263,209 | 584,393 | 25.821% |
| **合计** | | | **13,312,832** | **3,575,933** | **26.861%** |

## 合成排版对照

这一份 GB18030 文件用于测试规律排版和较小输入，未计入十部作品合计。

| 样本 | 原文 | 归档 | 原文 B | 归档 B | 压缩率 |
|---|---|---|---:|---:|---:|
| 合成排版文本 | [TXT](../kpa4/public/inputs/custom_demo.txt) | [KPA4](../kpa4/public/archives/custom_demo.kpa4) | 28,024 | 8,375 | 29.885% |

## 验证归档

从仓库根目录进入 `kpa4/` 后执行。无需联网或重新下载电子书。

```sh
cd kpa4
sha256sum -c SHA256SUMS
python3 audit.py
python3 verify.py --recover --exact
```

1. `sha256sum` 核对发布清单中的文件与字节校验值。
2. [audit.py](../kpa4/audit.py) 检查归档头、词典和各段长度，并核对能否提取匹配版本的解码源码。
3. [verify.py](../kpa4/verify.py) 核对归档哈希，从每份归档中恢复可信版本的解码源码，在独立进程中解压并与原文逐字节比较。全部通过时会得到 11 条 `PASS` 记录。

## 重新压缩

在同一 `kpa4/` 目录运行。使用尚不存在的输出目录，编码端需安装 NumPy。

```sh
python3 benchmark.py my-run --jobs 2
python3 audit.py my-run --individual
python3 verify.py --archives my-run --recover
```

不同数值库可能改变编码时的聚类排序。若还要验证新归档与仓库版本逐字节一致，在最后一条命令加上 `--exact`。详见 [复现实测](../kpa4/README.md#复现实测)。

[原文来源与 SHA-256](../kpa4/public/manifest.json) · [归档哈希与分项大小](../kpa4/public/receipts.json) · [7-Zip 配置与记录](../kpa4/public/seven.json)
