# 比赛版 · AI 智能功能前端联调验证记录（booking-frontend）

> 项目：校园自习室/场地分时段预约系统（CRBS）— 比赛版 AI 原生增强
> 依据：`specs/AI智能功能与演示环境实现约定.md` §1/§2/§3（契约 V1）
> 验证日期：2026-12-15 18:13–18:37（Asia/Shanghai） ｜ 验证人：前端开发（frontend-ai）
> 结论：**智能助手页（4 区块）+ 导航/首页入口 + 详情页高峰提醒/冲突替代全部完成；真实 8080 最终构建 UI 联调 73/73 通过；单 jar 同源（demo/H2，8092）同脚本 73/73 通过；原 98 项前端联调回归 98/98 通过（未改 `verify.mjs` 任何断言）；预联调 mock+jsdom 74/74 通过；未发现 AI 接口侧缺陷，无控制台报错；未遗留功能性问题。**

---

## 1. 验证环境与方法

| 项 | 说明 |
| --- | --- |
| 后端（8080，MySQL） | Spring Boot 最终构建（jar `18:29:19`，8080 于 `18:30:05` 重启），MySQL 模式，**无 API Key**，`/api/ai/status` → `mode=local, llm_enabled=false, provider=local-rules, model=null` |
| 前端（8081 分离） | 静态服务 `python -m http.server 8081 --bind 127.0.0.1 --directory 比赛版-AI原生代码创意编程/booking-frontend`，`http://127.0.0.1:8081` |
| 同源单 jar（8092，demo/H2） | `booking-backend-1.0.0.jar --spring.profiles.active=demo --server.port=8092` + 临时 H2 路径 `.tmp/frontend-ai/demo-db`；页面与 `/api` 同源 `http://127.0.0.1:8092`（验证单 jar 静态资源与 `api.js` 同源 `location.origin`；验证后进程已关闭，不占 8090/不动 MySQL） |
| 数据库 | 8080：MySQL `campus_booking`，联调基线：6 有效用户（+1 禁用）、5 开放场地（+1 下线）、8 时段、8 条有效预约（+1 条逻辑删除）；种子预约日期为 `2026-12-13/14`（历史数据，非今天/明天）。8092：H2 demo 每次启动重置种子（种子日期相对当天，12-15/16） |
| 验证工具 | Node 20.18.1 + jsdom 22.1.0（`.tmp\jsdom-env`）；页面内 `fetch` 注入 Node 原生 fetch，请求真实打到对应端口；`window.onerror` / `unhandledrejection` / `console.error` 全量捕获 |
| 真实联调脚本 | `booking-frontend/scripts/verify-ai.mjs`（本次新增，73 项；`AI_WEB`/`AI_API` 指定前后端地址，`AI_OUT` 指定结果文件前缀；使用 student01/02/03 与基线，自动清理新建预约） |
| 旧回归脚本 | `booking-frontend/scripts/verify.mjs`（**未改动**；98 项） |
| 结果产物 | 8080：`docs/ai-ui-verify.log` / `docs/ai-ui-verify-result.json`（73/73，最终构建 18:34）；8092 同源：`docs/ai-ui-verify-8092.log` / `docs/ai-ui-verify-8092-result.json`（73/73）；旧 98 项：`docs/legacy-verify.log` / `docs/legacy-verify-result.json`；预联调：`docs/ai-mock-test.log`（74/74） |
| 局限 | jsdom 不执行布局/绘制，也不实现真实页面跳转（仅捕获 `navigation` 调用）；CSS 视觉与 600px 响应式建议再用真实浏览器人工过一遍 |

> 时序说明：旧 98 项回归先跑（18:26，98/98）；AI UI 联调在 18:23 构建上先通过一轮（18:27–18:29，73/73），backend-ai 切最终构建（18:30，仅 FAQ 一条文案 + 无用 import 微调）后在最终构建上于 18:34 重跑 73/73；随后用同一 jar 的 demo/H2 在 8092 同源跑 73/73（18:35）。AI UI 联调通过真实预约自然制造了「较忙/紧张」高峰标签（8080：12-16 13:00–14:00 占用 2/5=较忙；8092：13:00–14:00 占用 3/5=紧张），结束后已取消全部新建预约并清理 `id>9` 行，数据恢复基线。

### 1.1 为什么用 jsdom
与既有 `verify.mjs` 同理：当前沙箱禁止创建 mojo 命名管道，headless Edge 无法启动；Node + jsdom 在进程内执行真实页面脚本与真实 DOM 事件，`fetch` 真实访问 8080。局限见上表。

---

## 2. 交付文件清单

### 2.1 新增

| 文件 | 说明 |
| --- | --- |
| `ai-assistant.html` | 智能助手页：顶部模式徽标与人工确认/降级原则、未登录提示；① 自然语言预约（输入 + 6 个示例 chips + 解析结果/候选/确认）；② 智能推荐（日期/类型/人数/时段 + 推荐卡片）；③ 规则问答（输入 + 推荐问题 chips + 回答/出处/建议）；④ 高峰提醒（日期 + 占用率/标签/免责说明/错峰建议） |
| `js/ai.js` | 智能助手页逻辑：`GET /api/ai/status`、解析/推荐/问答/高峰/替代；**解析结果绝不自动提交**（必须点「确认预约 / 预约这个 / 改约这个」→ `UI.openModal` 二次确认 → 才 `POST /api/reservations`）；1004 冲突 → `POST /api/ai/alternatives` 内联展示替代并可「改约这个」再走确认提交；未登录解析/推荐/预约引导登录；所有 AI 文本经 `UI.escapeHtml` 转义；统一事件委托 |
| `css/ai.css` | 智能助手页、首页 hero 入口、详情页高峰标签与冲突替代弹窗样式；仅用 `tokens.css` 变量、不改 `tokens.css`；含 900px/600px 响应式（候选/推荐/高峰行堆叠） |
| `scripts/verify-ai.mjs` | 真实后端 UI 联调脚本（73 项），运行结束（含失败路径）自动取消本次新建预约；输出 `docs/ai-ui-verify.log` 与 `-result.json`；支持 `AI_WEB`/`AI_API`/`AI_OUT` 环境变量（用于 8092 同源单 jar 验证） |
| `docs/ai-integration-check.md` | 本文档 |
| `docs/ai-ui-verify.log` / `docs/ai-ui-verify-result.json` | 8080 最终构建 AI UI 联调逐条记录（73/73，18:34） |
| `docs/ai-ui-verify-8092.log` / `docs/ai-ui-verify-8092-result.json` | 单 jar 同源（8092 demo/H2）AI UI 联调逐条记录（73/73，18:35） |
| `docs/ai-mock-test.log` | 预联调 mock+jsdom 逐条记录（74/74，脚本为临时测试 `.tmp/jsdom-env/ai-ui-test.mjs`，不随前端交付） |
| `docs/legacy-verify.log` / `docs/legacy-verify-result.json` | 旧 98 项回归逐条记录（98/98） |

### 2.2 修改（尽量小、保持旧行为）

| 文件 | 改动 |
| --- | --- |
| `js/ui.js` | 顶栏导航新增 `{ key:'ai', href:'ai-assistant.html', text:'智能助手' }`，所有角色（含未登录）可见；其余逻辑不动 |
| `index.html` | hero 区新增入口按钮「✦ 试试智能助手」+ 一句能力说明；引入 `css/ai.css`；其余结构不动 |
| `detail.html` | 引入 `css/ai.css`；图例下方新增 `<div class="peak-banner" id="peak-banner" hidden></div>` |
| `js/detail.js` | ① 高峰提醒：`GET /api/ai/peak?date=`（`skipAuthRedirect`、失败静默）；矩阵上方渲染 `#peak-banner`，格子增加 `data-peak` 与 `.slot-peak-tag`（较忙/紧张）；② 1004 且 `msg` 含「已被预约」→ `POST /api/ai/alternatives` 弹窗展示同场地相邻空档/其他场地同时段/其他场地相邻时段，点「改约这个」：同场地→切日期刷新矩阵并弹确认框；其他场地→跳 `detail.html?id=&date=&slot=` 并自动弹确认；③ 支持 `?date=&slot=` 带参定位自动确认；其余预约/矩阵/登录逻辑不变（确认框仍用 `UI.openModal`，提交仍走 `Store.reservations.create`） |
| `js/api.js` | 仅调整 `API_BASE` 默认值（应 demo-deploy 单 jar 同源部署要求）：`window.CRBS_API_BASE` 优先；非 8081/5500 的 http(s) 同源用 `location.origin`；8081/5500、`file://`、jsdom 回退 `http://localhost:8080`。`Api.request` 等核心逻辑未动 |
| `booking-frontend/docs/*` | 新增本记录与上述验证产物 |

**未改**：`css/tokens.css`、`css/pages.css`、`js/store.js`、`js/auth.js`、`js/home.js`、`js/my-reservations.js`、`js/admin-*.js`、`js/404.js`、其余 HTML、`scripts/verify.mjs`；未改后端/sql/scripts/README/specs；未新增 `room_type`；未 git commit。

---

## 3. 任务要求逐项验收

| 要求 | 实现/结果 | 证据 |
| --- | --- | --- |
| 4 区块：自然语言预约/智能推荐/规则问答/高峰提醒 | `ai-assistant.html` ①~④ 全部实现 | §4 |
| 解析结果必须二次确认才提交，绝不自动提交 | 解析只渲染候选；**必须**点 `#btn-confirm-parse` → `UI.openModal` 摘要（场地/日期/时段/人数）→ 点「确认预约」才 `POST /api/reservations` | 真实联调：确认前 `POST /api/reservations`=0；确认后=1；见 §4.2 |
| 解析失败追问与候选（options） | 羽毛球 → `未识别（关键词「羽毛球」）`+「还缺少：场地类型」+ follow_up + options（场地类型/日期/时段 chips）；研讨室无开放场地、200 人超容量、晚上无时段均给出提示/追问 | §4.3 第 4/6/8/10 句 |
| 1004 冲突 → alternatives → 可直接确认改约 | 智能助手页内联展示替代（同场地相邻/其他场地同时段/其他场地相邻），点「改约这个」再弹确认框→提交；详情页弹窗展示替代并支持改约/带参跳转 | §4.2、§4.6 |
| 未登录：可看页面/问答/高峰；解析/推荐/预约引导登录 | 页面/问答/高峰匿名可用；点解析/推荐/预约弹「请先登录」→「去登录」跳 `login.html?redirect=ai-assistant.html`；未登录时 0 次解析/预约请求 | §4.1 |
| 智能模式徽标 + 人工确认/降级说明 | `GET /api/ai/status` → 「本地智能（规则）」（或「大模型增强」）；页面明示「AI 解析结果需人工确认后才提交」「无 API Key 时自动降级本地规则」 | §4.1 |
| 导航「智能助手」+ 首页 hero 入口 | `ui.js` 导航所有角色可见；`index.html` hero「✦ 试试智能助手」→ `ai-assistant.html` | §4.1、§5 |
| 详情页高峰徽标 + 冲突替代弹窗 | `#peak-banner` + 格子 `data-peak`/`.slot-peak-tag`；1004 且「已被预约」→ 替代弹窗（同场地/其他场地）+「改约这个」+ 带参跳转自动确认 | §4.6 |
| 所有 AI 文本 `UI.escapeHtml`；无未转义 innerHTML | 后端返回的文本（理解结果、候选理由、推荐理由、回答、matched 问题/出处、建议、高峰 tips/disclaimer/标签、冲突说明、替代理由、房间名/位置等）全部转义后拼 HTML；`<b>` 问题与 mock 注入的 `<img>/<script>` 均按文本展示 | §4.1 转义项；mock 测试 XSS 项 |
| 页面无控制台报错 | 所有真实联调页面（匿名/登录/详情/跳转/匿名详情）`window.onerror`+`unhandledrejection`+`console.error` 均为 0 | §4 各「无 JS 异常」项 |
| 旧页面/旧测试不回归 | 旧 98 项 98/98 通过；旧页面渲染与交互未破坏 | §5 |
| 单 jar 同源部署兼容 | `api.js` 同源自动取 `location.origin`；AI 页与入口全部走 `Api`/相对路径，无 `http://localhost:8080` 硬编码 | §2.2、§6（mock 8091 同源验证） |

---

## 4. 真实后端联调结果（`verify-ai.mjs`：73/73 PASS）

汇总：`total=73 passed=73 failed=0`，`mode=full`（真实 8080 最终构建 + 8081 分离前端，18:34）；同一脚本在 8092 单 jar 同源（demo/H2）同样 **73/73 PASS**（18:35，见 §4.7）。原始逐条输出见 `docs/ai-ui-verify.log` / `docs/ai-ui-verify-result.json`。

| 区块 | 通过/总数 | 覆盖要点 |
| --- | --- | --- |
| 匿名·入口/状态 | 2/2 + 3/3 | 顶栏激活、页脚、状态徽标与后端一致、人工确认/降级文案、未登录提示+登录入口 |
| 匿名·高峰 | 4/4 | 8 时段自动加载、label/占用数/占用率与 `/api/ai/peak` 一致、disclaimer+样本数+tips、切换日期重载一致 |
| 匿名·问答 | 3/3 | 推荐问题 chip 命中（答案/出处/来源徽标/suggestions）、未匹配给建议、`<b>` 转义 |
| 匿名·登录引导 | 3/3 | 解析弹「请先登录」、未登录 0 次解析/预约请求、「去登录」触发跳转 |
| 匿名·页面 | 1/1 | 无 JS 异常 |
| 学生·解析 | 14/14 | 12 句自然语言（见 §4.3）+ 汇总 + 「未确认前不自动提交」 |
| 学生·确认 | 6/6 | 默认选中、确认框摘要、确认前 POST=0、确认后 POST=1 + toast、落库 PENDING、成功后自动刷新候选 |
| 学生·冲突 | 8/8 | student02 抢先占用 → 1004 → alternatives → 内联替代区 → 「改约这个」→ 确认框 → 提交成功 → 替代区收起/候选刷新 |
| 学生·推荐 | 6/6 | 卡片（场地/日期/时段/评分/理由/高峰标签）、摘要/来源、不自动提交、「预约这个」确认框、提交成功、刷新后已占用项消失、无推荐空态+warnings |
| 学生·问答/高峰/页面 | 1/1 + 1/1 + 2/2 | 登录态问答命中、高峰与接口一致、无 JS 异常 |
| 详情页 | 16/16 | 矩阵 8 格/状态枚举（不回归）、高峰 banner + 格子标签与 `/api/ai/peak` 逐格一致、冲突替代弹窗、改约确认→提交→矩阵刷新、带参跳转自动确认、无异常/无意外跳转 |
| 详情页·匿名 | 3/3 | 匿名可看高峰且不跳登录、点空闲格提示登录、无 JS 异常 |

### 4.1 匿名访问与登录引导（关键证据）

- 模式徽标：`本地智能（规则）`；说明：`当前使用本地规则智能（local-rules）；无 API Key 时自动降级本地规则，全部功能可用。`
- 高峰（今天 2026-12-15）：8 行，`labels=1:空闲…8:空闲`（种子为历史数据，当日占用为 0）；含 `样本 8 条`、`样本说明：统计基于库内现有 8 条预约记录（演示数据），样本较少，仅供参考…`、`错峰建议`、`周一 08:00-09:00 历史占用率最高`；切到明天后与 `/api/ai/peak?date=2026-12-16` 逐行一致。
- 问答：chip「预约可以提前多久？」→ 答案含 `24 小时`、`matched=1`、`出处：SRS …`、`suggestions=3`；「火星上有没有自习室？」→ `matched=0` + `未找到` 文案 + 3 个建议问题；问题含 `<b>测试</b>` 时页面 `b` 元素数 = 0、原文按文本展示。
- 未登录点解析：弹「请先登录」；`parse=0`、`reservations=0`；点「去登录」触发 navigation（目标是 `login.html?redirect=ai-assistant.html`，见页面链接）。

### 4.2 解析 → 二次确认 → 提交 → 冲突 → 改约（关键证据）

1. 第 12 句解析出 8 条候选，默认选中第一条：`图书馆自习室A 自习室 2026-12-16（明天） 13:00 - 14:00`。
2. 点「确认预约」→ 弹确认框：`场地 图书馆自习室A / 位置 图书馆三层东侧 / 日期 2026-12-16（明天） / 时段 13:00 - 14:00 / 人数 2 人 / 容量 60 人 / 预约人 张三（20260001）`；此时 `POST /api/reservations` 仍为 0。
3. 确认 → `POST /api/reservations`=1，toast「预约已提交，等待管理员审批」，后端落库 `id=73 图书馆自习室A 2026-12-16 slot=5 PENDING`；随后自动重新调用 `parse-reservation` 刷新候选（`parse POST=13`）。
4. 冲突：刷新后的第一条 (`图书馆自习室B 2026-12-16 13:00-14:00`) 被 student02 抢先占用 → 点确认提交 → 后端 1004「该时段已被预约，请换一个时段」→ 页面调用 `/api/ai/alternatives`（1 次）并内联展示「冲突替代方案：同场地相邻空档（3 个）/其他场地同时段/其他场地相邻时段」；冲突提交未新增预约。
5. 点首条「改约这个」（`图书馆自习室B 2026-12-16 10:00 - 11:00`）→ 再弹确认框（含替代场地/时段/2 人）→ 确认 → 提交成功（新增第 2 条新预约 `id=75`）→ 替代区收起、候选刷新。

### 4.3 12 句自然语言解析（真实后端）

| # | 输入 | 实际结果（UI） | 结论 |
| --- | --- | --- | --- |
| 1 | 明天上午图书馆自习室A 1个人 | 4 条候选，均 `图书馆自习室A`，08:00–12:00；理解 `1 人/上午/明天` | PASS |
| 2 | 明天下午的教室 3个人 | 8 条候选（`弘毅教学楼E--301`、`教学楼202`），均 13:00–17:00；理解 `教室/3 人` | PASS |
| 3 | 明天下午2点到4点 教学楼202 1个人 | 时段 `下午 · 14:00 - 15:00、15:00 - 16:00`、`时长 2 小时`；2 条候选均为 `教学楼202` | PASS |
| 4 | 周三下午的羽毛球场地 2个人 | `未识别（关键词「羽毛球」）`、`还缺少：场地类型`、`AI 追问：未找到「羽毛球」类型的场地…`、options（自习室/教室/会议室 + 日期 + 时段）；无候选、无确认按钮 | PASS |
| 5 | 后天下午的自习室 1个人 | `还缺少：日期` + 24 小时窗口 warning；候选全部为窗口内 `2026-12-16（明天）` | PASS |
| 6 | 明天晚上 自习室 1个人 | `时段 晚上` + `提醒：系统仅开放 08:00–12:00 与 13:00–17:00，暂无晚上时段` + options；无候选 | PASS |
| 7 | 帮我约自习室 | `日期 未指定` + `还缺少：日期` + `AI 追问：未识别到日期，已按当前可预约窗口（今天/明天）给出候选…` + options/候选 | PASS |
| 8 | 明天下午的自习室 200个人 | 无候选、无确认按钮；options + `人数 200 超过所有可用场地容量（最大 60）` 追问 | PASS |
| 9 | 明天下午的会议室 2个人 | 4 条候选均为 `学生活动中心会议室`，13:00–17:00；理解 `会议室/2 人` | PASS |
| 10 | 明天上午的研讨室 2个人 | 理解 `研讨室/2 人/上午`；无开放研讨室 → 无候选、无确认按钮；`当前没有开放中的「研讨室」场地…` + options | PASS |
| 11 | 明天上午 教学楼202 2个人 | 4 条候选均为 `教学楼202`，08:00–12:00 | PASS |
| 12 | 帮我约明天下午的自习室，2个人 | 8 条候选（`图书馆自习室A/B`，13:00–17:00 起）；理解 `自习室/2 人/明天/下午`（用于后续确认提交） | PASS |

> 说明：真实库内 2 个教室场地名为 `弘毅教学楼E--301`、`教学楼202`（与任务书示例中的「教学楼101」不同，以库内真实数据为准）；脚本断言按真实房名修正（`/教学楼/`），未弱化功能断言。

### 4.4 智能推荐（关键证据）

- 条件：日期 `2026-12-16`、类型 `教室`、人数 `2`、时段 `下午`；返回 8 条：`#1 弘毅教学楼E--301 教室 空闲 评分 75 … 14:00 - 15:00`，理由逐条来自命中条件（`类型匹配：教室`、`容量 60 满足 2 人`、`下午时段空闲`、`该时段当前占用率低`）；`summary=为你推荐 8 个符合条件的时段`；来源徽标 `本地规则`。
- 点「预约这个」→ 确认框（场地/日期/时段/2 人/容量/预约人）→ 确认 → 提交成功（`id=76 弘毅教学楼E--301 2026-12-16 slot=6 PENDING`）；自动刷新推荐后已占用的该时段从列表消失（后端在满 8 条上限时补充低分兜底项，故刷新后仍为 8 条——这是 `recommend` 的「软偏好 + 兜底」设计，非缺陷；脚本按「已占用项必须消失」断言）。
- 人数 999 → 空态「当前条件下没有可推荐的时段」+ `提醒：人数 999 超过最大容量 60`；不自动提交。

### 4.5 规则问答与高峰提醒（登录态）

- 问答「取消预约后，时段会释放吗？」→ 答案含 `释放/重新预约`、`matched=2`、`出处：SRS 2.3.7 / 2.3.9；契约 API-15/API-17`、3 个建议问题。
- 高峰登录态切到 `2026-12-16`：8 行 label 与 `/api/ai/peak?date=2026-12-16` 逐行一致（当时 `5:较忙`，其余空闲；由真实预约产生）；含占用数/占用率/错峰建议/样本说明。

### 4.6 场地详情页（关键证据）

- 矩阵 8 格正常；状态仍为 `free/taken/mine/expired/unavailable` 契约枚举（`free,mine`）；无回归。
- 高峰：`#peak-banner` 显示 `高峰提醒 2026-12-16 · 样本 12 条 13:00 - 14:00 较忙 …`；8 个格子 `data-peak` 与 `/api/ai/peak` 逐格一致（`1:空闲…5:较忙…`）；非空闲格渲染 `.slot-peak-tag`=`较忙`。种子历史数据下若全部空闲，banner 显示「当前时段整体空闲，可放心预约。」（mock 测试已覆盖该分支）。
- 冲突：选 `slot1` 空闲格 → 确认框 → student02 抢先占用 → 点确认 → 1004 → `POST /api/ai/alternatives` → 弹窗「该时段已被预约 · 可替代方案」（`同场地相邻空档（2 个）/其他场地同时段/其他场地相邻时段`；`同场地相邻空档` 含当前场地标记与「改约这个」）。点同场地替代 `slot2` → 弹确认框（`图书馆自习室A 2026-12-16 09:00 - 10:00`）→ 确认 → 提交成功（`altSlot=2` 矩阵刷新为 `mine`）。
- 带参跳转：`detail.html?id=2&date=2026-12-16&slot=1` → 自动定位并弹确认框（`图书馆自习室B 08:00 - 09:00`）；取消后无残留弹窗。
- 匿名详情：8 格占位、高峰 banner 可见（`样本 14 条 … 13:00 - 14:00 较忙`）、无跳转；点空闲格弹「请先登录」。

### 4.7 单 jar 同源 + H2 demo 验证（8092，73/73 PASS）

- 目的：验证「单 jar 同源部署」下前端与 AI 功能可用（页面由 Spring Boot 静态资源提供，`api.js` 应自动用 `location.origin` 而不是 `localhost:8080`），并覆盖「有当日/次日真实占用」的 H2 演示数据。
- 方式：使用 `booking-backend/target/booking-backend-1.0.0.jar`（18:29 构建，已含 `static/ai-assistant.html`、`static/js/ai.js`、`static/css/ai.css`、`static/js/detail.js`、`static/js/api.js`），`--spring.profiles.active=demo --server.port=8092`，临时 H2 路径 `.tmp/frontend-ai/demo-db`（每次启动重置种子；不占 8090、不动 MySQL）；执行  
  `AI_WEB=http://127.0.0.1:8092 AI_API=http://127.0.0.1:8092 AI_OUT=ai-ui-verify-8092 node booking-frontend/scripts/verify-ai.mjs`。
- 结果：**total=73 passed=73 failed=0**（`docs/ai-ui-verify-8092.log` / `-result.json`）。
- 关键证据：H2 新种子（`教学楼101`/`教学楼202`、`学生活动中心会议室` 等，与 MySQL 库的 `弘毅教学楼E--301` 不同，证明前端/测试均数据驱动、未硬编码房名）；真实预约后出现 `13:00 - 14:00 紧张`（占用 3/5）、`10:00 - 11:00 / 11:00 - 12:00 较忙`（2/5）；详情页 banner/格子 `data-peak` 与 `/api/ai/peak` 逐格一致、`.slot-peak-tag`=`紧张`；`api.js` 同源 `location.origin` 生效（无任何请求发往 8080）；解析/确认/冲突替代/推荐/问答/高峰全部通过；结束自动取消新建预约（`id 100~105`）。
- 说明：本次验证时 8090 未被占用（demo-deploy 的演示端口未启动），故用同一 jar + demo profile 在 8092 验证；两者代码/配置等价。演示前若从 8090 启动，建议用同一脚本 `AI_WEB=http://127.0.0.1:8090 AI_API=http://127.0.0.1:8090 AI_OUT=ai-ui-verify-8090` 再过一遍（约 90 秒；结束时脚本会自动取消新建预约，H2 可重启重置）。

---

## 5. 旧功能回归（`verify.mjs`：98/98 PASS）

- 命令：`node .tmp\jsdom-env\verify.mjs`（`.tmp\jsdom-env\verify.mjs` 为当前 `booking-frontend/scripts/verify.mjs` 的拷贝，**脚本未改动**）。
- 结果：`total=98 passed=98 failed=0`（`docs/legacy-verify.log`、`docs/legacy-verify-result.json`）。
- 覆盖：8 页静态加载/顶栏/页脚/受限页跳登录（32 项）、CORS 与契约基础、登录页 UI 登录、首页卡片/统计/筛选、详情页矩阵/提交/冲突 1004/非法 id、我的预约/取消、顶栏退出、管理员审批（通过/强制取消/拒绝）、场地管理（新增/编辑/下线）、注册、令牌失效 1002 跳登录。
- 说明：本次新增导航项、首页 hero 按钮、详情页高峰 banner/格子标签、`api.js` 同源 base **未导致任何旧断言变化**，无需调整/弱化 `verify.mjs` 任何断言；`verify.mjs` 保持原样（`git diff -- booking-frontend/scripts/verify.mjs` 为空）。
- 时序：旧 98 项于 18:26 在 18:23 构建 + 8081 分离前端 + MySQL 上运行通过；其后 backend-ai 将 8080 切到最终构建（仅 FAQ 一条文案 + 无用 import 微调，接口/字段/行为不变），未再重跑旧 98 项（避免再次写入临时用户/已下线场地）；AI UI 联调已在最终构建（18:34，73/73）与同源单 jar（8092，18:35，73/73）重跑。若交付前需在最终构建复跑旧 98 项，命令见 §10（会新增 1 个临时用户、1 个已下线场地与 `id>9` 行，跑完按 §7 清理）。

---

## 6. 预联调 mock 自测（74/74 PASS）

后端 AI 接口就绪前，用进程内 mock 服务（同源 `http://127.0.0.1:8091`，静态 + `/api/*`）跑 jsdom 自测（脚本 `.tmp/jsdom-env/ai-ui-test.mjs`，日志 `docs/ai-mock-test.log`），覆盖真实库不易构造的分支：

- 同源 `location.origin` 生效（8091 页面直接打 8091 的 `/api`，验证 `api.js` 同源改造）。
- **转义安全**：mock 返回 `<img onerror=…>` / `<script>` / `<b>`，断言 `#qa-result` 内 `img/script/b` 数为 0、`window.__xss` 未触发、原文按文本展示。
- **大模型模式**：`mode=llm` → 徽标「大模型增强」+ provider/model 说明；**降级**：`degraded=true, source=local, degraded_reason=no_api_key` → 结果区出现「本地规则 + 已降级：未配置 API Key」且候选仍可用。
- 冲突替代重入：改约后再次冲突 → 再次 alternatives → `reason=NONE`「重新预约原时段」分支；推荐卡冲突走同一 alternatives 通道。
- 匿名详情页高峰标签渲染、未登录解析/推荐/预约拦截、`#btn-confirm-parse` 单选联动、推荐空态等。

---

## 7. 数据清理与基线

- `verify-ai.mjs` 在结束（含失败）时按「基线差集」取消本次 student01/02/03 新建的预约；8080 最终轮实际取消 6 条（`id 73/74/75/76/77/78`；首轮 57~62 同样已取消并随清理删除），`id>9` 全部释放；8092 同源轮取消 6 条（`id 100~105`，H2 临时库已关闭）。
- 旧 `verify.mjs` 会产生 1 个临时用户、1 个已下线测试场地与 3 条已取消/拒绝预约（`id 47/48/49`）；本次验证后统一执行：
  `DELETE FROM t_reservation WHERE id > 9; DELETE FROM t_user WHERE id > 7; DELETE FROM t_room WHERE id > 6;`
- 清理后核对：`t_reservation` 9 行（8 条 `deleted=0` + 1 条逻辑删除，`id>9=0`）；`t_user` 7 行（6 有效 + 1 禁用，`id>7=0`）；`t_room` 6 行（5 开放 + 1 下线，`id>6=0`）；`t_slot` 8 行；`/api/ai/peak` `sample_size=8`。
- 种子 `id 1~9` 行未被本前端验证修改/删除。清理后其状态为 `APPROVED×5（1,2,5,6,9）/ CANCELLED×2（4,7）/ REJECTED×1（3，id8 逻辑删除）`，**当前无 PENDING**；本前端验证只删除 `id>9`，18:25 只读观察时 `id1` 已是 APPROVED，属开工基线既有状态，已同步 backend-ai 由其最终核对/重灌。

---

## 8. 测试用选择器与交互约定（供 lead 的 UI 自动化参考）

**智能助手页 `ai-assistant.html`**

| 元素/流程 | 选择器 / 约定 |
| --- | --- |
| 模式徽标/说明 | `#ai-mode-badge`（文案 `本地智能（规则）` / `大模型增强`）、`#ai-mode-note` |
| 未登录提示 | `#ai-login-tip`（未登录时 `hidden=false`，含 `a[href*="login.html?redirect=ai-assistant.html"]`） |
| 解析输入/按钮/示例 | `#ai-text`、`#btn-parse`、`#ai-examples [data-example]`（**点击示例=填入输入框，不自动解析**；需再点 `#btn-parse`） |
| 解析结果 | `#parse-result`（`.ai-loading` → `.ai-understand` / `.ai-notice` / `#ai-candidates`）；缺项 `还缺少：`；追问 `.ai-notice.is-info`；`options` 容器 `#ai-parse-options`；`#btn-confirm-parse` 仅在有关候选时存在 |
| 候选单选 | `#ai-candidates .ai-cand`（点击 label 即选中）、`input[name="ai-candidate"]`（`value`=候选下标，默认第 0 条 checked） |
| 确认预约 | 点 `#btn-confirm-parse` → `.modal-mask` + `.modal-header` 含 `确认预约` → 点 `.modal-mask [data-act="ok"]` 才发 `POST /api/reservations` |
| 冲突替代（内联） | `#parse-alternatives`（`hidden=false` 时含 `[data-book-room]`）；替代按钮 `data-book-room/date/slot/name/type/location/capacity/start/end/people/host/origin`；点击即弹确认框 |
| 推荐表单/结果 | `#rec-date`（`value=""`=自动 / 今天 / 明天）、`#rec-room-type`、`#rec-people`、`#rec-period`、`#btn-recommend`；`#recommend-result .ai-rec`（`.ai-rec-name/.ai-rec-time/.ai-reasons li`）；卡片按钮 `[data-book-room]`；替代区 `#recommend-alternatives` |
| 问答 | `#qa-form`（submit）、`#qa-question`、`#btn-qa`、`#qa-examples [data-qa-example]`（**点击=填入并直接提问**）、`#qa-result .ai-answer`、`.ai-matched li`、`.ai-suggest .chip`（点击=再提问）、`[data-qa-suggest]` |
| 高峰 | `#peak-date`（change 即重载）、`#btn-peak-refresh`、`#peak-result .ai-peak-row`（排除 `.ai-peak-row-head`）、`[data-peak-slot]`、`[data-peak-label]`、`[data-peak-label="紧张"]` 等 |
| 页面级 | 顶栏 `.nav-link.is-active` 文案 `智能助手`；页脚文案保持旧版 |

**场地详情页 `detail.html`**

| 元素/流程 | 选择器 / 约定 |
| --- | --- |
| 高峰 | `#peak-banner`（`hidden=false` 时有内容）、`#slot-matrix [data-slot="N"][data-peak="空闲/较忙/紧张"]`、`.slot-peak-tag`（仅非空闲格渲染） |
| 冲突替代弹窗 | 1004 且 msg 含「已被预约」后，`.modal-mask` + `.modal-header` 含 `可替代方案`；`[data-alt-pick]`（`data-alt-room/date/slot/name`）；同场地→弹确认框；其他场地→跳 `detail.html?id=&date=&slot=` |
| 带参跳转 | `detail.html?id=2&date=2026-12-16&slot=1` → 矩阵就绪后自动弹确认框（仅 `free` 格） |

**其他**

- 限流：`parse` 按登录 userId、`qa` 按 IP，各 20 次/分钟（不合计）。`verify-ai.mjs` 约 15 次 parse + 4 次 qa；同一分钟反复重跑可能触发 1004「请求过于频繁，请稍后再试」（页面会以 toast/错误提示展示，不崩）。
- 推荐在满足条件的候选 ≥8 时返回 8 条（上限）；预约成功后的刷新可能由低分兜底候选补足条数，属 `recommend` 的软偏好设计，断言应判「已占用项不再出现」而非条数必减。
- 未登录时 `detail.js` 不请求矩阵（沿用旧行为），矩阵用时段字典占位；高峰 `peak` 匿名可请求。

---

## 9. 遗留与注意事项

1. **最终构建对齐**：本记录 8080 数据为 **最终构建**（jar 18:29:19，8080 于 18:30:05 重启）上 18:34 重跑结果（73/73）；同源单 jar 在 8092 亦 73/73（18:35）。旧 98 项回归在 18:23 构建上 18:26 通过（98/98）；最终构建仅 FAQ 一条文案 + 无用 import 微调，未再重跑旧 98 项（避免再次写入临时用户/已下线场地）；如需交付前再确认，按 §10 复跑并清理。
2. **8090 未启动**：本次验证时 8090 未被占用（demo-deploy 演示端口未起），同源单 jar 验证在 **8092** 用同一 jar + `demo` profile 完成（代码/配置等价）；演示前若从 8090 启动，建议用 `AI_WEB=http://127.0.0.1:8090 AI_API=http://127.0.0.1:8090 AI_OUT=ai-ui-verify-8090` 再过一遍（约 90 秒；结束自动取消新建预约，H2 可重启重置）。
3. **LLM 模式**：真实 API Key 未在本次 UI 联调中使用（按无 Key 场景验收，`/api/ai/status`=local）；「大模型增强」徽标与「已降级：未配置 API Key」徽标/降级展示由 mock 覆盖；错误 Key 的真实降级由 backend-ai 在 8091 专项验证。
4. **登录回跳**：jsdom 不支持真实导航，未登录引导仅验证到「弹提示 + 触发跳转 `login.html?redirect=ai-assistant.html`」；回跳本身依赖既有 `auth.js` 对 `redirect` 参数的处理（旧登录流程已验证该机制）。
5. **视觉/响应式**：jsdom 不渲染布局；`ai.css` 的 600px 堆叠与视觉观感建议真实浏览器人工确认（演示前建议过一遍 `ai-assistant.html`、`index.html` hero、`detail.html`）。
6. **高峰标签与数据**：MySQL 种子预约日期为历史（12-13/14），默认 `/api/ai/peak` 今日/明日全部「空闲」，详情页不显示格子高峰标签（banner 提示整体空闲）；本次通过真实预约自然制造了「较忙」（8080：占用 2/5）与「紧张」（8092 H2：占用 3/5）并验证标签/弹窗/接口逐格一致。演示若要展示「紧张」，可提前占 3 格或使用 H2 demo 种子（相对当天日期）。
7. **管理员账号**：可正常使用解析/推荐/问答/高峰；点「确认预约/预约这个/改约这个」时前端 toast「管理员账号不参与预约，请使用学生账号」且不发起预约（与详情页原有行为一致）。
8. **旧页脚文案**：仍是「…已接入 SpringBoot 后端（实验十三） · 前端 8081 / 后端 8080」，本次为保持旧测试断言未改。
9. **`verify-ai.mjs` 产物**：脚本默认写 `docs/ai-ui-verify.log` / `docs/ai-ui-verify-result.json`（覆盖上次）；`AI_OUT` 可指定前缀分开保存（如 `ai-ui-verify-8092`）。运行 8080 模式需 8081 前端与 8080 后端同时就绪；同源模式只读 `AI_WEB`/`AI_API` 指定端口（如 8090/8092）。
10. **`.log` 被 `.gitignore` 忽略**：`*.log` 在比赛版 `.gitignore` 中（与旧 `integration-verify.log` 相同）；`docs/ai-integration-check.md` 与 `*-result.json` 不受影响。若交付物通过 git 打包且需要日志，请 `git add -f booking-frontend/docs/ai-ui-verify*.log`（或依赖本文档 + result JSON）。

---

## 10. 复跑命令

```powershell
# 0) 前置：8080 后端（backend-ai）已启动；8081 前端静态服务
.venvs\ds\Scripts\python.exe -m http.server 8081 --bind 127.0.0.1 --directory "比赛版-AI原生代码创意编程\booking-frontend"

# 1) 旧 98 项回归（原 verify.mjs 未改动；会新增 1 临时用户/1 下线场地/id>9 行，跑完按 3) 清理）
Copy-Item "比赛版-AI原生代码创意编程\booking-frontend\scripts\verify.mjs" ".tmp\jsdom-env\verify.mjs" -Force
node .tmp\jsdom-env\verify.mjs

# 2) AI 智能功能 UI 联调（73 项，8080+8081；结束自动取消新建预约）
node "比赛版-AI原生代码创意编程\booking-frontend\scripts\verify-ai.mjs"

# 2b) 同源单 jar（H2 demo，如 8090；也可用 8092 临时端口 + DEMO_DB_PATH 指向 .tmp；结束自动取消新建预约）
#     $env:AI_WEB="http://127.0.0.1:8090"; $env:AI_API="http://127.0.0.1:8090"; $env:AI_OUT="ai-ui-verify-8090"
#     node "比赛版-AI原生代码创意编程\booking-frontend\scripts\verify-ai.mjs"

# 3) 还原基线（旧 verify 与联调产生的 id>9 行；与 tests/ai_test.py 清理口径一致）
#    mysql -u root -p -D campus_booking -e "DELETE FROM t_reservation WHERE id > 9; DELETE FROM t_user WHERE id > 7; DELETE FROM t_room WHERE id > 6;"
```

---

## 11. 结论

- 智能助手页 4 区块、二次确认、冲突替代、登录引导、高峰提醒、入口与详情页增强全部按 spec 与任务要求落地；真实 8080 最终构建联调 **73/73**、单 jar 同源（8092 demo/H2）**73/73**、旧回归 **98/98**、预联调 mock **74/74** 全部通过，无控制台报错，AI 接口侧零缺陷。
- 旧页面行为、旧 8 页渲染与 19 个旧接口调用路径保持兼容；`verify.mjs` 未改动、无需任何调整。
- 遗留仅为「旧 98 项未在最终构建重跑（仅 FAQ 文案/import 微调，已说明）」「8090 未启动、同源在 8092 验证」「视觉/响应式建议真实浏览器确认」「LLM 真实 Key 场景由后端专项覆盖」等非阻塞项，详见 §9。
