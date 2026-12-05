# DSH 手机工作区同步

> 由 DeepSeek Harness（Android）从手机本地工作区挑选同步 · 仓库私有
> 首次同步：2026-12-05 · 账号 `SamuelYangRuchi`

## 这是什么

手机上的个人工作区 `个性化潮玩！` 里值得做版本管理的那部分：调研笔记、POC 脚本、成片记录。
纯抓取缓存、大体积素材、二进制工具没有同步进来（见下方「未同步」）。

## 目录

| 路径 | 内容 |
|---|---|
| `X帖子抓取插件调研.md` | X（Twitter）帖子抓取插件的调研 |
| `调研/` | 视频理解与剪辑工具链调研、总报告、插件与能力梳理 |
| `调研/poc/` | ffmpeg 剪辑 POC 脚本（探测 / 抽取 / 硬字幕 / bench / 安装） |
| `成片/说明.md` | 成片《池 塘 边》一键出片记录（参数、响度、字幕方案） |
| `脚本/unlz4.py` | LZ4 解包脚本 |
| `work/package.json` | 临时 Node 工程的依赖声明（`node_modules` 未同步） |

## 未同步（有意排除）

| 内容 | 大小 | 原因 |
|---|---|---|
| `hl_lb.json` 等抓取缓存 | 37 MB | 一次性抓取结果，可重抓 |
| `调研/poc/frames/` + `sheet.png` | 17 MB | 成片预览帧，派生产物 |
| `savework/` | 13 MB | RPG Maker 存档数据（`.rvdata2`） |
| `tools/7zz`、`7zzs` | 5.3 MB | 第三方二进制 |
| `work/node_modules/` | 5.5 MB | 可由 `npm i` 还原 |
| 根目录 html/txt/json | — | 抓网页留下的中间文件 |

## 维护

- 本地克隆：`/data/user/0/com.deepseek.harness/files/gh/dsh-workspace`
- 推送凭据用 token 临时注入，**不要**把 token 写进仓库或 `.git/config`
