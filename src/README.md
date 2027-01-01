# KPA9 逐文件建模

同样是小说，《红楼梦》用 `elastic` 恢复折行，《西游记》用 `fusedindent` 同时处理缩进。选择的依据是完整归档大小。每份原文都单独训练，词表、预测结构和解码程序都存入自己的文件，解压时无需另一份样本。

## 使用

从仓库根目录运行。测试平台为小端 Linux x86-64、Python 3.11+ 和支持 C++17 的 G++，CPU 需支持 AVX2、BMI、BMI2、LZCNT、POPCNT。压缩需要 NumPy。解压使用 Python 标准库和 G++，在临时目录编译并运行归档中的程序，该目录要允许执行。可选的 `--offline` 还需 `libseccomp.so.2`。

下面用《西游记》已选出的参数，重新从原文学习词表、生成程序并还原。输出文件必须是新路径。

```sh
python3 agent_codec.py compress samples/journey_to_the_west_pg23962.txt journey.kpa9 \
  --recipe fusedindent --model 0-768-10-12-0-0-0-56 --offline
python3 agent_codec.py inspect journey.kpa9
python3 agent_codec.py decompress journey.kpa9 journey.txt --offline
cmp samples/journey_to_the_west_pg23962.txt journey.txt
```

用自己的长文本时，省略上述两项模型参数。以下命令将进度和中间归档留在本机，重跑同一文件可复用。需要独立计时或比较不同搜索范围时请换新目录。

```sh
python3 agent_codec.py compress book.txt book.kpa9 --work-dir work/book --minutes 10
```

| 参数 | 作用 |
|---|---|
| `--minutes N` | 软预算，单位分钟。默认 0 表示不限时。至少完成一个有效候选，已开始的试验会继续运行。 |
| `--quick` | 缩小自动搜索范围。结果可能比完整搜索大。 |
| `--plan plan.json` | 使用指定的候选列表。最小示例为 `{"initial":[["native","0-256-8-0-0-0-0-0"]]}`。 |
| `--recipe R --model M` | 只重建一项候选。参数见[逐书实验](../experiments/kpa9-trials.csv)。 |
| `--work-dir DIR` | 将词表、搜索记录和归档保留在可信目录。目录只供同一原文使用，搜索结果包含以往的有效候选。 |
| `--offline` | 在解压和压缩后的验证阶段限制套接字调用。只适用于 KPA9。 |

`--quick`、`--plan` 和固定模型互斥。固定模型不能使用正数时间预算。默认自动搜索可能耗时数小时，试验中额外设计的候选需要通过固定配置或试验清单复现。程序不按文件名或摘要选择预设胜者。

## 范围与资源

- KPA9 接收大于 400,000 B、至多 192 MiB 的 UTF-8 或可往返的 GB18030 文本。最多 64,000,000 个词元，符号表包含 2 至 65,536 个符号。极端输入可能不满足词元、字典或排版表限制。
- 更小的输入由根目录入口自动交给 [KPA5](../legacy/kpa5/)。旧归档无需转换。实验只为长文本报告 KPA9 的成绩。
- [实测记录](../experiments/)列出程序开销、解压时间和内存。候选搜索可能需要更多空间。工作目录会保留可逆数据，请勿公开私有实验目录。

## 独立核验与源码

KPA9 是实现版本，归档沿用 KOLM v1 的 50 B 外层头，扩展名不参与识别。压缩器为每个候选生成 Python 和 C++ 源码。常规读取时，[framing.py](framing.py) 会按本地模板重建预期源码并核对。以下第一条命令仅提取程序和载荷，第二条对仓库中的可信归档做独立解压并与原文比较。

```sh
python3 src/kpa_file.py extract journey.kpa9 work-inspect
python3 experiments/independent.py --book 西游记
```

[独立核验脚本](../experiments/independent.py) 只使用固定摘要、公开头部、包内程序和负载，不导入本项目的编码器或解码模板。它默认开启 Linux 套接字过滤。该过滤没有隔离文件系统。请只运行来源可信的程序与归档。

[候选设计与格式细节](MODELS.md) · [复现实验](../experiments/) · [项目首页](../)
