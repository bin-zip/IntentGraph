# IntentGraph 协作框架

2026-11-24｜AI3602｜Python 3.11｜三人协作

目标：根据候选论文及概念关联决定是否进行一次澄清，并依据回答重排论文，验证检索收益与交互成本。

**当前交付包含项目骨架、接口样例、三人计划和 A1 小样本数据准备脚本。A2 基础检索已实现；A4核心评测工具已实现；构图、提问算法、重排和网页尚未实现。** 2026-11-26 起改为本机 WSL2 开发；A1 已在 Ubuntu 22.04 / Python 3.11.16 上处理100条真实记录并通过8项测试，见 [本地开发说明](docs/LOCAL_DEVELOPMENT.md) 和 [A1 数据准备](docs/A1_DATA_PREPARATION.md)。模拟论文只用于检查接口，不是正式 Demo 或实验结果。

当前计划中的分工：A 牛鹏斌、B 甘亭然、C 李佳慧。各自计划记录负责模块，可在共同确认且不改变接口的前提下调整。

## 先阅读

1. [总体计划](PLAN.md)：范围、依赖、里程碑与验收。
2. [接口约定](docs/INTERFACES.md)：三人共同遵守的数据和函数格式。
3. 各自阅读 [A 计划](PLAN_A.md)、[B 计划](PLAN_B.md)、[C 计划](PLAN_C.md)。
4. 执行下面的骨架检查，再用样例独立开发。

## 基础检索

本地 BM25 已可在指定论文文件上运行，见 [A2 基础检索说明](docs/A2_BASELINE_RETRIEVAL.md)。现已导入64,183篇固定语料并验证全库检索，运行命令见 [全库说明](docs/A2_FULL_CORPUS.md)。尚未完成相关性评测。新增可选 BM25 v2 英文预处理及同条件开发对比，见 [检索改进实验](docs/A2_RETRIEVAL_V2.md)；默认仍为原版。

## 开发任务与固定候选池

A3 已准备10个已通过人工措辞审核的开发任务、每任务30篇候选及三人标注模板，见 [A3 说明](docs/A3_QUERY_POOLS.md)。当前51项测试通过；人工已批准全部10条v2任务（其中2条经改写后确认），见 [v2修订说明](docs/A3_REVIEW_V2.md)。参考目标覆盖仍有限，需继续检查候选质量。A已完成10条单人试标；用户决定由A独立完成本批300条，单人主文件300条已全部标完，经冲突裁定和原文恢复后通过核验。尚无正式测试集，见[A4说明](docs/A4_EVALUATION.md)。

## 评测工具

[A4 运行与交接说明](docs/A4_EVALUATION.md)：固定池nDCG@10、初始/最终排序比较、缺标与失败统计。当前300条单人标签已完整，基线固定池nDCG@10为0.558723（可评分10/10）；属于开发集结果，尚无澄清收益或独立测试结论。

## 从 GitHub 开始

仓库：<https://github.com/bin-zip/IntentGraph>。成员获得仓库访问权限后，在各自电脑中克隆独立副本。以下在 WSL2 Ubuntu 终端执行，需先准备 Python 3.11 和 Git：

```bash
git clone https://github.com/bin-zip/IntentGraph.git
cd IntentGraph
python3.11 -m venv .venv
.venv/bin/python scripts/verify_scaffold.py
```

GitHub 身份验证需在各自环境配置，不共享账号、令牌或 SSH 私钥。已有同名工作目录时先确认内容，不直接覆盖。第一次检查只验证骨架，真实算法仍需实现。

## 使用 ZIP 的备用方式

ZIP 内有独立的 `intentgraph-framework/` 目录。建议上传到个人主目录并解压，不要放入先导项目目录覆盖原项目。

```bash
cd /dssg/home/acct-stu/stu976
module load python/3.11.7-gcc-12.3.0
python3 -m zipfile -e intentgraph_framework.zip .
cd intentgraph-framework
python3 scripts/verify_scaffold.py
```

其他组员使用自己的主目录。目标目录若已有开发代码，先比较文件，不要直接重复解压覆盖。检查仅依赖 Python 标准库，不访问网络；通过只说明骨架和模拟样例一致。

## 目录与负责人

```text
intentgraph-framework/
├── README.md
├── PLAN.md
├── PLAN_A.md
├── PLAN_B.md
├── PLAN_C.md
├── docs/
│   ├── INTERFACES.md       # 接口变更需三人同步
│   └── AI_LOG_TEMPLATE.md # 每人独立记录
├── src/intentgraph/
│   ├── contracts.py      # 共享数据类型，A 维护、共同确认
│   ├── retrieval.py      # A：本地 BM25 检索入口
│   ├── evaluation.py     # A：固定池nDCG与成对汇总，已实现
│   ├── clarification.py  # B：图谱与决策入口，待实现
│   └── reranking.py      # C：重排入口，待实现
├── app/README.md          # C：页面与应用流程，待实现
├── examples/flow.json     # 人工编写的模拟接口样例
├── scripts/verify_scaffold.py
├── data/README.md         # 数据区域约定
└── results/README.md      # 运行结果约定
```

代码包采用 `src` 目录布局。后续入口需导入该目录中的包；骨架检查已自行处理导入路径。不要把正式数据写进 `examples/`。

## 环境与工程选择

- 当前使用 Python 3.11，当前 WSL2 已验证 3.11.16；每人使用独立虚拟环境。HPC 仅作为后续计算资源备选，历史操作说明保留供参考。
- 网页建议先采用单个 Python 应用，逻辑分模块；具体框架由 C 做最小访问验证后确定。不要求独立前端工程、数据库或容器部署。
- 检索器、嵌入模型、依赖版本、GPU 使用量尚未选定。引入依赖时记录实际可运行版本，不能把未验证的版本当作要求。
- 先做固定语料的真实流程，随后接 Acemap。引用关系融合和复杂收益模型是增强项。
- 不启动额外付费服务，不在文件或日志中保存密钥。

## 协作

每人主要修改自己负责的文件；跨模块改动先同步。以 `main` 为共同起点，每项独立工作建立短期分支，例如 `feat/data-loader`、`feat/concept-graph`、`feat/search-ui`。完成可检查的小功能后提交 Pull Request，由另一位成员检查再合并，避免三人开发到最后才集中合并。每次合并附可运行的检查与样例。远程仓库为 `bin-zip/IntentGraph`；成员邀请与权限由仓库所有者管理。

第一版每个任务只追问一次；候选池保持不变。跳过和“先看全貌”保留初始排序。任何方法扩大候选池时，都应作为单独实验，不混入当前固定池对照。
