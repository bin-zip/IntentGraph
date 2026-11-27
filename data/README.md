# 数据区域

A 负责记录真实来源、版本、处理范围、字段和哈希。真实数据不随仓库提交。首步获取方法见 [A1 数据准备](../docs/A1_DATA_PREPARATION.md)，输出位于 `processed/litsearch_sample/<UTC时间戳>/`；有完整 summary.json 才表示该次处理成功。

后续按需创建：`raw/` 原始数据；`processed/` 规范化论文与图；`queries/` 公开查询；`evaluation/` 隐藏目标和人工标签。后三人的算法不能读取 evaluation 区域。

不要把大型原始数据提交 Git。统一 ID，保留原文和来源。模拟数据位于 examples，不应混入正式数据。

当前 A1 开发样本已验收，实际文件位置、质量与组员使用边界见 [A1 数据验收与组员交接](../docs/A1_DATA_REPORT.md)。这不是正式实验语料。

后续已扩充到64,183篇完整语料，实际路径、缺失情况和运行命令见 [全库说明](../docs/A2_FULL_CORPUS.md)。

A3 开发任务的公开查询位于 `queries/a3_dev_v1/`；隐藏目标、来源参考ID、划分和待标注模板位于被Git忽略的 `evaluation/a3_dev_v1/`。候选池与使用规则见 [A3说明](../docs/A3_QUERY_POOLS.md)。
