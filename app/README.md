# C 本地试验：重排与一轮交互

## Acemap 在线检索（2026-11-30）

```bash
# 仅在线检索，无需本地论文文件
python app/server.py --acemap

# 本地与在线来源可在网页中选择
python app/server.py --papers PATH_TO_PAPERS.jsonl --acemap
```

`--acemap` 可单独使用或搭配 `--papers`，不能与模拟或固定评测池模式混用。默认 30 篇，上限由已有 `--limit` 控制（1–100）。中文先经过本地翻译，再把英文检索词发送到 `https://acemap.info/api/v1/work/search`；请求使用 `keyword`、`order=desc`、`page=1` 和 `size`，网络超时 15 秒，响应大小限制 5 MiB。没有后台批量抓取或自动重试。

适配器保留接口顺序，按 ID 和非空 DOI 去重，使用返回的标题和摘要；缺失摘要保持空串。有 DOI 时提供 DOI 链接，否则使用接口提供的网页链接。接口未提供检索分数，Candidate 的 `retrieval_score=0.0` 仅满足共享格式，不冒充 BM25 或 Acemap 相关性分数；这一语义写入运行日志。

运行日志记录来源、请求参数、时间、规范化候选及其 SHA256 快照、缺失摘要数量，后续澄清与重排使用同一候选池。Acemap 运行不允许导出旧固定池评测输入。在线失败保持在线错误状态，用户可选择本地来源重新搜索；不会隐式混合来源。

真实浏览器验证“语言模型压缩”返回 30 篇 Acemap 候选（本次 1 篇无摘要），生成知识蒸馏与微调方向，选择后同池重排成功，并可切回本地 30 篇候选。核验 320/390px 布局，无 JavaScript 错误。详细截图及日志在本机 `results/acemap_ui_check/`，是功能验收，不是相关性评测。

本地 `feat/search-ui` 已合入 A 的检索实现与 B 的澄清实现。C 的网页通过公开接口调用两者。

网页支持用真实论文检索、澄清、重排并保存结构化日志。`--demo` 是独立的模拟样例入口。

## 启动本地样例

基础英文检索与模拟样例只需 Python 3.11 或以上的标准库。中英翻译需要额外安装本地模型，配置方法见下文；搜索过程中不调用外部翻译服务。

在项目根目录执行：

```powershell
python app/server.py --demo
```

打开终端显示的 `http://127.0.0.1:8765`。Windows 也可双击 `app/start-local.cmd`；保持终端打开，按 Ctrl+C 停止。若端口占用，用 `--port 8766`。

这台机器另外在被 Git 忽略的 `.venv/runtimes/` 内安装了 Python 3.11.15，双击入口优先使用它；未修改系统 Python。其他机器无需相同目录，直接使用自己的 Python 3.11 即可。

```powershell
.\.venv\runtimes\cpython-3.11.15-windows-x86_64-none\python.exe app/server.py --demo
```

点击“模糊需求”→查看论文依据→选择“降低推理延迟”。论文列表应由 C 的重排计算就地更新顺序，并可用“前后对比”视图并排检查初始与最终排序。重新选择“模糊需求”后，可验证“先看全貌”保留初始排序；另外有明确需求、空结果两个预设场景。

模拟模式仅支持四个预设查询。输入其他文本会清楚报错，不能将固定选项冒充通用意图算法。实验策略菜单在模拟模式中仅用于检查交互路径，不能比较 B 的不同算法效果。

## 文件与交接

| 文件 | 职责 |
| --- | --- |
| `../src/intentgraph/reranking.py` | C 的统一重排与公共输入校验 |
| `workflow.py` | 一轮状态、重复点击、日志、A 格式的单次评测导出 |
| `backends.py` | 模拟样例及 A/B 公共接口适配，不实现 A/B 算法 |
| `server.py` | 本地 HTTP 入口，默认只监听 127.0.0.1 |
| `static/` | 查询、选项原文、排名对比与下载界面 |
| `tests/` | C 的行为与接口测试、可选浏览器检查 |

运行记录写入 `results/c_runs/<run_id>.json`，包含公开查询、候选、原始与最终完整排列、决策、选择、代码内容哈希、配置版本、数据版本、状态及分阶段耗时。`user_wait` 从服务端产生问题到收到回答计时，含浏览器/网络等待，不冒充纯人类思考时间；`system_total` 只累加翻译、检索、决策和重排耗时，不含文件写入与网络。

下载运行记录可保存等待状态或失败状态；只有完成的真实固定池运行可以导出 A 的评测输入。单次导出不是完整实验汇总；多任务合并需按同一方法和池版本校验 query_id 唯一。

## 重排方法与边界

`rerank(query, candidates, option)` 保持共享接口不变。仅使用标题、摘要、原始查询和所选 `intent_text`，无标签、隐藏目标、网络或模型读取。

- 在当前固定候选池计算 TF-IDF 文本表示，标题词频权重为 2。
- 词按 Unicode 字母/数字分割并转小写，移除少量英语虚词；未实现中文分词、翻译或语义模型。
- 最终分数为 `0.35 × 原查询余弦相似度 + 0.65 × 意图文本余弦相似度`。两个分量始终来自相同文本空间，不能混入 A 的原始检索分数直接相加。
- 权重为开发默认值，与 B 的词法代理采用相同比例；在仓库模拟样例上检查过，没有用测试集选参，也不声称最佳。先尝试等权时，模拟“延迟”选择未改变第一名，故改为更强调用户确认意图的固定比例；后续变化需在开发集评估并记录。
- `option=None` 使用同一模型仅按原查询重排。跳过、全貌和不提问由应用直接保留原顺序，不能用 None 替代。
- 所有候选恰好保留一次；分数并列保持初始排名。选项依据必须是当前池中标题/摘要的原文子串；依据论文不会得到人为加分。

这是透明、低成本的词法基线。原查询权重非零不等于已解决语义偏题，同义词、词形变化和长文本仍有限制；真实检索收益需交给 A 的独立标签检验。

## 运行 A/B 与真实论文

本机论文库用 A 的脚本从固定版本的 LitSearch `corpus_clean` 下载，逐片校验并规范化，共 64,183 篇。将以下命令中的路径换成相应的本地文件即可。当前机器的文件是 `data/processed/litsearch_corpus/20261129T222909282265Z/papers.jsonl`。

```powershell
python app/server.py --papers PATH_TO_PAPERS.jsonl
python app/server.py --pool PATH_TO_FROZEN_POOL
```

`--papers` 使用 A 的检索实现建一次索引，每次搜索复用该实例。默认沿用 `bm25-v1`。安装 `requirements-retrieval.txt` 后可加 `--profile bm25-v2`，配置和日志会记录所选检索版本。固定池沿用生成时的检索配置。`--pool` 读取 A 的 `manifest.json` 和 `pools.jsonl`，核对完整状态、SHA-256、查询 ID、候选字段与唯一性，不重新检索、不修改候选。两个模式都调用 B 的 `decide`；占位或异常会明确报错，不自动退回模拟数据。

真实论文库支持英文查询；配置本地翻译后也支持中文输入。固定池模式只接受池中的原始查询，保留其 query_id。应用不读取 `data/evaluation/`；用户真实完整目标和人工标签应由独立评测流程管理。

真实固定池完成运行后，“导出评测输入”提供 A4 格式的 method、真实 pools_sha256、query_id、status、asked 与 final_order，完整日志另存。没有 A 的真实候选池时不伪造池校验值。

## 主题和本地中英翻译

右上角“浅色主题 / 深色主题”按钮切换黑白主题，浏览器记住选择。中文查询先翻译为英文，再调用已有 A/B/C 流程；页面显示实际英文检索词，研究方向以中文和英文并列显示。选项依据、论文标题及摘要保留原文；译文只辅助阅读，不替换算法中的英文选项，也不改写评测标签。

这台 WSL 的 `.venv` 已安装依赖，模型已下载到项目内。其他组员首次配置时，在项目根目录执行：

```bash
.venv/bin/python -m pip install -r requirements-translation.txt
.venv/bin/python scripts/prepare_translation.py
```

若虚拟环境由 uv 创建且没有 pip，可用 `uv pip install --python .venv/bin/python -r requirements-translation.txt`。下载需联网；下载脚本复用已校验的压缩包，并保留中断的 `.part` 文件供重试。两个压缩包合计约 145 MB，解压后约 172 MB，均被 Git 忽略。无需 API Key，完成配置后在 CPU 上本地翻译，首次使用需要加载模型。

在本机 WSL 启动完整论文库：

```bash
cd /home/binshen/projects/IntentGraph
.venv/bin/python app/server.py \
  --papers data/processed/litsearch_corpus/20261126T094214302110Z/papers.jsonl
```

若旧服务正在运行，先在原终端按 Ctrl+C，再执行上述命令。打开 `http://127.0.0.1:8765`，可试“语言模型压缩”或“我想找用知识蒸馏压缩大型语言模型的论文”。任意中文需求应使用 `--papers`；`--pool` 仍只接受与冻结查询匹配的英文译文，`--demo` 仍限于预设示例。

翻译采用 [Argos 1.9 中英模型](https://github.com/argosopentech/argospm-index/blob/main/index.json)，以 CTranslate2 的 CPU int8 推理运行，并补充常见研究方向术语表。通用句子由模型翻译，不依赖固定示例；机器翻译对专有名词和不完整短语可能不准，可参考页面显示的译文改写查询。为避免静默截断，超过 256 个子词的翻译输入会提示缩短。缺少模型或翻译失败时，中文检索明确报错；方向翻译失败时保留英文选项并提示。

日志新增 `input_text`（用户原始输入）、`translation`（译文、方向中文名称和模型版本）以及翻译耗时。核心 Query / Option 接口保持不变。模型来源、文件大小及固定 SHA256 保存在本地 `data/processed/translation_models/manifest.json`；校验值用于固定本次下载版本，不声称是官方发布的校验文件。

## 验证

```powershell
python -m unittest discover -s app/tests -p "test_*.py" -v
python app/tests/scaffold_check.py
node --check app/static/app.js
git diff --check
```

共享 `scripts/verify_scaffold.py` 会扫描所有子目录，包括被 Git 忽略的虚拟环境。在本机扫描到 Python 附带的旧 Tcl 示例后出现 TabError，因此 C 的辅助入口仅将 Git 可见的项目源码复制到临时目录，并运行原版共享检查；没有修改共享脚本或跳过项目源码。

本地验证：Python 3.11.15 下 19 项行为/HTTP 测试通过；Playwright 1.65.2 配合已有 Chromium 完成真实浏览器操作，320px / 390px 无横向溢出、没有 JavaScript 页面错误。所有流程检查使用模拟数据，不构成真实检索效果结论。

可选浏览器检查需要 Playwright（应用运行本身不需要）。安装在独立的测试环境后运行：

```powershell
python app/tests/browser_check.py
```

也可通过 `--browser PATH_TO_CHROMIUM` 使用已有 Chromium。脚本自动启动并关闭临时本机服务，验证实际点击、键盘选择、日志下载、全貌、旧选择、空结果、错误恢复和窄屏布局；截图与报告放在 `results/c_browser/`。

## 尚待真实交接

- 使用 A 的固定候选池和相关性标签做正式评分。
- 真人试用、正式演示录屏与组员独立启动验收。
- HPC 的访问方式尚未在这台机器验证。若在远程机器运行，可沿用只监听回环地址的设置并使用学校允许的端口转发；不会自动开公网监听。
- 刷新页面或服务重启后需重新搜索；已写入的 JSON 日志保留。当前内存交互状态没有跨重启恢复。

### 2026-11-30 翻译和主题验证

WSL Python 3.11.16：64项核心测试及27项应用测试通过。Chrome浏览器检查了真实中文查询、双语方向、选择重排、两种主题及320/390px布局；模拟交互回归也通过，无JavaScript页面错误。详细截图与机器报告保存在本机 `results/translation_ui_check/`。这些检查验证功能可用性，不构成翻译质量或检索收益结论。
