# IntentGraph 协作框架

2026-11-24｜AI3602｜Python 3.11｜三人协作

目标：根据候选论文及概念关联决定是否进行一次澄清，并依据回答重排论文，验证检索收益与交互成本。

**当前交付包含项目骨架、接口样例、三人计划和 A1 小样本数据准备脚本。检索、构图、提问算法、重排、指标和网页均尚未实现。** A1 本地离线测试已通过，HPC 真数据处理尚待执行，见 [A1 数据准备](docs/A1_DATA_PREPARATION.md)。模拟论文只用于检查接口，不是正式 Demo 或实验结果。

当前计划中的分工：A 牛鹏斌、B 甘亭然、C 李佳慧。各自计划记录负责模块，可在共同确认且不改变接口的前提下调整。

## 先阅读

1. [总体计划](PLAN.md)：范围、依赖、里程碑与验收。
2. [接口约定](docs/INTERFACES.md)：三人共同遵守的数据和函数格式。
3. 各自阅读 [A 计划](PLAN_A.md)、[B 计划](PLAN_B.md)、[C 计划](PLAN_C.md)。
4. 执行下面的骨架检查，再用样例独立开发。

## 从 GitHub 开始

仓库：<https://github.com/bin-zip/IntentGraph>。成员获得仓库访问权限后，在各自的 HPC 主目录中克隆独立副本：

```bash
module load python/3.11.7-gcc-12.3.0
git clone https://github.com/bin-zip/IntentGraph.git
cd IntentGraph
python3 scripts/verify_scaffold.py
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
│   ├── retrieval.py      # A：检索入口，待实现
│   ├── evaluation.py     # A：指标与汇总，待实现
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

- 当前只确定 Python 3.11，保留既有 HPC module 用法。
- 网页建议先采用单个 Python 应用，逻辑分模块；具体框架由 C 做最小访问验证后确定。不要求独立前端工程、数据库或容器部署。
- 检索器、嵌入模型、依赖版本、GPU 使用量尚未选定。引入依赖时记录实际可运行版本，不能把未验证的版本当作要求。
- 先做固定语料的真实流程，随后接 Acemap。引用关系融合和复杂收益模型是增强项。
- 不启动额外付费服务，不在文件或日志中保存密钥。

## 协作

每人主要修改自己负责的文件；跨模块改动先同步。以 `main` 为共同起点，每项独立工作建立短期分支，例如 `feat/data-loader`、`feat/concept-graph`、`feat/search-ui`。完成可检查的小功能后提交 Pull Request，由另一位成员检查再合并，避免三人开发到最后才集中合并。每次合并附可运行的检查与样例。远程仓库为 `bin-zip/IntentGraph`；成员邀请与权限由仓库所有者管理。

第一版每个任务只追问一次；候选池保持不变。跳过和“先看全貌”保留初始排序。任何方法扩大候选池时，都应作为单独实验，不混入当前固定池对照。
