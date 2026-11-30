# A/B/C首次真实案例联调（2026-11-30）

## 版本与整合状态

测试版本为main提交e53a4830199d2de008f7665e541299ff039c9055。Git祖先关系检查确认A提交86b649a已随C分支整合进入main，因此没有再次合并或覆盖B/C实现；本机由feat/data-loader切换到main并快进到远端版本。

## 验证结果

- 核心测试64项、应用行为/HTTP测试20项全部通过，共84项。
- Git可见源码骨架检查通过。WSL未安装Node，改用Windows已有Node完成app/static/app.js语法检查；git diff --check通过。
- 从64,183篇真实语料重新检索language model compression，候选、顺序、分数与a3_dev_v2旧版固定池完全一致。
- 通过真实HTTP接口跑通：搜索→B提问→选择→C重排→完整日志→A4评测导出。静态页面、JS、CSS和健康检查均返回成功；本轮没有进行浏览器视觉验收。
- 30篇候选不增删、不重复，29篇排名位置改变。跳过与先看全貌保留初始排序。人工标签未改动。

## 本次案例

查询ig-dev-0002：language model compression。B生成Pruning和Knowledge Distillation两个选项；测试预先选择Knowledge Distillation，再在运行完成后读取标签评分。该选择是助手编写的冒烟测试动作，不是真人实验回答，也不是比较所有选项分数后挑选。

| 方法 | 本条查询固定池nDCG@10 |
| --- | ---: |
| no_ask初始排序 | 0.208657 |
| no_ask_rerank原查询重排 | 0.442023 |
| selective + 预设知识蒸馏选择 | 1.000000 |

1.0只表示本条查询在当前人工等级和固定池内达到理想前十排序，不表示全库检索完美。单案例、开发集、单人标签与脚本选择不能证明总体提升，后续仍需按预定规则记录10条开发查询的实际选择并统一比较。

本地日志、案例摘要和评测导出：`results/joint_smoke/20261130T075425688992Z/`。这些原始数据按.gitignore保留本地，不随本说明上传。仅一次查询的导出在A4全10任务清单中会显示1/10可评分、9条缺失运行，这是本次只跑一条的预期状态，不是9条程序失败。

## 本机运行方法（WSL）

```bash
cd /home/binshen/projects/IntentGraph
.venv/bin/python app/server.py \
  --pool results/candidate_pools/a3_dev_v2
```

打开http://localhost:8765，选择或输入language model compression，策略selective，选择Knowledge Distillation，再查看前后排序和下载日志。固定池模式只接受已有10条查询。测试时临时HTTP服务已正常关闭；用户执行上述命令可启动自己的服务。

自由查询全库模式：

```bash
.venv/bin/python app/server.py \
  --papers data/processed/litsearch_corpus/20261126T094214302110Z/papers.jsonl
```

两条启动命令任选其一；同一端口不能同时运行两个服务。全库自由检索不提供固定池评测导出，不能直接套用既有标签。

重跑本次评测导出：

```bash
.venv/bin/python scripts/score_fixed_pool.py \
  --pool results/candidate_pools/a3_dev_v2 \
  --labels data/evaluation/a3_dev_v2/single_review/review_single.jsonl \
  --runs results/joint_smoke/20261130T075425688992Z/evaluation_export.json
```

其他成员需要先取得对应的本地语料、候选池和评测标签，GitHub代码本身不包含这些被忽略的数据。
