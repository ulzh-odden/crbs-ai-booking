# 实验十三 · 前端联调验证记录（booking-frontend）

> 项目：校园自习室/场地分时段预约系统（CRBS）
> 依据：`docs/01_接口契约表.md`（终版 V1.0）
> 验证日期：2026-12-09 ｜ 验证人：前端开发（frontend-dev）
> 结论：**8 个页面全部通过，学生 / 管理员两条主流程全部通过，自动化检查 98/98 通过，未遗留功能性问题；未发现后端契约缺陷。**

---

## 1. 验证环境与方法

| 项 | 说明 |
| --- | --- |
| 后端 | Spring Boot 2.7.18，`http://localhost:8080`（由 Lead 后台作业托管，运行 `booking-backend-1.0.0.jar`） |
| 前端 | 静态服务器 `python -m http.server 8081 --directory booking-frontend`，`http://localhost:8081`（验证脚本用 `http://127.0.0.1:8081`） |
| 数据库 | MySQL `campus_booking`，基线由 `sql/02_seed.sql` 还原：6 用户 / 6 场地（1 个逻辑删除）/ 8 时段 / 9 条预约（2 PENDING、3 APPROVED、1 REJECTED、2 CANCELLED、1 逻辑删除） |
| 契约 | 19 个接口、统一响应 `{code,msg,data}`、错误码 0/1001/1002/1003/1004/5000、JSON 字段 snake_case |
| 验证脚本 | `.tmp/jsdom-env/verify.mjs`（Node 20.18.1 + jsdom 22.1.0） |
| 结果文件 | `booking-frontend/docs/integration-verify.log`（逐条输出）、`booking-frontend/docs/integration-verify-result.json`（结构化结果） |

### 1.1 为什么用 jsdom 而不是 headless 浏览器

本机 headless Edge 在当前 DSH 会话沙箱内**无法启动**：`msedge --headless=new --dump-dom` 报
`FATAL:mojo\public\cpp\platform\platform_channel.cc Check failed: 拒绝访问 (0x5)`——沙箱禁止创建 mojo 命名管道。因此退化为：

- **Node 20 + jsdom 22.1.0 在进程内执行真实页面脚本**（`<script src>` 真实加载 8081 上的 js，`DOMContentLoaded` 真实触发），页面里的 `fetch` 注入 Node 原生 fetch，**请求真实打到 8080 后端**；
- 交互（填表、提交、点击时段/按钮、弹窗输入原因）用真实 DOM 事件驱动，与人工操作路径一致；
- jsdom 不做 CORS 校验，故脚本**额外显式**发送 `OPTIONS` 预检与带 `Origin` 的实际请求校验 CORS 响应头；
- 局限：jsdom 不执行布局/绘制，CSS 视觉效果未自动验证（功能与数据流已覆盖），建议有条件时再用真实浏览器人工过一遍界面观感。

### 1.2 复跑命令

```powershell
# 前置：8080 后端已启动、8081 前端静态服务已启动
cd <workspace>
node .tmp\jsdom-env\verify.mjs            # 完整联调（98 项）
node .tmp\jsdom-env\verify.mjs --static   # 仅 8 页静态加载检查（32 项）
```

---

## 2. 前端改造清单（本次交付）

| 文件 | 改动 |
| --- | --- |
| `js/api.js` | **新增**。唯一请求出口 `Api.request/get/post/put/del` → `Promise<data>`；自动带 `Authorization: Bearer <token>`（localStorage `crbs_token_v1`）；统一解析 `{code,msg,data}`，`code!==0` 抛 `ApiError{code,msg,httpStatus}`；`1002`/HTTP 401 清空登录态并跳 `login.html?redirect=...`（登录页本身不跳，避免循环）；网络错误/超时给中文提示 |
| `js/store.js` | **重写**为 Promise 数据层，对外 API 名保持不变：`Store.rooms.* / slots.* / reservations.* / users.* / stats / session.* / dates.*`；`Store.session.get()`、`Store.dates.*` 保持同步（本地快照）；新增 `Store.init()` 预取 `GET /api/slots` + 用 `GET /api/auth/me` 校验 token 快照；新增 `getCached()/cached()` 同步缓存读取供渲染辅助函数使用；清理实验四遗留 localStorage 键（`crbs_db_v1` 等） |
| `js/ui.js` | 页脚文案改为「已接入 SpringBoot 后端（实验十三）」；`openModal` 的 `onConfirm` 支持返回 Promise（接口往返期间禁用按钮，返回 `false` 保持弹窗）；`openReasonModal` 透传 Promise；退出登录改为前端清 token + `POST /api/auth/logout` 异步占位 |
| `js/auth.js` | 登录 `POST /api/auth/login`、注册 `POST /api/auth/register` 改 async/await；演示账号仍填口令 `123456`；注册失败按后端 `msg` 映射到字段行内提示 |
| `js/home.js` | `GET /api/rooms`、`GET /api/stats` 异步装载；筛选/排序/分页仍在浏览器完成（契约 §0） |
| `js/detail.js` | 时段矩阵改用 `GET /api/rooms/{roomId}/matrix?date=`（free/taken/mine/expired 由后端算）；未登录时不请求该登录接口，用时段字典占位并引导登录；非法 id 渲染「场地不存在或已下线」；预约 `POST /api/reservations` |
| `js/my-reservations.js` | `GET /api/reservations/mine` 异步装载；取消走 `POST /api/reservations/{id}/cancel`，成功后重新拉取 |
| `js/admin-approvals.js` | `GET /api/reservations` + `GET /api/users` 异步装载；通过/拒绝/强制取消分别走 `/approve`、`/reject`、`/cancel`，成功后重拉列表 |
| `js/admin-rooms.js` | `GET /api/rooms?include_deleted=true`；新增/编辑/下线走 `POST /api/rooms`、`PUT /api/rooms/{id}`、`DELETE /api/rooms/{id}`（逻辑删除） |
| `js/404.js` | 先 `await Store.init()` 再渲染公共头尾 |
| 8 个 `*.html` | `mock-data.js` 引用全部替换为 `api.js`（加载顺序 api → store → ui → 页面脚本）；`register.html` 提交按钮补 `id="register-submit"` 以支持「注册中…」状态 |
| `js/mock-data.js` | **已删除**（数据全部来自后端） |
| `docs/integration-check.md` | 本文档 |

> 渲染函数（`renderXxx` / 卡片模板 / 表格行模板 / 状态徽章等）保持实验四原样——字段名与 mock 完全一致，这也是"渲染代码不改"能成立的前提。

---

## 3. 8 个页面逐页检查结果

每页检查项：① 无 JS 异常（`window.onerror`/`unhandledrejection`/`console.error` 全量捕获）；② 公共顶栏渲染；③ 页脚文案为「已接入 SpringBoot 后端（实验十三）」；④ 登录态行为（公开页匿名可访问 / 受限页未登录跳 `login.html?redirect=`）。
数据来源均为真实 8080 接口。

| # | 页面 | URL | 核心验证内容（实际结果） | 结果 |
| --- | --- | --- | --- | --- |
| 1 | 场地列表首页 | `index.html` | 5 张场地卡片（GET /api/rooms）；统计横幅「开放场地 5 个 / 时段 8 格 / 两日内预约 8 条 / 待审批 2 条」（GET /api/stats）；输入「图书馆」筛选后卡片 2 张；1/2/3 分页与重置正常 | ✅ PASS |
| 2 | 登录页 | `login.html` | 演示账号按钮填入 `student01/123456`；提交后 toast「欢迎回来，张三」，`crbs_token_v1` 与 `crbs_user_v1` 写入，随后跳转 index | ✅ PASS |
| 3 | 注册页 | `register.html` | 前端字段校验（账号/姓名/学号/密码/确认密码）正常；提交 `POST /api/auth/register` 成功，toast「注册成功，请使用新账号登录」，新账号可登录（role=STUDENT） | ✅ PASS |
| 4 | 场地详情页 | `detail.html?id=1` | 场地信息来自 GET /api/rooms/1；矩阵 8 格来自 GET /api/rooms/1/matrix，学生视角状态为 `mine / taken / free`（后端口径）；点击空闲格弹出确认框并可提交预约；非法 id（999999）显示「场地不存在或已下线」 | ✅ PASS |
| 5 | 我的预约页 | `my-reservations.html` | 未登录跳登录页；学生登录后 4 行记录（GET /api/reservations/mine），状态筛选 chips 计数正确；新预约可取消，取消后行状态变「已取消」并显示原因 | ✅ PASS |
| 6 | 审批列表页 | `admin-approvals.html` | 未登录跳登录页；管理员登录后待审批 4 行（2 条种子 + 2 条联调新建），申请人列显示「姓名（账号）」；通过/拒绝/强制取消按钮可用 | ✅ PASS |
| 7 | 场地管理页 | `admin-rooms.html` | 未登录跳登录页；`include_deleted=true` 下在用 5 个 + 已下线 1 个（chips 计数正确）；新增/编辑/下线流程可用，下线后学生端不可见、管理端「已下线」可见 | ✅ PASS |
| 8 | 404 页 | `404.html` | 顶栏 + 页脚正常渲染，无接口异常（不发起业务请求） | ✅ PASS |

> 页面级自动化检查合计 **32 项全部 PASS**。

---

## 4. 主流程实测步骤与结果

### 4.1 流程 A：学生「登录 → 列表 → 详情 → 预约 → 我的预约 → 取消 → 退出」

| 步骤 | 操作 | 预期 | 实际结果 |
| --- | --- | --- | --- |
| A1 | 登录页点演示账号 `student01` → 提交 | 登录成功、toast 欢迎语、写 token/用户快照、跳首页 | ✅ toast「欢迎回来，张三」，`crbs_token_v1`/`crbs_user_v1` 已写入，捕获到跳转 index.html |
| A2 | 首页查看场地列表与统计横幅 | 5 张卡片、统计非「—」 | ✅ 5 张卡片；5 个 / 8 格 / 8 条 / 2 条 |
| A3 | 关键词筛选「图书馆」 | 前端即时过滤 | ✅ 卡片 2 张 |
| A4 | 进入 `detail.html?id=1` | 场地详情 + 8 格矩阵，状态来自后端 | ✅ 8 格，状态 `mine,taken,free`（与种子数据一致：张三待审批、李四已通过占位） |
| A5 | 切到「明天」页签，点空闲时段 10:00-11:00 | 弹确认框 | ✅ 弹出「确认预约」 |
| A6 | 点「确认预约」 | POST /api/reservations 成功，toast，矩阵该格变 mine | ✅ 落库 `id=10 status=PENDING`，该格变「我的预约」；重复提交同时段返回 `1004 该时段已被预约，请换一个时段` |
| A7 | 打开「我的预约」 | 新预约出现在列表（待审批） | ✅ 共 4 行，含新预约与「待审批」徽章 |
| A8 | 对新预约点「取消预约」→ 填写原因 → 确认 | POST /cancel 成功，状态变已取消、时段释放 | ✅ toast「已取消预约，该时段已释放」；后端 `status=CANCELLED, occupancy_marker=null, cancel_reason=联调验证：学生取消自己的预约` |
| A9 | 顶栏点「退出」 | 清 token、跳首页 | ✅ toast「已退出登录」，`crbs_token_v1` 已清除 |
| A10 | 注册页注册新账号并用新账号登录 | 注册成功、可登录 | ✅ 注册 `stu8696134` 成功，登录成功 role=STUDENT |

> 学生流程自动化检查合计 **33 项全部 PASS**。

### 4.2 流程 B：管理员「登录 → 审批 → 场地管理」

| 步骤 | 操作 | 预期 | 实际结果 |
| --- | --- | --- | --- |
| B0 | 以 `student02` 通过接口新建 2 条 PENDING 预约（id=11/12，避免改动种子数据） | 2 条待审批 | ✅ A=11、B=12 |
| B1 | 以 `admin` 登录，进入「审批列表」 | 待审批 4 行（2 种子 + 2 新建），申请人显示姓名 | ✅ 4 行，显示「姓名（账号）」 |
| B2 | 对 id=11 点「通过」 | POST /approve 成功，状态 APPROVED，`reviewer_id/review_time` 落库 | ✅ toast「已通过，该时段保持占用」；后端 `reviewer_id=1` |
| B3 | 切到「已通过」分类，对 id=11 点「强制取消」→ 填原因 → 确认 | POST /cancel（管理员）成功，状态 CANCELLED、时段释放 | ✅ toast「已取消预约，该时段已释放」；后端 `cancelled_by=1`，原因落库 |
| B4 | 回到「待审批」，对 id=12 点「拒绝」→ 填原因 → 确认 | POST /reject 成功，状态 REJECTED、`occupancy_marker=null` | ✅ toast「已拒绝，该时段已释放」；后端 `reason=联调验证：场地临时维护, occupancy=null` |
| B5 | 进入「场地管理」 | 在用 5 个、已下线 1 个 | ✅ 在用 5 行；「已下线」筛选 1 行（种子中的实验楼研讨室） |
| B6 | 点「新增场地」→ 填写名称/位置/容量 → 确认 | POST /api/rooms 成功，列表出现新场地 | ✅ toast「场地已新增，学生端立即可见」，生成 `id=7, capacity=30` |
| B7 | 对新场地点「编辑」→ 容量改 45 → 保存 | PUT /api/rooms/7 成功，后端容量 45 | ✅ toast「场地信息已更新」；GET /api/rooms/7 返回 `capacity=45` |
| B8 | 对新场地点「下线」→ 确认 | DELETE /api/rooms/7（逻辑删除），学生端不可见、管理端可追溯 | ✅ toast「场地已下线」；匿名 GET /api/rooms 不再返回；`include_deleted=true` 返回 `deleted=1` |

> 管理员流程自动化检查合计 **24 项全部 PASS**。

---

## 5. 横切检查（CORS / 错误码 / 登录态）

| 检查 | 预期 | 实际结果 | 结果 |
| --- | --- | --- | --- |
| CORS 预检 | 放行 `http://127.0.0.1:8081`，允许 `authorization, content-type` 头 | `OPTIONS /api/slots` → 200，`Access-Control-Allow-Origin: http://127.0.0.1:8081`，`Access-Control-Allow-Headers: authorization, content-type` | ✅ PASS |
| CORS 实际响应 | 带 ACAO | `GET /api/slots` 响应带 ACAO | ✅ PASS |
| 1002 未登录 | `GET /api/auth/me` → `{code:1002}`，HTTP 401 | code=1002，msg「未登录或登录已失效，请重新登录」 | ✅ PASS |
| 1002 无效 token | code=1002 | ✅ PASS |
| 1003 越权 | 学生 `GET /api/users` → code=1003 | msg「无权限：仅管理员可查看用户列表」 | ✅ PASS |
| 1004 业务失败 | 重复预约同一时段 → code=1004 | msg「该时段已被预约，请换一个时段」（唯一索引兜底） | ✅ PASS |
| 1002 前端行为 | 令牌失效访问受限页 → 清登录态 + 跳 `login.html?redirect=` | token 已清除，捕获到跳转 login.html | ✅ PASS |
| 字段命名 | snake_case 直出，渲染代码不用改 | 场地/时段/预约/用户列表渲染全部正常，未出现字段缺失 | ✅ PASS |

> 横切检查合计 **8 项全部 PASS**。

### 5.1 一次"疑似后端缺陷"的排查记录（结论：不是缺陷）

- **现象**：匿名请求 `GET /api/rooms?include_deleted=true` 只返回 5 个未删除场地，看不到已下线的 6 号场地，一度怀疑 `include_deleted` 参数失效。
- **排查**：带 ADMIN token 请求同一 URL 返回 6 条（含 `deleted=1`）。对照契约 API-05「ADMIN 场地管理页传 true 看历史下线场地，**非管理员传 true 只返回未删除**」——匿名只返回未删除是**契约要求的安全行为**。
- **结论**：后端行为正确，前端场地管理页始终带 ADMIN token 调 `include_deleted=true`，页面「已下线」筛选正常。无需修改。

---

## 5.2 矩阵状态与 24 小时窗口（P0-2 回归新增）

- 详情页矩阵新增 `unavailable` 状态：超过当前起 24 小时的时段显示「超 24 小时」且不可点击，图例同步新增；
- 新增断言：taken 格 `reservation` 必须为 null（SRS 表 12 隐私要求，taken 格不再返回他人姓名/学号）；
- 预约主流程改为在 今天/明天 中动态寻找 24 小时窗口内的 free 格，避免依赖固定时段。

## 6. 缺陷记录（现象 / 定位层 / 根因 / 修法 / 回归结果）

> 以下均为联调过程中真实发生并已修复的问题；`实验报告` 的缺陷记录表可直接引用本表。
> 说明：D1–D5 为**前端**缺陷（本次改造引入/暴露并修复），D6 为**验证环境**问题（非产品缺陷，记录备查）。
> 回归均以最终一轮自动化验证为准：**98/98 PASS**。

### D1 数据层改 Promise 后页面仍按同步取值，列表/矩阵空白

| 要素 | 内容 |
| --- | --- |
| 现象 | `store.js` 改为返回 Promise 后，首页卡片数 0、详情页矩阵空白、我的预约无行；控制台出现 `list.filter is not a function` / `undefined.length` 一类异常。 |
| 定位层 | 前端 · 页面脚本 / 数据访问层（`home.js`、`detail.js`、`my-reservations.js`、`admin-*.js`） |
| 根因 | 实验四数据层是 localStorage 同步 API，页面所有 `Store.xxx()` 都是同步取值；切到 fetch 后同一调用返回 Promise，页面未 await 就直接当数组/对象使用。 |
| 修法 | 所有页面 `DOMContentLoaded` 回调改 `async`；列表接口先 `await` 装入模块级变量（如 `allRooms`、`mine`、`allReservations`），筛选/分页/渲染仍同步执行；单条详情 `await Store.rooms.get(id)`；渲染辅助函数改用 `getCached()` 读已预热的内存缓存（roomName/slotText/userName）。 |
| 回归结果 | 首页 5 张卡片、统计 4 项、详情矩阵 8 格、我的预约 4 行、审批列表 4 行、场地管理 5+1 行全部正常，相关检查项 32 项页面检查 + 各流程渲染检查全 PASS。 |

### D2 弹窗确认按钮在接口返回前就关闭，失败时用户看不到处理过程/无法修正

| 要素 | 内容 |
| --- | --- |
| 现象 | 「确认预约」「取消预约」「拒绝」「新增/编辑场地」弹窗点确定后立即消失：接口成功还好，失败时弹窗已关闭，用户只能看到 toast；场地表单校验/后端校验失败时无法在原弹窗里改。 |
| 定位层 | 前端 · 公共 UI 层 `js/ui.js`（`openModal` / `openReasonModal`） |
| 根因 | `openModal` 用 `opt.onConfirm(...) === false` 同步判断是否关闭弹窗；页面把 `onConfirm` 改成 async 后返回的是 Promise（不等于 `false`），于是被当作"成功"立即关闭；`openReasonModal` 包装层也没有把 Promise 透传出去。 |
| 修法 | `openModal` 支持 `onConfirm` 返回 Promise：接口往返期间禁用「确定/取消」并显示「处理中…」，resolve `false` 保持弹窗（用于表单校验/接口失败）、其它值关闭；reject 保持弹窗；`openReasonModal` 改为 `return opt.onConfirm(value)` 透传 Promise。 |
| 回归结果 | 新增/编辑场地失败时弹窗保持打开且行内错误可见；预约、取消、拒绝、下线操作在接口返回后正确关闭并刷新列表，相关流程检查全 PASS。 |

### D3 匿名访问场地详情页被 1002 自动踢到登录页，无法"先看看时段"

| 要素 | 内容 |
| --- | --- |
| 现象 | 未登录用户从首页点进 `detail.html?id=1`，页面直接跳转到 `login.html?redirect=detail.html?id=1`，看不到场地详情和时段（实验四原型允许匿名浏览、点预约时再要求登录）。 |
| 定位层 | 前端 · 详情页 `js/detail.js` + 请求层 `js/api.js`（契约 API-11 要求登录） |
| 根因 | 详情页匿名也调用 `GET /api/rooms/{id}/matrix`，后端按契约返回 1002，`api.js` 对 1002 的既定行为是"清登录态并跳登录页"，于是公开页面被强制跳转。 |
| 修法 | `detail.js` 区分登录态：未登录时不请求 matrix（避免触发 1002 跳转），改用 `Store.slots` 缓存按时段字典渲染占位矩阵，点击时段引导登录并带 `redirect` 回跳；登录后再请求 matrix 展示 free/taken/mine/expired。同时 `Store.init()` 内校验 `/api/auth/me` 时使用 `skipAuthRedirect`，公开页不会被过期 token 强制跳走。 |
| 回归结果 | 匿名可正常浏览详情页并看到 8 个时段占位（无异常）；登录后矩阵显示后端计算状态（`mine,taken,free`）；无效 token 访问受限页仍按 1002 清登录态并跳登录页。 |

### D4 渲染辅助函数缓存未预热，列表出现「场地已下线（id=x）」/「—」

| 要素 | 内容 |
| --- | --- |
| 现象 | 「我的预约」「审批列表」页面上，场地名一列显示「场地已下线（id=1）」、时段一列显示「—」，但接口数据本身正常（含 room_name/slot_start_time）。 |
| 定位层 | 前端 · 页面初始化顺序 + `js/store.js` 缓存 |
| 根因 | 页面渲染模板通过辅助函数 `roomName(id)`/`slotText(id)`/`userName(id)` 同步读场地/时段/用户字典；接口化后页面只 await 了预约列表，没有 await 字典接口，缓存为空时辅助函数只能返回兜底文案。 |
| 修法 | 各页面 `load()` 中在渲染前 `await Promise.all([Store.rooms.all(...), Store.slots.all(), Store.users.all()])` 预热缓存（失败也不阻塞主体渲染）；`store.js` 明确区分异步列表接口与同步 `getCached()/cached()` 缓存读取，并在注释中写明调用前提。 |
| 回归结果 | 我的预约/审批列表场地名、时段、申请人姓名全部正确显示，无 JS 异常。 |

### D5 实验四本地 mock/注册数据残留在 localStorage，易被误判为"还在用本地数据"

| 要素 | 内容 |
| --- | --- |
| 现象 | 改造后浏览器里仍保留实验四的 `crbs_db_v1`、`crbs_session_v1`、`crbs_reg_users_v1` 键，旧会话/旧注册账号残留；验收时容易误以为页面数据来自本地 mock。 |
| 定位层 | 前端 · 数据层 `js/store.js`（`Store.init()`） |
| 根因 | 实验四以 localStorage 作为唯一数据源并持久化演示数据；接入后端后这些键已无意义但不会自动清除。 |
| 修法 | `Store.init()` 启动时清理上述遗留键；登录态统一改为契约规定的 `crbs_token_v1` + `crbs_user_v1` 快照。 |
| 回归结果 | 每次页面加载后仅保留契约规定的登录键；匿名访问无残留登录态；页面数据全部来自 8080 接口（关闭后端时页面给出「无法连接后端服务」提示而非展示本地 mock 数据）。 |

### D6 验证工具环境：headless 浏览器在沙箱内不可用（非产品缺陷）

| 要素 | 内容 |
| --- | --- |
| 现象 | `msedge --headless=new --dump-dom` 无输出，stderr 报 `mojo platform_channel Check failed: 拒绝访问 (0x5)`、crashpad OpenProcess 拒绝访问；Playwright 类方案同样需要拉起浏览器进程，不可用。 |
| 定位层 | 验证环境（DSH 会话沙箱），与前后端代码无关 |
| 根因 | 沙箱禁止创建浏览器所需的 mojo 命名管道/IPC 通道。 |
| 修法 | 退化为 Node 20 + jsdom 在进程内执行真实页面脚本（真实加载 8081 的 js、真实请求 8080），并显式补 CORS 预检校验；同时保留 `--static` 快速模式。 |
| 回归结果 | 8 页 + 两条主流程 + 横切检查共 98 项可在无浏览器环境下稳定复跑；建议有条件时再用真实浏览器人工确认一次视觉/布局。 |

---

## 7. 未解决问题与遗留事项

| 项 | 状态说明 |
| --- | --- |
| 功能性遗留缺陷 | **无**。98 项自动化检查全部通过；后端 19 个接口相关调用路径均符合契约。 |
| 视觉/布局 | 本次验证不覆盖像素级渲染（jsdom 不执行布局），建议有真实浏览器环境时人工过一遍 8 个页面观感；功能数据流已全部覆盖。 |
| 联调产生的测试数据 | 最终一轮验证只新建 id 超出基线的新行，不改动种子基线：种子预约 id1–9 状态、场地 id1–6、用户 id1–7 均保持还原后的基线（已逐条核对）。新增痕迹：预约 #10（学生预约后取消）、#11（管理员通过后强制取消）、#12（管理员拒绝），场地 #7（联调验证场地，已逻辑删除），用户 #8（注册测试账号）。均不占用时段、不影响演示；如需完全干净，重跑 `sql/02_seed.sql` 即可。 |
| 演示账号口令 | 统一 `123456`，登录页演示按钮自动填充，契约 §0.3 一致。 |
| 后端契约缺陷 | 联调期间未发现，未向 backend-dev 提交缺陷单。 |

---

## 8. 证据文件

| 文件 | 内容 |
| --- | --- |
| `booking-frontend/docs/integration-verify.log` | 最终一轮 98 项逐条 PASS/FAIL 输出（含每项实际值） |
| `booking-frontend/docs/integration-verify-result.json` | 结构化结果（mode/total/passed/failed + 逐项 area/name/ok/detail） |
| `.tmp/jsdom-env/verify.mjs` | 可复跑的验证脚本（Node + jsdom） |

---

## 9. 结论

1. **8 个页面**（首页、登录、注册、详情、我的预约、审批列表、场地管理、404）全部可正常加载、无 JS 异常，顶栏与页脚文案正确，登录态行为符合契约。
2. **两条主流程**（学生：登录→列表→详情→预约→我的预约→取消→退出；管理员：登录→审批通过/拒绝/强制取消→场地新增/编辑/下线）均端到端可用，数据真实落库并可在页面回显。
3. **横切能力**（CORS、1002/1003/1004 错误码、1002 自动跳登录、snake_case 字段）全部符合契约。
4. 联调中暴露的 5 个前端缺陷已全部修复并回归，1 个验证环境限制已给出替代方案；**无未解决功能性问题**。
