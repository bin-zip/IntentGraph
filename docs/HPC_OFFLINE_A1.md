# HPC 离线启动 A1

2026-11-26。HPC HTTPS 证书链问题仍待学校管理员确认。不要关闭 TLS 校验，也不要随意信任连接中拿到的证书。

## 离线包内容

`intentgraph_a1_offline.zip` 解压后产生独立目录：

```text
intentgraph-a1-offline/
├── intentgraph_a1.bundle    # feat/data-loader 分支及完整提交历史
├── litsearch_snapshot/
│   ├── snapshot.json       # 下载来源、版本、时间与原始文件 SHA256
│   └── raw/                # 官方响应，含100条原始语料记录
└── README_OFFLINE.md
```

论文下载发生在本地电脑，通过正常验证的官方 HTTPS 接口；上传包不包含已经规范化的真实论文或评价指标。正文规范化与质量统计由用户在 HPC 执行。

## 操作

将 ZIP 上传到自己的 HPC 主目录。在该目录执行：

```bash
module load python/3.11.7-gcc-12.3.0
python3 -m zipfile -e intentgraph_a1_offline.zip .
cd intentgraph-a1-offline
git clone -b feat/data-loader intentgraph_a1.bundle IntentGraph
cd IntentGraph
git remote set-url origin https://github.com/bin-zip/IntentGraph.git
python3 scripts/verify_scaffold.py
python3 -u scripts/prepare_litsearch.py --snapshot ../litsearch_snapshot
```

此处 git clone 从本地文件读取，不联网；设置 origin 地址也不发网络请求。保留真实 Git 提交历史，网络恢复后可从该仓库继续协作。

如果已存在同名目录或已有修改，不直接重复解压覆盖，也不删除；先检查目录状态。本离线工作副本在独立文件夹内，不覆盖此前主目录中的 IntentGraph 或先导工程。

## 验收

成功输出应包含 COMPLETE、规范化论文数、缺失统计、引用统计和 summary.json 路径。真实统计值必须以 HPC 实际输出为准。

若出现校验错误，保存输出与 failure.json；不要改写快照校验值来强行通过。此时没有完成 A1。若通过，把终端输出和 summary.json 提供给项目组，再进行 A2 检索。

## 恢复网络协作

GitHub 地址已保存在 origin 中。学校确认代理/证书配置并完成 GitHub 身份验证后，再执行 git fetch origin。当前不要运行 git pull 等依赖网络的步骤来验证离线包。

第一次克隆后，可用 git status 与 git log -1 --oneline 查看分支和版本。本步骤尚未合并到 main，不应对其他成员的主线开发造成影响。
