# 数据区域

A 负责记录真实来源、版本、处理范围、字段和哈希。真实数据不随仓库提交。首步获取方法见 [A1 数据准备](../docs/A1_DATA_PREPARATION.md)，输出位于 `processed/litsearch_sample/<UTC时间戳>/`；有完整 summary.json 才表示该次处理成功。

后续按需创建：`raw/` 原始数据；`processed/` 规范化论文与图；`queries/` 公开查询；`evaluation/` 隐藏目标和人工标签。后三人的算法不能读取 evaluation 区域。

不要把大型原始数据提交 Git。统一 ID，保留原文和来源。模拟数据位于 examples，不应混入正式数据。
