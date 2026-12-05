# DSH Workspace

**AI automation experiments built entirely on an Android phone** — no laptop involved.
一个跑在 Android 手机上的工作区：视频自动剪辑流水线、X/Twitter 数据抓取调研、游戏资源解包脚本。

> Author: [SamuelYangRuchi](https://github.com/SamuelYangRuchi) · 2026
> Runtime: Android 11+ · Node.js · ffmpeg (GPL build) · [DeepSeek Harness](https://deepseek.com) as the agent

---

## Highlights

### 1. 手机端一键出片：HDR 素材 → 竖屏成片

从相册里最长的 HDR 素材直接产出可发布的 1080×1920 成片，全流程在手机 ffmpeg 上完成：

- **HDR (HLG) → SDR 色调映射**：`zscale + tonemap=hable`，解决 HDR 素材发灰/过曝
- **多段精选 + 0.6s 交叉淡化**：83 秒素材里挑 8 段串成 54.7 秒
- **配乐现场合成**：纯 Python 生成 55 秒 C 大调钢琴 + 弦乐，不依赖曲库/版权
- **响度归一**：`-16 LUFS / TP -1.5 dB`，手机外放与各平台通吃
- **中文字幕烧录**：ASS + Noto CJK，片头标题 / 中段文案淡入淡出
- **低负载渲染**：`nice 19` + 2 线程，手机上跑不烫手

记录见 [`成片/说明.md`](成片/说明.md)，可复用的 POC 脚本见 [`调研/poc/`](调研/poc/)。

### 2. 视频理解与剪辑工具链调研

面向「在手机上把视频看懂再剪出来」的完整调研：模型能力、工具边界、成本与可行性，附总报告。
见 [`调研/`](调研/) — 媒体工具链 / 总报告 / 插件与能力。

### 3. X (Twitter) 帖子抓取方案调研

横向对比 6 条抓取路径（官方 xAI `x_search` API、第三方 MCP server、浏览器注入等），标注每条的
**计费**（如 `$5/1k posts + $10/1k 用户资料`）、**准入门槛**（OAuth Client ID / API Key）和合规风险。
见 [`X帖子抓取插件调研.md`](X帖子抓取插件调研.md)。

### 4. 二进制资源解包

`LZ4` 压缩的 RPG Maker `.rvdata2` 数据解包脚本（Python 实现），见 [`脚本/unlz4.py`](脚本/unlz4.py)。

---

## Layout

| Path | What |
|---|---|
| `调研/` | 视频理解与剪辑工具链调研、总报告、插件能力梳理 |
| `调研/poc/` | ffmpeg 剪辑 POC 脚本（probe / extract / edit / 硬字幕 / bench / 安装） |
| `成片/说明.md` | 一次完整出片的参数与结果记录 |
| `X帖子抓取插件调研.md` | X 数据抓取路径横向对比与计费 |
| `脚本/unlz4.py` | LZ4 解包 |
| `work/package.json` | 临时 Node 工程依赖声明（`node_modules` 未提交） |

## Local-only (intentionally not committed)

抓取缓存（`hl_lb.json` 37 MB）、预览帧（17 MB）、RPG Maker 存档（13 MB）、第三方二进制
（`7zz` 5.3 MB）、`node_modules/`、抓网页留下的中间 html/txt —— 都可再生成，不进仓库。

## License

MIT — see [`LICENSE`](LICENSE).
