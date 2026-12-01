# IntentGraph 海报

横版 2560×1600，中英两版，PNG 和 PDF 各一份。

| 文件 | 内容 |
| --- | --- |
| `IntentGraph-poster-zh.png` / `.pdf` | 中文版 |
| `IntentGraph-poster-en.png` / `.pdf` | 英文版 |
| `src/poster.html` | 海报源文件，`?lang=en` 切换为英文 |
| `src/flow.json` | 名次流向图的数据（"math reasoning" 选「思维链」前后的名次） |
| `src/graph-zh.png`、`src/graph-en.png` | 演示界面里意图图谱的截图 |
| `src/qr.svg` | 指向 github.com/bin-zip/IntentGraph 的二维码 |
| `src/render.js` | 导出 PNG 和 PDF 的脚本 |

海报分三栏：我们做了什么、有什么用、我们的优势。

- 示例是演示系统在 ACL Anthology 2021–2024 论文库上的真实输出：查询 "math reasoning"，选「思维链」后 NUMCoT 从第 29 名升到第 1 名。
- 评测数字来自 [`docs/B_METHOD.md`](../B_METHOD.md)，都是答案重放（Qulac 式）的模拟评测结果，不是人工标注。

## 重新导出

需要 Node 和 Playwright（Chromium）。字体从 Google Fonts 加载，所以需要联网。

```bash
npm i playwright && npx playwright install chromium
node docs/poster/src/render.js zh
node docs/poster/src/render.js en
```

导出结果会覆盖 `docs/poster/` 下的 PNG 和 PDF。改了文字之后，如果脚本提示 overflow，说明有内容超出了卡片，需要再精简文字。
