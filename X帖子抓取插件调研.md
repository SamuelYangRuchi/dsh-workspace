# X（推特）帖子抓取 · DSH 插件调研

> 2026-11-29 · 只调研、未安装 · 宿主环境：@deepseek-ai/dsh 0.2.1-rc.2，Android arm64，node v26.4.0

## 一句话结论

**插件市场里没有「免订阅、纯爬 X 帖子」的专门插件。** 能拿到 X 内容的路线分三类：

1. **Grok / xAI 搜索类插件**（付订阅或 API 额度，合规、实时、结构化）← 真拿 X 数据的主路；
2. **通用浏览器/网页抓取类插件**（多数依赖桌面 Chrome 或本地浏览器引擎，Android 手机上基本不可用）；
3. **RSS / Nitter 路线** —— 已死：Nitter 全线关闭（实测 `nitter.net` 显示 "is offline"），RSSHub 公共实例 `rsshub.app/twitter/...` 返回 404。

---

## 一、市场接入前提（先看这条）

本机 profile 已启用插件市场 bundle（`@deepseek-ai/dsh-experimental-plugin-market-bundle`），但市场**默认没有索引源**，所以「设置 → 插件 → 发现（Discover）」是空的。需先手工加索引：

- 设置 → 插件（Plugins）→ **发现（Discover）** → **Add index source** → 填
  `https://aaamechanic.github.io/dsh-plugin-market/index.json`
  （实测 HTTP 200，3,240,323 字节，format 1，3315 个插件）
- 该索引自述「只保留可在 DSH 0.2.1-rc.5 上安装的版本」，而**本机 runtime 是 0.2.1-rc.2** —— 索引里搜得到 ≠ 本机能装。
- 下面每项的「本机兼容」列，是我用宿主自己的兼容判定函数 `evaluatePluginCompatibility()`（`dsh-app-boot/lib/index.js`）对**索引列出的那一个版本**逐个实跑的结果，不是推测。
- 安装方式（本次不执行）：Discover 里点安装，或 `dsh plugin --profile web add <包名>`；装前建议先备份 `DSH_HOME/profiles/web`。

---

## 二、候选插件总表

| # | 插件（索引版本 → npm 最新） | 能干什么 | 前置条件 | 费用（官方价） | 本机兼容 | 手机可用 | 结论 |
|---|---|---|---|---|---|---|---|
| 1 | `dsh-plugin-subscriptions`（0.9.12 → 0.9.15） | 把订阅账号接入 DSH，自动注册 **`x_search`** 工具（Grok 托管的 X 搜索，返回 answer + citations） | 设置→订阅→Grok 走官方 OAuth 登录即可；**不需要 API key、不需要 OAuth Client ID** | 订阅费：新 X Subscription Plus $8/月起（旧 X Premium / SuperGrok 账号继续有效） | **PASS** | ✅ | ★ **首选**（前提：你有会员） |
| 2 | `@goodandready/dsh-grok-xsearch`（0.3.30 → 0.3.34） | 6 个 X 专用工具：`x_search` / `x_author_profile` / `x_trending_topics` / `x_fact_check_notes` / `x_thread_reader` / `x_find_experts` | **SuperGrok 或 xAI API 额度**（明确写了 X Premium 不够）+ **自备 xAI OAuth Client ID**（`grokClientId`，作者文档没给申请入口，代码里无默认值，留空直接报错） | xAI 计费：$5/1k posts + $10/1k 用户资料 + token 费 | **PASS** | ✅ | 功能最强，但 OAuth Client ID 是硬门槛，装前要先确认能拿到 |
| 3 | `dsh-grok-kit`（0.2.9 → 0.2.13） | 把 Grok 当模型接入 DSH，主循环里融合 web/X 搜索；也可单独调 `x_search` / `grok_web_search` | Grok 官方 OAuth（兼容 X Subscription / SuperGrok / X Premium），无需 client id | 订阅费 | **PASS** | ✅ | 顺带要 Grok 聊天才划算；只想要 X 搜索则太重（会改模型/供应商层） |
| 4 | `dsh-web-search-pro`（0.2.3 → 0.2.4） | 多引擎 + 平台搜索，含 X 平台 | 桌面 Chrome + `opencli` + 浏览器扩展（用你日常 Chrome 登录态） | 免费（可配付费引擎） | PASS | ❌ 手机不可用 | 桌面方案 |
| 5 | `@stifer/dsh-harvest`（0.2.0） | 多平台调研流水线（含 twitter 通道） | 同上是 `opencli` 浏览器桥；README 声明目标平台 Win/macOS/Linux | 免费 | PASS | ❌ 手机不可用 | 桌面方案 |
| 6 | `dsh-moli`（1.1.20 → 3.2.0）/ `dsh-browser-playwright-codex` | 本地无头浏览器抓 JS 渲染页、登录态页面、截图/PDF | 本机浏览器引擎（Moli Rust 二进制 / 桌面 Playwright profile） | 免费 | PASS | ❌ / 未验证 Android | 抓 X 需先登录 cookie，风控高、易碎 |
| 7 | `@jayyuen66/dsh-scrapling`（0.1.5 → 0.2.0） | Scrapling 通用抓取（CSS/XPath、登录会话、浏览器渲染） | Python + 浏览器引擎 | 免费 | **REJECT**：`engines.dsh: ^0.2.3-alpha.3` | ❌ | 本机版本装不了 |
| 8 | `dsh-grok-provider`（1.0.6） | Grok 模型接入 | — | — | **REJECT**：peer 仍锁 0.1.5-rc.2 | ❌ | 装不了 |

---

## 三、不装插件的现成办法（已实测）

- **`r.jina.ai` 阅读器**：`curl -s https://r.jina.ai/https://x.com/<handle>` 能读出公开账号主页的帖子正文（用 `elonmusk` 实测通过，含置顶、引用、图片链接）。但 **X 搜索页/时间线会跳登录墙**（`x.com/search?...` → onboarding 登录页），拿不到。
- **内置 AI 浏览器**（本机已启用 `tool-browser`）：能打开 x.com，你手动登录一次后可读时间线；但慢、易触发验证，不适合批量。
- **免费公开 JSON API（实测，无需 key/登录）**：
  - `https://api.fxtwitter.com/<user>/status/<id>` → 单条帖子全文/媒体/作者/互动数（HTTP 200）
  - `https://api.vxtwitter.com/<user>/status/<id>` → 同上，备用
  - `https://api.fxtwitter.com/<user>` → 账号资料
  - 缺点：**只有单条，没有时间线/搜索**；需要先用 jina 或 web_search 拿到帖子 ID。
- 结论：**只盯几个账号的最新帖** → jina 免费够用；**关键词搜索 / 实时 / 批量** → 付费 API（见四·五），不必用 Grok。

## 四、没有会员时的付费 API 路线（需配小脚本或 MCP，市场上无现成插件）

| 通道 | 价格 | 备注 |
|---|---|---|
| [twitterapi.io](https://twitterapi.io/pricing/details) | **$0.15/1k 推文**（$0.00015/条，每次最低 15 credits）；Business 订阅最低到 $0.00008/条 | 有 advanced search / user last tweets / replies / quotes / community 等端点；最便宜 |
| [xAI x_search API](https://docs.x.ai/developers/tools/x-search) | **$5/1k posts + $10/1k 用户资料** + token 费 | 官方合规通道 |
| Apify Twitter Scraper | 按 Apify 用量计费 | 需先充 Apify |
| X 官方 API | 官方档位（Basic 起，较贵） | 合规但成本最高 |

**现成 MCP 服务器**（DSH 已内置 MCP client，可像现有 `collab` 一样 insert 到 `cordis.patch.yml`）：
- `agent-twitter-client-mcp`：cookie 登录，免费，但**违反 X ToS、有封号风险**；
- `@granitebps/twitter-mcp`：走 Rettiwt，需要 `RETTIWT_API_KEY`。

## 四·五、不消耗 Grok 额度的路线（用户有 X 会员，但不想占 Grok 额度）

> X Subscription 的 Grok / Cursor 是**共享用量池**（官方文档：included usage pool covers Grok Bot usage and Grok models across Grok and Cursor）。所有 `x_search` 类插件本质都是让 Grok 跑一次模型 + 抓帖子，所以会占这个池子。要绕开就**别经过 Grok**。

**方案 A：完全免费（零模型额度）**

| 环节 | 用什么 | 实测 |
|---|---|---|
| 盯账号时间线 | `r.jina.ai/https://x.com/<handle>` | ✅ 能读出最新一批帖子正文（含置顶/引用/图片链接） |
| 单条帖子详情 | `api.fxtwitter.com/<user>/status/<id>` 或 `api.vxtwitter.com/...` | ✅ 200，返回全文/媒体/互动数，无需 key |
| 关键词发现 | DSH 自带 `web_search`（`site:x.com <关键词>`） | ✅ 本机可用；再用 fxtwitter 按 ID 补全文 |
| 登录态浏览 | 内置 AI 浏览器手动登录 x.com | ✅ 可用，但慢、易触发验证，不适合批量 |

限制：jina 有速率限制；web_search 只覆盖被搜索引擎收录的帖子；没有完整分页/历史回溯。适合「每天看几十条」。

**方案 B：极便宜付费，也不碰 Grok（推荐给需要搜索/批量）**

- 数据源 [twitterapi.io](https://twitterapi.io/pricing)：**$0.15/1k 推文**（每次最低 $0.00015），有 advanced search / 用户最新帖 / 回复 / 引用等端点；新账号注册送免费 starter credits（31 天有效）。
- 接法：市场里没有专门插件，但有**现成 MCP server**（`twitterapi-mcp` / `twitterapi-mcp-server` / `@afftar/twitterapi-mcp`），环境变量 `TWITTERAPI_API_KEY` 即可；DSH 已内置 MCP client（现有 `collab` 就是这么接的），可 insert 到 `cordis.patch.yml`，装完直接多出搜索/时间线工具。
- 成本对比（取 20 条帖子）：

| 路线 | 费用 | 占 Grok 额度 |
|---|---|---|
| Grok `x_search`（订阅内或 xAI API） | 约 $0.10（$5/1k posts，另加 token；订阅内则扣共享池） | **是** |
| twitterapi.io | 约 **$0.003**（300 credits） | 否 |
| FxTwitter + jina | $0 | 否 |

→ 同样 20 条帖子，twitterapi.io 比走 Grok 便宜约 **33 倍**，还不碰你的订阅额度。

**方案 C：不建议**：用浏览器自动化拿你的 X 登录 cookie 去抓（免费，但违反 X ToS、有封号风险，且非常易碎）。

## 五、建议顺序（按你的情况修订）

1. **要关键词搜索 / 批量 / 稳定** → 接 twitterapi.io 的 MCP（$0.15/1k 推文，充 $1 能抓约 6600 条；不占 Grok 额度）。
2. **只是每天盯几个账号** → 先零成本：jina 读主页 + fxtwitter 补单帖，不用装任何东西。
3. **X 会员留着**：Grok 只在你真人想用时用，不要拿来跑抓取。
4. **不建议**：`dsh-plugin-subscriptions` / `dsh-grok-xsearch` / `dsh-grok-kit`（都走 Grok，会占额度）；harvest / web-search-pro / playwright（手机跑不动）；RSS/Nitter（已死）；scrapling / grok-provider（版本不兼容）。

## 六、本次没做的事

- 没有安装任何插件，没有改 `cordis.patch.yml` / profile / DSH 配置；
- 只读了市场索引、插件 README/源码、官方文档，并做了网络连通与兼容性实测。
