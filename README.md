# IntentGraph：交互式论文检索

IntentGraph 是一个在本地运行的论文搜索工具：输入研究需求，系统检索论文；当候选结果包含多个有依据的研究方向时，最多提问一次，再根据你的选择调整排序。

当前版本支持 **Acemap 联网搜索、中英文搜索、中文/英文两版界面（右上角一键切换）、方向中英双语显示、论文原文依据、排序前后对比，以及浅色/深色主题切换**。结果页还提供**交互式意图图谱**（论文与研究概念的力导向图，澄清选项高亮）、**预期收益仪表**（B 估计问这一次能让你要找的论文前进多少，以此决定问不问、问什么）、**选项预览**（回答前先看各方向的前三名）和**名次流向图**。演示流程见 [课堂演示脚本](docs/DEMO_GUIDE.md)。支持本地 LitSearch 论文库和可选的 Acemap 在线搜索。在线模式从 Acemap 获取论文，再执行本项目的澄清与重排，不是通用网页搜索。

## 1. 先了解搜索范围

- 项目已准备的完整论文库有 **64,183 条记录**，主要为计算机科学相关文献，不是覆盖所有学科的论文搜索引擎。
- 本地模式在所加载论文库中用 BM25 搜索，取前 **30 篇候选**；界面展示前 **10 篇**，可通过关键词筛选查看匹配候选中的前 10 篇。
- 选择研究方向后，只对这批候选重新排序，不额外搜索新的论文。
- 其中 6,197 条记录缺少标题和摘要，保留在库中，但当前文本检索无法召回。
- 中文查询先在本机翻译为英文再检索。页面显示实际英文查询，方向选项显示中文和英文；论文标题、摘要与证据片段保留原文。

## 2. 获取项目与准备环境

建议使用 **Python 3.11、Git 和现代浏览器**。当前完整流程已在 WSL2 Ubuntu 22.04、Python 3.11.16 验证，无需 GPU 或 API Key。其他电脑需要独立安装依赖，不能直接复制 `.venv`。

仓库已公开。在你希望存放项目的目录打开终端执行：

```bash
git clone https://github.com/bin-zip/IntentGraph.git
cd IntentGraph
```

已有仓库时进入原项目目录，先保存自己的改动，再执行 `git pull --ff-only`。

**WSL / Linux / macOS：**

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python --version
```

**Windows PowerShell：**

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python --version
```

后续命令都在项目根目录、已激活的虚拟环境中执行。若 PowerShell 不允许激活脚本，可把后续命令中的 `python` 换为 `.\.venv\Scripts\python.exe`；WSL/Linux/macOS 可换为 `.venv/bin/python`，无需修改系统执行策略。

使用 uv 的同学可用 `uv venv --python 3.11 .venv` 创建环境；如果环境没有 pip，将后面的 `python -m pip install -r 文件名` 换为 `uv pip install -r 文件名`（先激活项目环境）。

## 3. 先体验界面：无需下载论文

```bash
python app/server.py --demo
```

浏览器打开 **http://127.0.0.1:8765**，点击页面提供的预设示例。选择“模糊需求”，查看选项依据，再选择方向，观察前后排序。

**此模式是模拟数据，只支持四个预设查询。** 它用于熟悉操作，不能检索真实论文，也不支持任意中文输入。基础模拟流程不要求安装翻译模型。

终端保持运行，按 `Ctrl+C` 停止服务。下一步运行真实搜索前先停止此服务。

## 在线搜索：不必先下载本地论文库

完成第 2 节的 Python 环境准备后，可直接启动：

```bash
python app/server.py --acemap
```

打开 http://127.0.0.1:8765，输入英文需求即可从 Acemap 在线取回论文。中文搜索和方向翻译需要先完成第 5 节的本地翻译安装。只使用在线模式时，不需要下载六万多篇本地论文。

如果已经有本地论文文件，可同时启用两种来源：

```bash
python app/server.py --papers data/processed/demo_corpus/papers.jsonl --acemap
```

页面搜索框下方可选择“本地论文库 / Acemap 在线搜索”，选择后点击搜索生效。当前结果明确标注本轮来源。在线请求将检索关键词发送至 Acemap，默认取首页最多 30 篇候选；初始顺序沿用接口返回顺序。

在线模式依赖网络和 Acemap 服务。本次实测无需 API Key；服务策略和结果可能变化。部分论文没有摘要，页面会说明数量，系统不会生成缺失摘要。接口失败时明确报错，不会自动改用本地结果；现场演示可手动切换本地库再搜索。在线候选不同于既有开发评测池，不能直接套用原来的 300 条标签评分。

## 4. 准备本地论文库（仅在线搜索可跳过）

完整规范化论文库现已提供为 [GitHub Release 下载](https://github.com/bin-zip/IntentGraph/releases/tag/data-litsearch-v1)，不随 Git 克隆下载。翻译模型、人工标签和运行结果仍需单独准备。

### 推荐：直接下载已准备好的全库

下载 [intentgraph-litsearch-corpus-v1.zip](https://github.com/bin-zip/IntentGraph/releases/download/data-litsearch-v1/intentgraph-litsearch-corpus-v1.zip)（约 23.7 MB），放到项目根目录，执行：

```bash
python -m zipfile -e intentgraph-litsearch-corpus-v1.zip .
python app/server.py --papers data/processed/demo_corpus/papers.jsonl --acemap
```

解压后包含 64,183 条论文记录、344,703 条引用关系及来源/校验说明，论文文件约 70 MB。数据为固定版本 LitSearch 的规范化标题、摘要和引用，不包含论文全文或人工评测标签。已有同名数据目录时先保留自己的文件，再解压。Release 中同时提供 `SHA256SUMS.txt` 校验下载文件。

### 方式 A：使用组员已准备好的论文文件

这是组内更快的方式。从已有项目取得经过规范化的 `papers.jsonl`，以及同目录的 `summary.json` 用于核对来源和文件 SHA256。将它们放到新电脑项目的以下位置：

```text
data/processed/demo_corpus/
├── papers.jsonl
└── summary.json
```

原始 Parquet、人工评测标签和固定候选池不是日常全库搜索的必需文件。完整 `papers.jsonl` 约 70 MB。

### 方式 B：自己下载并处理完整数据

此方式需要访问 Hugging Face。下载固定版本的六个原始文件，合计约 1.26 GB，随后生成规范化论文文件：

```bash
python -m pip install -r requirements-data.txt
python scripts/download_litsearch_corpus.py
python scripts/prepare_litsearch_corpus.py
```

等待最后出现 `COMPLETE`。处理脚本会打印输出目录，例如 `data/processed/litsearch_corpus/某个时间戳/`；记下其中 `papers.jsonl` 的实际路径，启动时使用它。

下载失败可重跑下载命令，已完成并校验通过的文件会复用。不要把含 `failure.json`、没有成功摘要的目录当作完整数据。详细来源和校验方法见 [全库准备说明](docs/A2_FULL_CORPUS.md)。

## 5. 安装本地翻译

如需中文搜索和研究方向中文翻译，执行：

```bash
python -m pip install -r requirements-translation.txt
python scripts/prepare_translation.py
```

第一次需要联网下载两个 Argos 1.9 模型，中译英、英译中各一个。压缩包合计约 **145 MB**，解压后约 **172 MB**，依赖另占空间。脚本校验固定 SHA256，成功后显示 `Models ready`。

完成后，翻译在 CPU 上本地运行；不需要 API Key，也不需要持续联网。服务启动后会在后台预先加载模型，第一次中文搜索不必再等几秒。

通用翻译模型容易把短的专业词译偏（例如把“对比学习”译成 comparative learning、把“表格问答”译成 questions and answers）。因此常见研究术语先按 `app/translation.py` 中的词表直接翻译，并按简单句式组合，例如“语言模型中的偏见”→ `bias in language models`、“用于医学影像的联邦学习”→ `federated learning for medical imaging`、“模型压缩综述”→ `overview of model compression`；词表覆盖不了的句子才交给本地模型。页面始终显示实际英文检索词，可据此核对。模型文件保存在项目的 `data/processed/translation_models/`，压缩包保存在 `data/raw/translation_models/`，均不会提交到 Git。

**其他电脑也可以使用同一份模型。** 已有模型时，可把本机 `data/raw/translation_models/` 中两个 `.argosmodel` 文件复制到另一台电脑项目的同名目录，再运行上述准备脚本；校验匹配会直接解压，不重复下载。依赖仍需在新电脑自己的环境中安装。

固定依赖 CTranslate2 4.9.1 提供 Windows x86-64、Linux x86-64/ARM64、macOS Intel/Apple Silicon 的 Python 3.11 安装包，见 [发布文件](https://pypi.org/project/ctranslate2/4.9.1/#files)。完整翻译与检索流程已在 WSL 和 Windows 11（Python 3.11.18，uv 创建的 `.venv`）上验收；其他机器需实际启动确认，不保证任意旧系统或 CPU 均兼容。

## 6. 启动本地论文搜索

如果按照方式 A 放置论文文件：

```bash
python app/server.py --papers data/processed/demo_corpus/papers.jsonl
```

如果自行下载处理，替换为处理脚本实际输出的 `papers.jsonl` 路径，不要照抄他人电脑的时间戳目录。

打开 **http://127.0.0.1:8765**。服务启动时建立索引，终端显示地址后再打开页面。端口被占用时可加 `--port 8766`，并访问对应端口。服务默认仅供本机访问，不会自动成为其他电脑可访问的网站。

**中文版与英文版。** 同一个服务提供两版界面，检索、澄清、重排和运行记录完全相同，只有界面文字不同：

- 中文版：http://127.0.0.1:8765/?lang=zh
- 英文版：http://127.0.0.1:8765/?lang=en

也可以随时点右上角的 “English / 中文” 切换，当前结果会原地换成另一种语言，不需要重新搜索；浏览器会记住上次的选择。英文版的方向选项显示英文原名，中文版显示“中文（English）”。两版都可以输入中文或英文查询。

**Windows 一键启动。** 论文文件放在 `data/processed/demo_corpus/papers.jsonl` 后，双击 `app\start-demo.cmd` 启动中文版，双击 `app\start-demo-en.cmd` 启动英文版。脚本优先使用项目的 `.venv`，服务就绪后自动打开浏览器；关闭窗口即停止服务。

本项目当前开发电脑的 WSL 启动命令是：

```bash
cd /home/binshen/projects/IntentGraph
.venv/bin/python app/server.py --papers data/processed/litsearch_corpus/20261126T094214302110Z/papers.jsonl
```

更新代码或安装模型后，先在原终端按 `Ctrl+C`，再重新启动服务并刷新页面。

## 7. 页面如何使用

1. **输入需求。** 可以输入 `language model compression`、“语言模型压缩”，或“我想找用知识蒸馏压缩大型语言模型的论文”。中文翻译后会显示英文检索词，可据此检查意思是否准确。
2. **查看初始结果。** 系统先检索论文；没有合适澄清问题时直接展示结果，不保证每次都提问。
3. **选择研究方向。** 若出现“剪枝”“知识蒸馏”等选项，展开“选项依据”查看支持该方向的论文标题或摘要原文。依据说明这个方向来自哪些候选，不代表论文已经被人工判为相关。
4. **确认或先看全貌。** 点击方向按该方向重排；暂时不确定就选“先看全貌”，保留初始排序。
5. **对比和核查。** 使用“初始排序 / 最终排序”或“前后对比”，查看论文名次变化；点击“查看依据”核查文本信息。筛选只改变当前展示，不重新检索。本地库的论文标题（结果列表、选项依据与预览、意图图谱详情、依据关系图）都可以点开，在新标签页进入该论文的 Semantic Scholar 页面（LitSearch 的 corpusid 即 Semantic Scholar Corpus ID）。
6. **看意图图谱。** 结果上方的意图图谱展示候选论文（小圆，数字为初始名次）与研究概念（大圆）之间的原文证据边，澄清选项用颜色高亮。悬停或点击节点可查看论文标题和引文，节点可拖动。旁边的仪表显示这一问的预期收益（倒数名次的平均提升）及预计能作答比例等细项，并与门槛比较。前后对比视图中的名次流向图显示每篇论文的升降。
7. **切换主题和语言。** 右上角切换浅色/深色，以及中文/英文界面，浏览器记住你的选择。
8. **重新搜索。** 新需求开始新一轮流程。刷新页面后需重新搜索，已保存的运行日志仍在本地。

运行记录默认保存到 `results/c_runs/`，包含原始输入、实际查询、候选、选择与排序。界面也可下载记录。普通全库搜索不提供基于人工标签的质量评分；评测需要另行准备对应查询和候选池的标签。


## 8. 当前验证与项目文档

截至 2026-12-01，81 项核心测试及 36 项应用测试通过，共 **117 项**（含 B 的 b-v2、b-v3、b-v4 配置、意图图谱、选项预览接口和中文术语翻译的测试）。Chrome 浏览器已检查真实中文查询、方向双语显示、选择后重排、主题持久化及窄屏布局，并验证 Acemap 在线检索与切回本地库。2026-12-01 在 Windows 11 全库（64,183 篇）上用 Chrome 复查了中文版、英文版和结果页内的语言切换：英文版界面没有残留中文，390px 宽度下没有横向滚动。功能检查不等于检索质量评测。

现有开发集为 10 条查询、300 个已完成人工标注的查询—论文对；初始排序平均固定池 nDCG@10 为 0.558723。联合流程已跑通一个案例，完整联合对照和独立测试结论尚未完成。

- [应用与翻译详细说明](app/README.md)
- [共享接口](docs/INTERFACES.md) · [澄清算法与基线对比](docs/B_METHOD.md) · [评测工具](docs/A4_EVALUATION.md) · [课堂演示脚本](docs/DEMO_GUIDE.md)



