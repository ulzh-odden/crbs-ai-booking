# CRBS 比赛版 · 演示环境实测记录（H2 demo / 单 jar / 并发 / 部署配置）

> 执行人：demo-deploy ｜ 时间：2026-12-15 18:15–18:50（Asia/Shanghai）
> 被测目录：`比赛版-AI原生代码创意编程/`（原 `实验十三-核心功能编码与联调/` 未改动）
> 环境：Windows + JDK 17.0.13（`JAVA_HOME=E:\20970`）+ Maven 3.9.16 + Spring Boot 2.7.18 + H2 2.1.214（Maven 从 aliyun 镜像下载到工作区 `.m2repo`）
> 端口约定：**demo 用 8090**（8080 留给 backend-ai/lead 的 MySQL 实例）；MySQL 默认 profile 只读验证用 8097；AI 抽检用 8098；**8080/8090 未与其他任务冲突**。测试结束已释放 8090/8097/8098，删除临时 `data/`。
> 关联文档：[`部署说明.md`](部署说明.md)、[`../README.md`](../README.md)、[`../tests/ai_test_result.md`](../tests/ai_test_result.md)、[`../booking-backend/docs/ai-api-smoke.md`](../booking-backend/docs/ai-api-smoke.md)。

---

## 0. 结论摘要（TL;DR）

| 项 | 结果 |
| --- | --- |
| 构建 `clean package -DskipTests` | ✅ BUILD SUCCESS（首次 13.6s 含下载 H2，缓存后 7.3s）；jar 29,094,346 字节，内含前端静态资源 23 个文件 + AI 代码 + H2 SQL |
| H2 demo（`--spring.profiles.active=demo`，8090） | ✅ 建表+种子成功：6 用户（+1 停用逻辑删除）/ 5 开放+1 下线场地 / 8 时段 / 8 有效预约+1 逻辑删除；`/api/stats` = 5/5/8/8/2 |
| 旧接口冒烟（64 条：19 接口 + 38 失败用例 + 统计） | ✅ **64/64 通过**（对 8090 H2 demo；脚本副本改 BASE，原脚本未改） |
| 演示端到端验证 `deploy/demo_verify.py` | ✅ **76/76 通过**：静态 20 项 + 旧接口/种子 51 项 + 并发唯一索引 5 项；失败 0 |
| 静态首页 `/` 与同源前端资源 | ✅ `/`、`/ai-assistant.html`、`/login.html`…、`/js/*`、`/css/*` 均 200；`js/api.js` 含 `location.origin`（同源）；`/h2-console`、`/actuator/health` 均 404；404/错误响应无堆栈 |
| **10 并发抢同一空闲时段** | ✅ **仅 1 条成功（code=0）+ 9 条 1004 业务冲突 + 0 个 5xx/5000**；H2 落库该格有效占用=1；矩阵显示已占用 |
| 取消/拒绝释放（`occupancy_marker=NULL`）后同格可再次预约 | ✅ 通过（取消/拒绝后矩阵回 `free`，另一学生可成功预约同一格） |
| AI 6 接口（H2 demo 下抽检） | ✅ `/api/ai/status` → `mode=local,llm_enabled=false`；`parse` 候选 8、`need_confirm=true`；`recommend` 8 条；`alternatives` 返回冲突原因；`qa` 命中/未匹配正常；`peak` 8 时段、`sample_size=8`；未登录 401/1002；超窗 1004 |
| AI 完整测试（40 条，`tests/ai_test.py`，8080 MySQL） | ✅ **40/40 通过**（`tests/ai_test_result.md`，2026-12-15 18:39:29；由 lead/backend-ai 执行，本记录仅引用） |
| 默认 MySQL profile（8097，仅只读检查） | ✅ `--spring.profiles.active=mysql` + `DB_PASSWORD`/`APP_TOKEN_SECRET` 环境变量启动成功；`/api/stats` 200（room 5 / open 5 / slot 8 / reservation 8）；登录 admin 0；`/api/rooms` 5；`/api/ai/status` 0；`/` 200 |
| 环境变量缺失行为 | ✅ `APP_TOKEN_SECRET` 缺失 → **启动失败**并提示 `Could not resolve placeholder 'APP_TOKEN_SECRET'`；`DB_PASSWORD` 缺失 → 应用可启动但 DB 请求 500（不落空口令），`start-local`/`run_backend` 会先校验并提示；`.env` 加载器（`scripts/load_env.ps1`）隔离测试通过 |
| 一键脚本 | ✅ `start-demo.bat 8090 --no-browser` 实测：清 `data\` → 启动 H2 → `/api/stats` 基线；`stop.bat 8090` 能定位 PID 并发送 taskkill；`reset-demo.bat 8090` 删除 `data\`（见 §7 沙箱限制说明）；`.sh` 未能在本沙箱执行（见 §9） |
| 二维码 `deploy/make_qr.py` | ✅ 纯标准库实现；19 个 URL（版本 2–10、掩码 0/2/3/4/6）矩阵与 `qrcode` 8.2 库同版本同掩码**逐模块完全一致**；PNG 264×264 反解回矩阵一致；超长 URL 正确报错；`--engine qrcode` 可用 |
| cloudflared 脚本 | ✅ 预检 + 输出解析 + 地址落盘用假 `cloudflared.cmd` 验证（真实隧道未建，本机未装 cloudflared、未做外网验证） |
| Docker 镜像 | ⚠️ 本机无 docker CLI，未执行 `docker build`；Dockerfile 复用的是已验证的 Maven 构建；entrypoint 为纯 shell（已审阅） |
| 密钥清洗 | ✅ 全目录 grep：无原实验十三 MySQL 口令明文、无原默认 token secret、无 `sk-*` 真实 Key；无 `.env` 文件；仅 `.env.example` 占位符（详见 §10） |

> 结论：**H2 演示模式、单 jar 同源、并发唯一索引、环境变量化、部署配置均已就绪**；评审可先用 `start-demo.bat` 本地演示，公网按 `deploy/部署说明.md` 走 Railway（推荐）/Sealos/Zeabur/Render/cloudflared。

---

## 1. 构建（Maven）

命令（工作区根目录下）：

```powershell
$env:JAVA_HOME='E:\20970'
mvn -B -s "C:\Users\20970\Documents\deepseek-harness\default-workspace\.mvn-settings.xml" `
    -f "比赛版-AI原生代码创意编程\booking-backend\pom.xml" clean package -DskipTests
```

实测输出（关键行）：

```
[INFO] --- resources:3.2.0:copy-resources (copy-frontend-to-static) @ booking-backend ---
[INFO] Copying 20 resources                     # 首次构建时前端为 8 旧页；后续含 AI 页为 23 个静态文件
[INFO] --- compiler:3.10.1:compile (default-compile) @ booking-backend ---
[INFO] Compiling 38 source files ...            # 首次；含 AI 后为 60+ 源文件（编译成功）
[INFO] --- jar:3.2.2:jar (default-jar) @ booking-backend ---
[INFO] Building jar: ...\booking-backend\target\booking-backend-1.0.0.jar
[INFO] --- spring-boot:2.7.18:repackage (repackage) @ booking-backend ---
[INFO] BUILD SUCCESS
[INFO] Total time: 7.266 s                       # 依赖缓存后；首次 13.623 s（含 H2 下载）
```

最终产物核对（`jar tf`）：

- `target/booking-backend-1.0.0.jar`：**29,094,346 字节**，构建时间 2026-12-15 18:36:56；
- 含：`BOOT-INF/classes/com/campus/booking/ai/AiController.class` 等 60+ AI/旧类、`BOOT-INF/classes/ai/faq.json`、`BOOT-INF/classes/application.yml`、`BOOT-INF/classes/application-demo.yml`、`BOOT-INF/classes/db/h2/{schema,data}.sql`；
- 含前端静态资源 **23 个文件**：8 个旧页 + `ai-assistant.html`、`css/{tokens,pages,ai}.css`、`js/{api,store,ui,ai,auth,home,detail,404,my-reservations,admin-approvals,admin-rooms}.js`（`docs/`、`scripts/`、`node_modules`、`.tmp` 已排除）；
- 验证 `static/js/api.js` 同源逻辑：`? global.location.origin` 存在；`static/ai-assistant.html`、`static/css/ai.css`、`static/js/ai.js` 均在 jar 内。

> 构建期间与 backend-ai 的协调：backend-ai 在 `target` 构建完成后把 jar 复制到 `.tmp/ai-tests/` 运行 8080；本任务所有 8090/8097/8098 运行均使用 `.tmp/` 副本（`.tmp/demo-run/booking-backend.jar`），**未占用 target 的 jar**；最终 `clean package` 在 backend-ai 收尾后执行成功（BUILD SUCCESS，18:36:56）。

---

## 2. H2 demo 模式（建表 + 种子 + 单 jar 同源）

启动（测试用 8090；正式本地演示默认 8080）：

```powershell
# 方式 A：一键脚本（自动清 data\、构建缺省 jar、打开浏览器）
.\start-demo.bat 8090 --no-browser
# 方式 B：直接运行（每次启动前先删 data\）
java -jar .tmp\demo-run\booking-backend.jar --spring.profiles.active=demo --server.port=8090
```

启动日志（节选）：

```
The following 1 profile is active: "demo"
Tomcat initialized with port(s): 8090 (http)
HikariPool-1 - Start completed.
[AI-05] FAQ 加载完成，15 条
Adding welcome page: class path resource [static/index.html]
Tomcat started on port(s): 8090 (http) with context path ''
Started BookingApplication in 3.7~5.5 seconds
```

- H2 数据文件：`./data/crbs.mv.db`（`DEMO_DB_PATH` 可改）；`spring.sql.init` 每次启动执行 `db/h2/schema.sql`（DROP+CREATE）与 `data.sql`（种子）。
- 首次启动 `/api/stats` 返回：

```json
{"code":0,"msg":"操作成功","data":{"room_count":5,"open_room_count":5,"slot_count":8,"reservation_count":8,"pending_count":2}}
```

  → 与 MySQL 种子基线一致：5 开放场地 + 1 下线（ADMIN `include_deleted=true` 可见 6 条）、8 时段、8 条有效预约（PENDING 2 / APPROVED 3 / REJECTED 1 / CANCELLED 2）+ 1 条逻辑删除，6 个有效用户（另 1 个停用逻辑删除）。
- H2 SQL 与 `sql/01_schema.sql`、`02_seed.sql` 同构：4 表、`uk_reservation_active_slot` 唯一约束、外键/索引、BCrypt 哈希与 MySQL 种子完全一致（同一批 `$2a$10$...` 哈希，登录 `123456` 校验通过）。
- 自增起点：种子显式 id=1~9（及用户/场地/时段），H2 identity 不会随显式插入前移，`data.sql` 末尾 `ALTER TABLE ... ALTER COLUMN id RESTART WITH 100`；实测新预约/新场地 id 从 **100** 起（`id=100`），不与种子冲突。
- H2 日期函数：`CURRENT_DATE`、`TIMESTAMPADD(DAY, 1, CURRENT_DATE)`、`TIMESTAMPADD(HOUR, -5, CURRENT_TIMESTAMP)`（H2 不支持 MySQL `NOW() - INTERVAL`/`ON UPDATE CURRENT_TIMESTAMP`；业务代码已在 Java 侧显式写 `update_time`，故 H2 表结构省略 `ON UPDATE`）。
- 前端静态资源：Maven `maven-resources-plugin` 在 `process-resources` 复制 `../booking-frontend/**` 到 `target/classes/static`；Spring Boot 欢迎页自动映射 `/`；同源访问 `/api/**`（无需 CORS；8081/5500 分离调试模式仍保留）。

---

## 3. 旧接口回归：64 条冒烟（H2 demo，8090）

脚本：`booking-backend/scripts/smoke_test.py`（默认请求 `http://localhost:8080`；为验证 8090 在 `.tmp` 复制并仅改 `BASE`/`OUT_FILE`，**原脚本未改**）。

```
CRBS 后端接口冒烟测试  server=http://localhost:8090
...
==============================================================================
用例总数 64，失败 0 条
==============================================================================
```

覆盖：登录（管理员/学生/错误口令/不存在/空参）、当前用户/未登录/伪造 token、退出、场地列表/`include_deleted`（ADMIN 6 条 vs 学生 5 条）/详情/下线、新增/编辑/下线场地与越权、时段 8 条、矩阵（今天/明天/超窗 1004/未登录 1002/缺 date）、提交预约、重复预约 1004、管理员预约 1004、超窗 1004、场地不存在/未开放、时段不存在、过期时段、审批通过/重复审批、审批拒绝/重复拒绝、取消/重复取消/越权取消/管理员强制取消/记录不存在、我的预约、全部预约（PENDING/不过滤/学生 1003）、用户列表、注册/重复用户名/重复学号/密码过短/用户名不合规/注册→登录闭环、首屏统计。

> 说明：冒烟脚本会写入测试数据（预约/场地/注册用户），在 demo 模式下重启即重置；本次实测两次（18:23 构建与 18:36 最终构建各一次）均 **64/64 通过**。原始响应在 `.tmp/smoke-raw-h2.json`（测试产物，不入库）。

---

## 4. 端到端验证：`deploy/demo_verify.py`（76 项全通过）

命令（对全新启动的 demo 实例）：

```powershell
.\.venvs\ds\Scripts\python.exe deploy\demo_verify.py --base http://localhost:8090 --out .tmp\demo-verify-final.json
```

最终构建（18:36:56）实测结果：

```
合计 76 项，通过 76，失败 0
分组：静态资源（单 jar 同源）20 项 ｜ H2 种子与旧接口 51 项 ｜ 并发唯一索引（H2）5 项
```

关键用例与实测值（节选）：

| 项 | 实测 |
| --- | --- |
| `GET /`（浏览器 Accept） | 200，3765 字节，含首页 HTML |
| `/login.html`、`/detail.html`、`/my-reservations.html`、`/admin-approvals.html`、`/admin-rooms.html`、`/register.html`、`/404.html`、`/ai-assistant.html` | 全部 200 |
| `/js/{api,store,ui,ai}.js`、`/css/{tokens,pages,ai}.css` | 全部 200；`js/api.js` 含 `location.origin`（同源） |
| `/h2-console`、`/actuator/health` | 404（未暴露） |
| 404/API 错误响应 | 无堆栈（`GlobalExceptionHandler` + `server.error.include-stacktrace: never`） |
| 种子基线 | room 5 / open 5 / slot 8 / reservation 8 / pending 2；admin 可见 6 场地；PENDING id={1,5}；student01 我的预约 3 条 |
| 矩阵 | 8 格；今天全 expired（当前 18:xx 已过全部时段）；明天正常；后天 1004/400；未登录 1002/401 |
| 预约主链路 | student01 提交（id=100, PENDING）→ student02 重复 1004 → admin 审批 APPROVED → 重复审批 1004 → 我的预约含连表增强字段 → student01 取消（含原因）→ 矩阵回 free → student02 可再次预约同格（NULL 释放验证）→ 重复取消 1004 |
| 拒绝链路 | student03 提交 → admin 拒绝（含原因）→ 时段释放 → student01 可预约该格 |
| 场地 CRUD | 新增 id=100（H2 RESTART 生效）→ 编辑 → 下线 → 重复下线 1004；学生新增 1003/403 |
| 注册 | student09 注册成功 → 登录闭环；重复用户名 1004 |
| **并发** | 10 线程同时 POST 同一空闲格（room=1, date=2026-12-16, slot=5）→ codes `[0, 1004×9]`（其中一次实测 `[1004, 1004, 0, 1004...]`，成功者随机）；`active_reservations=1`；矩阵 `mine`/`taken`；0 个 5000/5xx |
| 错误路径 | 密码错误 1004、未登录 1002/401、超窗 1004/400、越权 1003/403 等 msg 与契约一致 |

> 验收建议：部署后先跑只读 `demo_verify.py --base <URL> --mode baseline`（不写数据）；本地/演示库再跑全量（会写数据，重启或 `02_seed.sql` 复位）。

---

## 5. AI 接口在 H2 demo 下抽检（最终构建，8098 隔离实例）

为不影响 lead 最终验收（8080/8090 由 lead 使用），AI 抽检使用**最终构建的 jar** 在 8098 启动独立实例，`DEMO_DB_PATH` 指向 `.tmp/demo-ai-check/crbs`（不占用 `比赛版/data`），**全新空库**：

```
stats baseline: 200 {'room_count': 5, 'open_room_count': 5, 'slot_count': 8, 'reservation_count': 8, 'pending_count': 2}
AI-01 status: 200 0 {'mode': 'local', 'llm_enabled': False, 'model': None, 'provider': 'local-rules', 'features': ['parse_reservation', 'recommend', 'alternatives', 'qa', 'peak']}
AI-02 parse: 200 0 src=local degraded=False candidates=8 need_confirm=True missing=[]
AI-03 recommend: 200 0 recs=8 summary=为你推荐 8 个符合条件的时段
AI-04 alternatives: 200 0 reason=EXPIRED same_room=0 other_same=0        # 今天 slot1 已过期（18:xx），近 24h 窗口无可替代
AI-05 qa: 200 0 src=local matched=2 answer=在「我的预约」页学生可以取消自己的预约（管理员可强制取消任意...
AI-06 peak: 200 0 slots=8 sample_size=8 disclaimer=统计基于库内现有 8 条预约记录（演示数据），样本较少，仅供...
AI-05 unmatched: 200 0 matched=0 suggestions=3
AI-02 unauth: 401 1002
AI-06 out-of-window: 200 1004 只能预约当前起 24 小时内的时段
```

- 说明：AI 接口全部走真实 H2 数据（`sample_size=8` 与种子一致）；无 Key 时 `mode=local`、`degraded=false`；解析结果 `need_confirm=true`（后端不自动提交）；未登录解析返回 401/1002（白名单外）。
- **完整 AI 测试 40 条**（AI-T01~AI-T41，含降级/限流/注入/权限）见 [`../tests/ai_test_result.md`](../tests/ai_test_result.md)：2026-12-15 18:39:29 在 `http://localhost:8080`（MySQL）实测 **40/40 通过**；本记录不重复执行，仅补充「同一套 AI 代码在 H2 demo 下可用」的抽检证据。
- 另：AI 抽检的更早一次（在 demo_verify 写数据后的实例上）`peak sample_size=13`（种子 8 + 验证脚本新增未删除预约 5），与「统计来自真实库内数据」口径一致。

---

## 6. 环境变量化与 profile 行为

### 6.1 默认 MySQL profile（只读验证，8097）

```powershell
$env:SPRING_PROFILES_ACTIVE='mysql'
$env:DB_PASSWORD='<本地 MySQL root 口令>'      # 仅本次进程环境变量，未写入任何文件
$env:APP_TOKEN_SECRET='local-only-verify-secret-0123456789abcdef'
java -jar .tmp\demo-run\booking-backend.jar --server.port=8097
```

日志：`The following 1 profile is active: "mysql"`、`Tomcat started on port(s): 8097`、`Started BookingApplication in 4.951 seconds`。

只读接口实测（未对 MySQL 做任何写操作）：

```
stats: 200 {'room_count': 5, 'open_room_count': 5, 'slot_count': 8, 'reservation_count': 8, 'pending_count': 1}
login admin: 200 0 ADMIN
rooms: 200 0 count= 5
ai status: 200 0 local
homepage: 200 len= 3765
```

> ⚠️ **观察（非本任务改动）**：18:39 读取本地 MySQL 时 `reservation_count=8`、`room_count=5`、`slot_count=8` 保持基线，但 `pending_count=1`（种子期望 2），说明本地 MySQL 当时有测试残留状态（某条 PENDING 被审批/取消）。**建议 lead 最终验收前重导 `sql/02_seed.sql`（或跑 `scripts\db_init.ps1`）复位为 6/5/8/8 完整基线。** 本任务全程未对本地 MySQL 写入。

### 6.2 `.env` 加载器（隔离测试）

把 `scripts/load_env.ps1` 复制到 `.tmp/envtest/scripts/` 并放 `.tmp/envtest/.env`（含注释、带引号值、普通值），dot-source 后读取：

```
DB_PASSWORD=[my-dummy-pass]        # 普通值
APP_TOKEN_SECRET=[quoted-secret-value]   # 双引号被正确剥离
AI_MODEL=[deepseek-chat]
```

→ 注释跳过、引号剥离、不覆盖已有环境变量（命令行 > `.env`）逻辑正确；`.env` 本身不入库（`.gitignore` + `.dockerignore` 双保险）。

### 6.3 缺失环境变量行为（实测）

| 场景 | 实测结果 |
| --- | --- |
| 默认 profile，`APP_TOKEN_SECRET` 未设置 | **启动失败**：`Could not resolve placeholder 'APP_TOKEN_SECRET' in value "${APP_TOKEN_SECRET}"`（`jwtUtil` 注入失败）→ 符合 spec「缺失启动失败并提示」 |
| 默认 profile，仅 `DB_PASSWORD` 未设置（`APP_TOKEN_SECRET` 已设） | 应用**可启动**（Hikari 延迟初始化），但 `/api/stats` 返回 **500**（连接 MySQL 认证失败），**不会以空口令误连**；`start-local`/`run_backend.ps1` 在启动前校验 `DB_PASSWORD` 并给出中文提示（已实测：`[错误] 未设置 DB_PASSWORD（MySQL 口令）…`） |
| `scripts/db_init.ps1` 无 `DB_PASSWORD` | 退出码 1，输出清晰提示（复制 `.env.example`；无 MySQL 可用 `start-demo`）；未访问数据库 |
| `scripts/run_backend.ps1` 无变量 | 退出码 1，提示缺少 `DB_PASSWORD, APP_TOKEN_SECRET`；未启动 Maven |
| demo profile（`start-demo.bat`/jar `--spring.profiles.active=demo`） | **无需任何环境变量**（不设 `DB_PASSWORD`/`APP_TOKEN_SECRET` 实测启动成功；`APP_TOKEN_SECRET` 用 demo 默认值 `crbs-demo-only-secret-change-me`） |

> 文档已按实测修正（README/部署说明/后端 README）：`APP_TOKEN_SECRET` 缺失=启动失败；`DB_PASSWORD` 缺失=数据库请求失败（脚本先行校验）。

---

## 7. H2「已存在文件只读 [90097]」现象与处理（重要）

### 7.1 现象（本机 DSH Windows 沙箱特有）

同一 demo 实例**第二次启动**（`data/crbs.mv.db` 已存在）时启动失败：

```
Caused by: org.h2.jdbc.JdbcSQLNonTransientException: The database is read only;
SQL statement: DROP TABLE IF EXISTS t_reservation [90097-214]
  at org.h2.engine.Database.checkWritingAllowed(Database.java:1724)
  ...
```

### 7.2 根因（已定位到 H2 源码）

- H2 `FileStore.open()`（`org/h2/mvstore/FileStore.java:155`）：
  `if (f.exists() && !f.canWrite()) { readOnly = true; }`
- 本 DSH 沙箱下（受限令牌 + ACL），Java `Files.isWritable()` 对**已存在的工作区文件恒返回 false**（`FileChannel.open(WRITE)`/`RandomAccessFile("rw")` 实际可写），已用探针实测：
  `probe.txt isWritable=false File.canWrite=true chan=true append=true`（对旧文件与同一 job 新建文件均如此）。
- 因此 H2 打开**已存在**的 `crbs.mv.db` 时判定只读 → `schema.sql` 的 `DROP TABLE` 报 90097。**这是沙箱环境的文件可写性探测问题，不是应用/DDL 问题**；普通 Windows/Linux 上 `Files.isWritable()` 为 true，H2 重开可写，`spring.sql.init` 会正常 DROP/CREATE 重置（本机无法复现普通环境，但逻辑与 H2 官方行为一致）。

### 7.3 处理（已落地，保证「每次启动重置」且可重复启动）

1. `start-demo.bat` / `start-demo.sh`：**每次启动先删除 `data\`**（与「每次启动重置演示数据」语义一致）→ H2 每次都新建文件，必然可写；
2. `deploy/docker-entrypoint.sh`：demo profile 启动前 `rm -f ${DEMO_DB_PATH}.{mv,trace,lock}.db`（Docker/Railway/Render 等同样保证每次启动重置）；
3. `reset-demo.bat/.sh`：停止 demo 并删除 `data\`（供直接 `java -jar --spring.profiles.active=demo` 的用户用）；
4. README/部署说明/FAQ 已写明：**直接 `java -jar ... --spring.profiles.active=demo` 重复启动前需删 `data\`**；用 `start-demo` 则自动处理。云数据库/MySQL profile 不涉及此问题。

### 7.4 验证

- `start-demo.bat 8090 --no-browser`：先删 `data\` → 启动成功 → `/api/stats` = 5/5/8/8/2；再次执行同一命令（data 已存在）→ 仍成功（脚本先删）→ 基线一致（**重复启动验证通过**，见 §8）。
- `reset-demo.bat 8090`：删除 `data\` 成功（`[OK] data\ removed.`）。
- 直接 jar（不删 data）重复启动：复现 90097 失败（证据见 §7.1），符合预期；删除 `data\` 后成功。

---

## 8. 一键脚本实测（Windows `.bat`）

| 脚本 | 实测 |
| --- | --- |
| `start-demo.bat 8090 --no-browser` | 输出 `[1/3] Found ...jar` → `[2/3] Resetting demo data: removing data\` → `[3/3] Starting CRBS demo server` → Spring 启动 → `Tomcat started on port(s): 8090`；`/api/stats` 基线 5/5/8/8/2；无 `data\` 时自动清空并重建。首次无 jar 时走 `:build`（`mvn ... clean package -DskipTests`），有 `.mvn-settings.xml` 自动带 `-s` |
| `stop.bat 8090` | 通过 `netstat -ano` 找到监听 PID 并 `taskkill /F /T`（输出 `[STOP] port 8090 - PID ...`）；无监听时输出 `No CRBS process could be stopped on port(s) 8090.`。**DSH 沙箱限制**：跨 job 启动的进程被 OS 拒绝 `taskkill`（`ERROR: Access denied`，实测），故本次用 harness 作业控制停止；普通 Windows 同用户会话下 `taskkill` 正常。脚本已对失败给出 `[WARN] Could not stop PID ...` 提示 |
| `reset-demo.bat 8090` | 先调用 `stop.bat`，再重试删除 `data\`（最多 6 次、每次 1s）；实测 `[OK] data\ removed.`，随后 `data` 不存在 |
| `.bat` 编码 | **故意全 ASCII + CRLF**：中文 Windows cmd 对 UTF-8 批处理的解析不稳定（实测 UTF-8 中文注释/echo 会导致 `... was unexpected at this time` 与命令截断），改为 ASCII 消息后跨代码页稳定；中文说明在 README/部署文档 |
| `start-local.bat` | 未在本次执行（会 `db_init` 重建本地 MySQL 并在 8080 起服务；8080 由 backend-ai/lead 使用，避免冲突）。其依赖的 `db_init.ps1`/`run_backend.ps1`/`serve_frontend.ps1` 已分别验证错误路径/.env 加载/语法；`serve_frontend.ps1` 仅加 UTF-8 BOM（不改变逻辑） |
| `.ps1` 编码 | PowerShell 5.1 读取 UTF-8 无 BOM 中文脚本会乱码并语法报错（原脚本同样存在该隐患）；已为 `scripts/load_env.ps1`、`db_init.ps1`、`run_backend.ps1`、`serve_frontend.ps1`、`deploy/cloudflared-quick-tunnel.ps1` 加 **UTF-8 BOM**，本机 `powershell -NoProfile -File` 实测解析与运行正常 |

---

## 9. 部署相关实测与未执行项（如实记录）

### 9.1 二维码（已充分验证）

`deploy/make_qr.py` 为**纯 Python 标准库** QR 实现（Byte 模式、纠错 M、版本 1–10 自动、Reed-Solomon、自动掩码、PNG 直写），无需 pip。

验证 1：与 `qrcode` 8.2 库逐模块比对（同版本 + 同掩码）：

- 第一组 8 个真实场景 URL：`http://localhost:8080`、`http://localhost:8090/`、`https://crbs-demo.onrender.com`、`https://crbs-demo.up.railway.app/`、长路径 Railway URL、`https://<uuid>.trycloudflare.com`、长 `example.com` URL、带 query 的局域网 URL → **8/8 MATCH**（版本 2/3/4/5；掩码 0/2/4/6）；
- 第二组按容量边界构造 11 个 URL，覆盖 **版本 2–10**（长度 15/27/43/63/85/107/123/153/181 字节等）→ **11/11 MATCH**（含掩码 0/2/3）；
- 超长（300 字节）→ `ValueError: URL 过长：300 字节，超出本实现支持的上限（213 字节，版本 10-M）`；
- PNG 写出（264×264，8bit RGB，静区 4 模块）→ 用标准库解析 PNG 像素**反解回矩阵与输入矩阵逐格一致**；
- `--engine qrcode` 路径（qrcode 8.2 安装于 `.tmp/pylibs`）可正常生成 PNG；
- 示例产物：`deploy/qr-sample-localhost.png`（1,179 字节，264×264，v2/mask 6，指向 `http://localhost:8080/`，**仅作脚本自检示例**；正式二维码待拿到公网 URL 后由 lead 生成）。

> 未用 OpenCV 解码（pip 安装 opencv 过慢已中止）；「与 qrcode 库矩阵完全一致 + PNG 反解一致」已等价覆盖编码/纠错/矩阵/掩码/渲染正确性。

### 9.2 cloudflared 隧道脚本

- 本机未安装 cloudflared（`Get-Command cloudflared` 为空），未建立真实隧道；
- 用 `.tmp/fake-cf/cloudflared.cmd` 模拟输出 `https://fake-demo-abc123.trycloudflare.com` 验证：本机 `/api/stats` 预检 200 → 启动 → 解析 URL → 打印横幅 → 写入 `.tmp/last-tunnel-url.txt` → 提示二维码命令；结果正确；
- 无 cloudflared 时给出中文安装指引（winget / GitHub Releases / `CLOUDFLARED_PATH`）并退出 1（已验证）；
- 真实网络可用性需在用户机器 `winget install --id Cloudflare.cloudflared` 后按 `deploy/部署说明.md` §7 操作（预检与解析逻辑已测）。

### 9.3 Docker 镜像

- 本机无 `docker` CLI（`Get-Command docker` 为空），**未执行 `docker build` / `docker run`**；
- Dockerfile 构建阶段命令与 §1 已验证的 Maven 构建一致（`mvn -B -f booking-backend/pom.xml clean package -DskipTests`，上下文含 `booking-backend/`、`booking-frontend/`、`deploy/docker-entrypoint.sh`）；
- 运行时：`eclipse-temurin:17-jre`、非 root uid 10001、`SPRING_PROFILES_ACTIVE=demo`、`PORT=8080`、`DEMO_DB_PATH=/app/data/crbs`、`JAVA_OPTS` 适配 512MB；entrypoint 为 `sh`（启动前按 profile 清理 H2 文件）；
- `.dockerignore` 已排除 `.env`、`.env.*`、`target`、`node_modules`、`data`、`docs`、`specs`、`tests`、`参赛材料` 等；
- 建议首次真实部署时观察构建日志并做 §10 验收清单（Railway/Render 均会执行 Dockerfile）。

### 9.4 `.sh` 脚本

- Windows 本机 Git Bash 在 DSH 沙箱下无法创建 signal pipe（`fatal error - couldn't create signal pipe, Win32 error 5`），**未实际执行** `start-demo.sh`/`start-local.sh`/`stop.sh`/`reset-demo.sh`/`docker-entrypoint.sh`；
- 已人工逐行审阅（set -euo pipefail、.env 安全解析不 source、DB_URL 解析、nohup/PID、日志、curl 就绪探测、端口清理）；Linux/macOS 上如遇差异可在 `deploy/部署说明.md` FAQ 补充；
- Windows 原生路径已用 `.bat` 实测（见 §8）；`docker-entrypoint.sh` 逻辑简单（`sh` + `rm -f` + `exec java`）。

---

## 10. 安全与密钥清洗（最终 grep）

- 全目录检索（排除 `.git`、`target`、`node_modules`、`data`、二进制）：
- 原实验十三 MySQL 口令明文（`root` 真实口令）→ **0 命中**；
- 原实验十三默认 token secret 旧值（原 `application.yml` 中的硬编码值）→ **0 命中**；
  - `sk-[A-Za-z0-9]{16,}`（真实 Key 形态）→ **0 命中**；
  - 无 `.env` / `.env.local` 文件；仅 `.env.example`（占位符 `replace-with-...`）。
- 已清理的文件：`application.yml`（改 `${DB_PASSWORD}`/`${APP_TOKEN_SECRET}`）、`README.md`、`booking-backend/README.md`、`docs/01_接口契约表.md`、`scripts/db_init.ps1`、`scripts/run_backend.ps1`、`scripts/api_test.py`、`scripts/verify_exception_paths.py`、`scripts/make_report.py`、`booking-backend/scripts/jmeter/run_jmeter_tests.py`；`tests/ai_test.py` 由 lead 改为读环境变量/`.env`（无默认值）。
- `application.yml`：`DB_PASSWORD`、`APP_TOKEN_SECRET` 无默认值；`DB_URL`/`DB_USERNAME` 为本地默认（不含口令）；`AI_*` 默认空/官方默认端点。
- `application-demo.yml`：`APP_TOKEN_SECRET` 默认 `crbs-demo-only-secret-change-me`（纯演示，文档注明公网可覆盖）；H2 console 关闭；mapper 日志 WARN。
- 运行态：H2 console `/h2-console` 404、`/actuator/health` 404、错误响应不返堆栈（§4 实测）。
- `.gitignore` 已含 `.env`、`.env.local`、`data/`、`logs/`、`.tmp/`、`__pycache__/`、`.crbs-*.pid`；`.dockerignore` 排除 `.env*`（保留 `.env.example`）。

---

## 11. 测试产物与可复现命令

| 产物 | 位置 | 说明 |
| --- | --- | --- |
| 演示验证结果 JSON | `.tmp/demo-verify-final.json`（测试产物，不入库） | 76 项逐条结果；可重跑生成 |
| 64 条冒烟原始响应 | `.tmp/smoke-raw-h2.json`（测试产物） | 对 8090 的原始响应 |
| AI 抽检输出 | `.tmp/ai-final-check.txt`（测试产物） | §5 的原始输出 |
| 40 条 AI 测试结果 | `tests/ai_test_result.md` / `.json` | lead/backend-ai 在 8080 执行（40/40） |
| 示例二维码 | `deploy/qr-sample-localhost.png` | 仅脚本自检示例（指向 localhost） |

复现步骤：

```powershell
# 1) 构建（可选；start-demo 缺 jar 时会自动构建）
mvn -B -s ..\.mvn-settings.xml -f booking-backend\pom.xml clean package -DskipTests

# 2) 启动 demo（8090，避免与本地 8080 冲突）
.\start-demo.bat 8090 --no-browser

# 3) 另开终端验证
.\.venvs\ds\Scripts\python.exe deploy\demo_verify.py --base http://localhost:8090
# 4) 停止与清理
.\stop.bat 8090
.\reset-demo.bat 8090
```

部署后只读验收：

```powershell
.\.venvs\ds\Scripts\python.exe deploy\demo_verify.py --base https://<域名> --mode baseline
python deploy\make_qr.py --url "https://<域名>" --out 参赛材料\演示二维码.png
```

---

## 12. 遗留 / 注意事项

1. **本机 MySQL 当前状态**：18:39 只读检查看到 `pending_count=1`（种子期望 2）；其余基线 5/5/8/8 正常。本任务未写 MySQL；建议最终验收前重导 `sql/02_seed.sql`（或 `scripts\db_init.ps1`）复位，并用 `start-local.bat`/`run_backend.ps1` 走一遍本地 MySQL 模式（`db_init.ps1` 的写库路径本轮未实际执行，以免干扰并行验收；其 SQL 未改动、凭据已环境变量化、错误路径已测）。
2. **平台真实部署未在本机执行**：本机无 Docker / cloudflared / 云账号；Railway/Sealos/Zeabur/Render 步骤按官方流程编写，首次部署请按 `deploy/部署说明.md` §10 验收清单核对（`/`、`/api/stats`、`/api/ai/status`、登录、`/h2-console` 404、同源 `api.js`）。
3. **`DB_PASSWORD` 缺失不阻断启动**（仅 DB 请求失败）：这是 Spring Boot 对 datasource 占位符宽松解析 + Hikari 延迟初始化导致的；`APP_TOKEN_SECRET` 缺失会启动失败；脚本路径（`start-local`/`run_backend`）会先校验。文档已按实测写明，避免误导；如需「DB_PASSWORD 缺失即启动失败」可后续在 Java 侧加校验（本轮不改 Java 代码）。
4. **H2 只读现象**：仅本机 DSH 沙箱（`Files.isWritable` 对已有文件恒 false）出现；已由 `start-demo`/entrypoint/reset-demo 与文档覆盖；普通桌面系统无需特殊处理。
5. **`.sh` 脚本、Docker/cloudflared 真实运行**：见 §9，需在目标环境复核。
6. **最终二维码**：待公网地址确定后由 lead 用 `deploy/make_qr.py --url <URL>` 生成（脚本与验证已就绪）。
7. **8080/8090 端口**：测试结束已释放 8090/8097/8098；测试产生的 `data/`、日志、`__pycache__` 已清理（`target/`、`data/` 为 gitignore 产物）。交付时 `比赛版-AI原生代码创意编程/` 根下无 `data/`、无 `.env`、无 `demo-run.log`。
