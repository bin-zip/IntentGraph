# A1：LitSearch 数据检查与首批论文

负责人：牛鹏斌。更新：2026-11-26。

**当前状态：已改为本地开发，A1 小样本验收完成。** WSL2 Ubuntu 22.04 / Python 3.11.16 使用已下载快照完成100篇真实论文规范化，空标题0、空摘要1、重复0；8项测试通过。运行方法、结果目录见 [本地开发说明](LOCAL_DEVELOPMENT.md)。下文 HPC 网络检查与操作保留为历史及备用路径，不再是当前前置条件。

本步只准备开发用语料，暂不实现检索，不生成澄清任务或相关性标签。算法效果需要后续独立实验。

## 已确认与待确认

已从本地读取官方元数据和两条语料预览：

- 数据集 `princeton-nlp/LitSearch`。
- 语料配置 `corpus_clean`，split 为 `full`，接口报告 64,183 行。
- 实际字段：`corpusid`、`title`、`abstract`、`citations`、`full_paper`。
- 检查时 Hub 和预览接口版本均为 `9573fb284a1026c998df47024b888a163f0f0e25`。
- corpus_clean 含全文列，不能把它当成几 MB 的纯标题摘要文件直接全部下载。
- 官方查询配置带有 `corpusids` 等标签信息，本步不下载该配置，避免将参考答案混入算法输入。

这里的网络检查发生在本地电脑，**HPC 的网络可达性与实际100行处理尚待用户运行**。已完成的自动测试使用虚构样例，不能替代 HPC 真数据检查。

2026-11-26 更新：HPC 在指定证书与学校文档代理下仍出现 TLS 验证失败或超时，原因待管理员确认。因此新增离线模式。本地只下载原始响应，规范化仍在 HPC 执行；不能把本地下载记为 HPC 下载。

## 为什么先使用切片接口

官方 Dataset Viewer 支持按 offset/length 获取语料片段，每次最多100行。本脚本每次请求20行，默认取前100行，全部使用 Python 标准库，不安装模型、不占用 GPU。

这是确定性的首段样本，**不是随机样本、领域子集或正式检索测试集**。它用于核实字段、原文保留、缺失和 ID 约定，并给 B/C 提供少量真实文本。正式语料范围要在下一步确定；不要用它推断全库质量。

## HPC 运行

在自己克隆的 IntentGraph 工程中，先确认当前改动已提交或妥善保留，再切到 A 的开发分支：

```bash
git status --short
git fetch origin
git switch feat/data-loader
module load python/3.11.7-gcc-12.3.0
python3 scripts/prepare_litsearch.py --limit 100
```

首次切换时 Git 通常会自动建立对应远程分支的跟踪；若提示冲突、已有同名分支或本地改动，不要强制覆盖，先检查状态。本步无需修改 main，不要求 B/C 立刻切换分支。

每次运行建立独立输出目录，重新运行不会覆盖先前结果。网络失败或版本不一致会退出非零并保存 failure.json；暂不做自动重试，避免在不明状态下不断请求。

## 无法联网时：离线处理

在可正常验证 HTTPS 的电脑下载原始快照：

```bash
python scripts/prepare_litsearch.py --download-only --limit 100
```

该命令只获取原始响应、校验版本和页完整性，并生成 `snapshot.json`；不生成 papers.jsonl 或质量评价。将整个快照目录上传 HPC 后执行：

```bash
python3 scripts/prepare_litsearch.py --snapshot /实际路径/快照目录
```

离线模式不访问网络，也不需要 GitHub 登录。逐文件检查 SHA256，再重新校验页版本、行号和规范化字段；校验失败则停止。样本行数从快照读取，不能同时指定 `--limit`。输出会记录原下载时间与当前处理时间，标记 `acquisition_mode=offline_snapshot`。

已提供含完整 Git 历史和原始快照的独立上传包，具体操作见 [HPC 离线启动](HPC_OFFLINE_A1.md)。这只是网络受阻期间的传输方式；GitHub 主线未改变，远程同步仍需后续解决证书与身份验证。

## 输出

```text
data/processed/litsearch_sample/<UTC时间戳>/
├── papers.jsonl       # B/C 可用的 Paper 记录
├── citations.jsonl    # 引用与原始行号的独立记录，引用目标未自动补全
├── schema.json       # 实际列名及类型
├── summary.json      # 仅成功时生成，质量统计、版本、请求与文件 SHA256
└── raw/
    ├── hub_metadata.json
    └── rows_*.json    # 原始响应，可能含全文；不作为在线算法输入
```

整个输出目录已被 `.gitignore` 排除，不把论文全文响应或数据缓存推送 GitHub。跨成员共享时使用学校允许的数据共享方式，附 summary 和校验值。

### Paper 映射

| 原始字段 | 标准输出 | 处理 |
| --- | --- | --- |
| corpusid | paper_id | `litsearch:<原始整数ID>` |
| title | title | 保留原文；null 变空字符串并计数 |
| abstract | abstract | 保留原文；null 变空字符串并计数 |
| 数据集版本 | source | 对应版本的官方数据目录 URL |

不去空格、不替换 HTML 实体、不生成缺失摘要。缺整列、ID 非法、不同文本使用同一 ID、使用字段被截断时停止。相同重复记录只保留一份并记数。全文列不进入 Paper，全文截断不影响已完整获取的标题摘要。

引用作为 `citations.jsonl` 独立存储，不改动共享 Paper 接口。引用目标也用 `litsearch:` 前缀；记录样本内外引用数量，不能把池外引用当作已取得的论文。

## 版本与复现

脚本先读取 Hub 当前 SHA，然后逐页要求响应头 `x-revision` 与之相同，并检查 partial、行号、总数和字段。若版本头缺失或缓存版本不同，停止；不能混合处理两个版本。

Viewer 访问的是当时可用版本，不保证以后能按该旧 SHA 再次获取同一片段。当前可复现依据是保存的原始响应、版本、请求参数与内容 SHA256；未来正式全量获取应考虑固定 revision 的原始数据文件。

## 验收与下一步

本步通过标准：运行输出 COMPLETE，summary.status 为 complete；检查实际条数、重复、空标题摘要和引用统计；核对 papers.jsonl 的四字段与原文一致。可在本地完成，不要求 HPC。

把终端输出和 summary.json 发回后，下一步开展 A2：选择有限的正式开发语料、实现基础检索，并交付3—5条查询的真实候选列表。此次首100行不一定包含这些查询的有效候选，不预设它们就是最终开发语料。

本地测试：

```bash
python3 -m unittest discover -s tests -v
python3 scripts/verify_scaffold.py
```

测试覆盖原文保留、空值、重复冲突、截断、版本和页完整性，以及模拟请求下的输出与校验清单。没有声称在 HPC 已运行成功。

新增测试覆盖仅下载时不规范化、离线模式不联网、文件被改动时拒绝处理，以及快照路径不能逃出指定目录。当前共8项测试。

参考：[官方数据集](https://huggingface.co/datasets/princeton-nlp/LitSearch)、[官方切片接口](https://huggingface.co/docs/dataset-viewer/rows)。
