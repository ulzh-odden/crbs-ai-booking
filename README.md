# 校园场地预约系统（CRBS）· 比赛版

> 青岛科技大学 2026 人工智能应用创新大赛 · AI 原生代码创意编程（校园服务与管理类）
> 基线：`实验十三-核心功能编码与联调`（原工程保持不动，全部比赛版改动仅在本目录）
> 定位：**保留原有 19 个接口与 8 个页面的行为不变**，新增 6 个 `/api/ai/*` 智能接口与「智能助手」页面；
> 同时补齐**评审可访问的演示环境**（H2 演示模式 / 单 jar 同源 / Docker / 云部署 / 临时隧道 / 二维码）。
> 原则：**无外部 API Key 时全部 AI 功能可用**（本地规则）；LLM 仅作可选增强，失败/超时/无 Key 自动降级。

> **评审访问（已上线）**：<https://crbs-demo-production-73362ff8.up.railway.app> ｜ 演示账号：`admin/123456`、`student01~05/123456` ｜ 二维码：`参赛材料/演示二维码.png`
> 说明：Railway 试用额度约至 2026-01 中旬，评审前请确认实例在线；本地可用 `start-demo.bat` 一键启动；数据在重新部署/重启时自动重置。

---

## 一、比赛版新增了什么

| 能力 | 说明 | 入口 |
| --- | --- | --- |
| 自然语言预约解析 | 「帮我约今天下午的自习室，2个人」→ 结构化条件 + 真实库内候选；**绝不自动提交**，须用户在页面二次确认后走原 `POST /api/reservations` | `POST /api/ai/parse-reservation` + 智能助手页 |
| 智能推荐 | 按日期/类型/人数/时段评分（可解释理由 + 高峰标签），推荐真实空闲格 | `POST /api/ai/recommend` |
| 冲突替代 | 预约冲突时给出同场地相邻空档、其他场地同时段/相邻时段替代 | `POST /api/ai/alternatives` + 详情页 |
| 规则问答 | 15 条本地 FAQ 检索（关键词 + 中文二元组），可选 LLM 增强；答案只写已实现事实并标出处 | `POST /api/ai/qa` |
| 高峰预测/提醒 | 基于库内真实预约统计（按星期几 + 时段），标注样本数，不伪造历史 | `GET /api/ai/peak` |
| 智能能力状态 | 当前是本地规则还是 LLM 增强 | `GET /api/ai/status` |
| 智能助手页面 | 解析/推荐/问答/高峰四区块 + 确认弹窗 + 冲突替代；所有 AI 文本转义渲染 | `ai-assistant.html`（导航「智能助手」） |
| 演示环境与部署 | H2 文件库演示模式、单 jar 同源 `/`、环境变量化、Docker/Railway/Render/Sealos/Zeabur、cloudflared 隧道、二维码 | 见 [`deploy/部署说明.md`](deploy/部署说明.md) |

**事实基线**：4 张表（`t_user/t_room/t_slot/t_reservation`）、19 个旧接口（API-01~API-19）、8 个旧页面 + 1 个智能助手页、6 个 AI 接口（AI-01~AI-06）；不新增数据库表/字段。

---

## 二、30 秒上手（推荐：零依赖演示模式）

**无需 MySQL、无需安装任何数据库、无需配置密钥**——前端静态资源已打进后端 jar，单端口同源访问。

```powershell
# Windows：双击或在终端运行（默认 8080；端口冲突可传 8090）
.\start-demo.bat
.\start-demo.bat 8090
```

```bash
# Linux / macOS / WSL / Git Bash（zip 解压后若无可执行位，用 bash start-demo.sh）
./start-demo.sh
./start-demo.sh 8090
# 或：bash start-demo.sh 8090
```

脚本会：① jar 不存在则 Maven 构建（`clean package -DskipTests`）；② 清空 `data\` 并在启动时按种子重建演示数据；③ 以 `demo` profile 启动 H2 文件库；④ 自动打开 `http://localhost:<端口>/`。

- 首页：`http://localhost:8080/`（或你指定的端口）｜智能助手：`http://localhost:8080/ai-assistant.html`
- 停止：`Ctrl+C`，或在另一窗口运行 `stop.bat [端口]`（Windows）/ `./stop.sh [端口]`
- 重置演示数据：`reset-demo.bat [端口]` / `./reset-demo.sh [端口]`（或直接重跑 `start-demo`；**每次启动自动重置**）
- 首次构建需要 JDK 17 + Maven 3.9+；**免构建运行**：直接 `java -jar booking-backend\target\booking-backend-1.0.0.jar --spring.profiles.active=demo --server.port=8090`（重复启动前请先删 `data\`，见 §八）。

> 演示模式边界：**单用户 / 有限并发**（H2 文件库单机 + 内存限流）；不要多人同时压测；演示视频按单用户流程录制。
> 每次启动数据重置为种子基线：**6 有效用户 / 5 开放场地 + 1 下线 / 8 时段 / 8 条有效预约 + 1 条逻辑删除**；注册/新增数据重启后丢失（需持久化请用下方 MySQL 或云数据库）。

---

## 三、演示账号（虚构测试数据，已脱敏）

全部用户/姓名/学号均为**虚构演示数据**（张三/李四…学号 `20260001`~`20260006`），无任何真实师生信息；库内保存 BCrypt 哈希，不存明文。

| 账号 | 角色 | 姓名（虚构） | 学号（虚构） |
| --- | --- | --- | --- |
| `admin` | 管理员 | 系统管理员 | — |
| `student01` | 学生 | 张三 | 20260001 |
| `student02` | 学生 | 李四 | 20260002 |
| `student03` | 学生 | 王五 | 20260003 |
| `student04` | 学生 | 赵六 | 20260004 |
| `student05` | 学生 | 孙七 | 20260005 |

- 统一**演示口令 `123456`**（公开演示口令，仅用于演示环境；登录页有演示账号快捷按钮；正式环境应接入学校统一认证并替换）。
- `student06`（周八）在种子中为停用 + 逻辑删除，用于验证异常口径。
- 演示账号状态与口令 FAQ 说明见 `booking-backend/src/main/resources/ai/faq.json`。

---

## 四、本地 MySQL 开发模式（保留原工程能力）

```powershell
# 1) 复制环境模板并填写本机 MySQL 口令与随机 token 密钥
copy .env.example .env      # 编辑 .env：DB_PASSWORD、APP_TOKEN_SECRET

# 2) 一键：初始化数据库（建表+种子，重置为 6/5/8/8 基线）→ 后端 8080（MySQL）→ 前端 8081
.\start-local.bat
```

```bash
cp .env.example .env        # 编辑 .env
./start-local.sh            # 需要 mysql 客户端；日志写 logs/，PID 写 .crbs-*.pid；./stop.sh 停止
```

也可分步执行（PowerShell）：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\db_init.ps1       # 读 .env，导入 sql/01_schema.sql + 02_seed.sql
powershell -ExecutionPolicy Bypass -File scripts\run_backend.ps1    # 读 .env，启动后端 8080（MySQL profile）
powershell -ExecutionPolicy Bypass -File scripts\serve_frontend.ps1 # 前端静态服务 8081（分离调试模式仍保留）
# 浏览器打开 http://localhost:8081/index.html
```

- **默认 profile = MySQL**（`application.yml`）：`DB_URL`（默认本机 `campus_booking`）、`DB_USERNAME`（默认 `root`）、`DB_PASSWORD`（**无默认值**；`start-local` / `run_backend.ps1` 会先校验并给出提示）、`APP_TOKEN_SECRET`（**无默认值，缺失时启动失败并提示 `Could not resolve placeholder 'APP_TOKEN_SECRET'`**）、`PORT`（默认 `8080`）、`AI_*`（可选）。全部读环境变量或 `.env`；**仓库内无任何真实口令/密钥**。
- 建表与种子脚本：`sql/01_schema.sql`（4 表 + 唯一索引 `uk_reservation_active_slot`）与 `sql/02_seed.sql`（相对当前日期 `CURDATE()`，任何时间执行都落在今天/明天窗口内）。
- 本地 MySQL 基线：**6 有效用户（+1 停用逻辑删除）/ 5 开放场地（+1 下线）/ 8 时段 / 8 条有效预约（+1 逻辑删除）**，即 `GET /api/stats` → `room_count=5, open_room_count=5, slot_count=8, reservation_count=8, pending_count=2`。
- 重置数据：重跑 `scripts\db_init.ps1`（或 `sql/02_seed.sql`）；演示模式则重跑 `start-demo`/`reset-demo`。

---

## 五、环境变量（全部敏感项环境变量化）

模板见 [`.env.example`](.env.example)（占位符，仅用于本地复制为 `.env`；`.env` 已 `.gitignore`）。

| 变量 | 默认 | 说明 |
| --- | --- | --- |
| `SPRING_PROFILES_ACTIVE` | 未设置 = MySQL 默认 profile | `demo` = H2 文件库（免 MySQL）；`mysql` = MySQL（显式写法） |
| `PORT` | `8080` | 服务端口（云平台自动注入；不要手工覆盖平台注入值） |
| `DEMO_DB_PATH` | `./data/crbs` | demo 模式 H2 文件路径；Docker 内 `/app/data/crbs` |
| `APP_TOKEN_SECRET` | MySQL：必填无默认；demo：`crbs-demo-only-secret-change-me` | 登录 token 签名密钥；公网部署请覆盖为随机长串（`openssl rand -hex 32`） |
| `APP_TOKEN_EXPIRE_HOURS` | `2` | token 有效期（小时） |
| `DB_URL` / `DB_USERNAME` / `DB_PASSWORD` | 本机 `campus_booking` / `root` / **无默认值（必填）** | MySQL 连接（本地或云数据库）；`start-local`/`run_backend` 会先校验；直接 `java -jar` 缺失时应用可启动但数据库请求失败（不会用空口令误连） |
| `AI_API_KEY` | 空 | 可选 LLM 增强；留空=纯本地规则，全部 AI 功能可用 |
| `AI_API_BASE` / `AI_MODEL` / `AI_TIMEOUT_MS` | `https://api.deepseek.com/v1` / `deepseek-chat` / `8000` | OpenAI 兼容端点 / 模型 / 超时（失败自动降级） |

> 云数据库切换：设 `SPRING_PROFILES_ACTIVE=mysql` + `DB_URL/DB_USERNAME/DB_PASSWORD` + `APP_TOKEN_SECRET`，并先导入 `sql/01_schema.sql` + `sql/02_seed.sql`；**无需改代码**。完整步骤（含导入命令、回退 H2）见 [`deploy/部署说明.md`](deploy/部署说明.md) §6。

---

## 六、演示与部署（评审访问）

完整操作手册见 **[`deploy/部署说明.md`](deploy/部署说明.md)**（推荐顺序、平台步骤、环境变量表、云数据库切换、cloudflared、二维码、保活/休眠、边界、安全、验收清单、FAQ）。要点：

| 场景 | 做法 | 备注 |
| --- | --- | --- |
| 录屏 / 答辩现场 / 断网兜底 | `start-demo.bat`（H2 单 jar） | 最稳，3–5 秒启动 |
| 评审期公网访问（推荐） | 推 GitHub → **Railway** 连接仓库自动构 `Dockerfile` → 配 `APP_TOKEN_SECRET` → 生成域名 | 不休眠；试用额度/暂停以控制台为准 |
| 备选平台 | **Sealos / Zeabur**（GitHub → Dockerfile）；**Render**（`render.yaml`） | Render 免费实例 15 分钟休眠，冷启动 30–90s |
| 本机临时公网 | `deploy\cloudflared-quick-tunnel.ps1 -Port 8080` | 免账号；URL 随机且随窗口关闭失效 |
| 二维码 | `python deploy\make_qr.py --url "https://<域名>" --out 参赛材料\演示二维码.png` | 纯标准库实现；URL 变化需重新生成 |
| 云数据库（持久化） | `SPRING_PROFILES_ACTIVE=mysql` + `DB_*` + 导入 `sql/01+02` | 不再每次启动重置 |
| 容器自建 | `docker build -t crbs-demo .` → `docker run -p 8080:8080 crbs-demo` | 默认 demo profile；`/app/data` 可挂卷 |

- **保活/休眠**：Railway 不休眠（注意额度）；Render 免费约 15 分钟无访问休眠，评审前预热 + 每 10–14 分钟 ping `/api/stats` 保活；cloudflared 依赖本机在线；Sealos/Zeabur 以控制台策略为准。
- **安全**：仓库无真实口令/密钥；`.env` 不入 git、`.dockerignore` 排除 `.env`；不暴露 H2 console/actuator；错误响应不返回堆栈；演示账号口令公开仅用于演示；公网走 HTTPS。

---

## 七、验证与测试

| 脚本 | 内容 | 说明 |
| --- | --- | --- |
| `deploy/demo_verify.py` | 演示环境端到端验证：静态首页/资源（同源）、种子基线、旧接口主链路（登录/场地/矩阵/预约/审批/拒绝/取消/统计/注册）、**10 并发仅 1 条入库**、H2 console/actuator 404、错误不泄堆栈 | 默认 `--base http://localhost:8090`；`--mode baseline` 只读检查种子基线（部署后验收用） |
| `booking-backend/scripts/smoke_test.py` | 19 接口 + 38 条失败用例共 64 条冒烟 | 默认 `http://localhost:8080`；H2 演示 64/64 通过 |
| `booking-backend/docs/ai-api-smoke.md` | 6 个 AI 接口逐条实测（本地规则/歧义/超窗/限流/降级/越权） | 由 AI 接口实现与自测记录提供 |
| `booking-frontend/scripts/verify.mjs` | Node+jsdom 页面验证（8 旧页 + 智能助手页） | 需 8080 后端 + 8081 前端；`booking-frontend/docs/ai-integration-check.md` 记录 |
| `tests/` | 比赛版 AI 测试用例与执行 | 见 `tests/README.md` |
| `scripts/api_test.py` / `scripts/verify_exception_paths.py` | 实验十三独立验收/异常路径脚本（保留） | 读 `.env` 中 `DB_PASSWORD`，不再硬编码 |

**本次实测（H2 demo profile，8090 端口，2026-12-15）**：
- 旧接口冒烟 **64/64 通过**；`deploy/demo_verify.py` **76/76 通过**；
- 10 并发同时抢同一空闲时段：**1 成功 + 9 条 1004 业务冲突**，H2 唯一索引 `uk_reservation_active_slot` 生效，落库有效占用仅 1 条；取消/拒绝释放（`occupancy_marker=NULL`）后同格可再次预约；
- 静态 `/`、`/ai-assistant.html`、`/js/*`、`/css/*` 同源可访问；`js/api.js` 默认同源 `location.origin`；
- AI 6 接口在 H2 下均 `code=0`（无 Key 时 `mode=local`、`llm_enabled=false`）；
- 详细证据、命令与日志摘要见 **[`deploy/demo-test.md`](deploy/demo-test.md)**。

本地复跑：

```powershell
# 先启动演示（8090 避免与本地 8080 冲突）
.\start-demo.bat 8090 --no-browser
# 另一个终端：
.\.venvs\ds\Scripts\python.exe deploy\demo_verify.py --base http://localhost:8090
```

---

## 八、目录结构

```
比赛版-AI原生代码创意编程/
├─ booking-backend/                  # Spring Boot 2.7.18 后端（Java 17 + MyBatis-Plus 3.5.5）
│  ├─ src/main/java/com/campus/booking/
│  │  ├─ {common,entity,mapper,dto,service,controller}/   # 原 19 接口实现（行为不变）
│  │  └─ ai/                        # 新增：/api/ai/* 本地规则 + 可选 LLM 降级
│  ├─ src/main/resources/
│  │  ├─ application.yml            # 默认 MySQL profile（全环境变量化）
│  │  ├─ application-demo.yml       # demo profile：H2 文件库 + spring.sql.init 自动重置
│  │  ├─ db/h2/{schema,data}.sql    # H2 建表与种子（与 sql/01+02 同构）
│  │  └─ ai/faq.json                # 规则问答 FAQ 15 条
│  └─ target/booking-backend-1.0.0.jar   # 构建产物（含前端静态资源，单 jar）
├─ booking-frontend/                 # 原 8 页 + 智能助手页（ai-assistant.html、js/ai.js、css/ai.css）
├─ sql/                              # MySQL 建表 01_schema.sql + 种子 02_seed.sql
├─ deploy/                           # 部署手册、Docker entrypoint、验证脚本、二维码、隧道脚本、demo-test.md
├─ scripts/                          # db_init / run_backend / serve_frontend / 旧验收脚本（均已去硬编码口令）
├─ tests/                            # 比赛版 AI 测试用例（tests/README.md）
├─ specs/                            # 《AI 智能功能与演示环境实现约定》等规格
├─ docs/                             # 原实验十三文档（接口契约/缺陷/测试报告等；已清理旧口令）
├─ 参赛材料/                         # 参赛文档、截图与演示材料（由 lead 统一整理）
├─ Dockerfile / .dockerignore        # 演示镜像（多阶段、非 root、demo 默认）
├─ render.yaml                       # Render Blueprint（备选平台）
├─ start-demo.bat / .sh              # H2 演示一键启动（免 MySQL）
├─ start-local.bat / .sh             # 本地 MySQL 模式（db_init + 后端 8080 + 前端 8081）
├─ stop.bat / .sh                    # 按端口停止服务
├─ reset-demo.bat / .sh              # 停止 demo 并删除 data/（重置演示数据）
├─ .env.example                      # 环境变量模板（占位符；复制为 .env 使用）
└─ README.md                         # 本文件
```

---

## 九、文档索引

| 文档 | 内容 |
| --- | --- |
| [`specs/AI智能功能与演示环境实现约定.md`](specs/AI智能功能与演示环境实现约定.md) | 比赛版 AI 接口字段/规则/降级/演示环境/安全/分工（契约 V1） |
| [`deploy/部署说明.md`](deploy/部署说明.md) | 部署手册：Railway / Sealos / Zeabur / Render / cloudflared / 二维码 / 云数据库 / 保活 / 安全 / 验收 / FAQ |
| [`deploy/demo-test.md`](deploy/demo-test.md) | 演示环境实测记录（构建、H2 建表种子、旧接口、静态首页、并发唯一索引、AI、环境变量、安全） |
| [`booking-backend/docs/ai-api-smoke.md`](booking-backend/docs/ai-api-smoke.md) | 6 个 AI 接口逐条实测记录 |
| [`booking-frontend/docs/ai-integration-check.md`](booking-frontend/docs/ai-integration-check.md) | 前端智能助手页联调记录 |
| [`docs/01_接口契约表.md`](docs/01_接口契约表.md) | 原 19 接口契约（终版 V1.0；配置段已改为环境变量说明） |
| [`docs/04_接口测试报告.md`](docs/04_接口测试报告.md) / [`docs/06_并发与性能测试.md`](docs/06_并发与性能测试.md) | 原接口测试与并发/性能记录 |
| [`tests/README.md`](tests/README.md) | 比赛版测试说明与运行方式（含环境变量要求） |
| 参赛材料（`参赛材料/`） | 设计文档、测试报告、演示视频脚本、演示二维码等（最终由 lead 汇总） |

---

## 十、常见问题

| 现象 | 原因 / 处理 |
| --- | --- |
| 启动报 `Could not resolve placeholder 'APP_TOKEN_SECRET'` | 默认 MySQL profile 下 `APP_TOKEN_SECRET` 无默认值、必填（缺失即启动失败）；复制 `.env.example` 为 `.env` 填写，或改用 `start-demo`（demo profile 不需要） |
| 启动成功但接口返回 500 / 日志 `Access denied` | `DB_PASSWORD` 未设置或错误（`DB_PASSWORD` 无默认值）；请配置 `.env` 或用 `start-local`/`run_backend.ps1`（会先校验并提示），也可改用 `start-demo`。`DB_URL` 连接不上（MySQL 未启动/地址错）同理 |
| `start-demo` 报 8080 被占用 | 换端口：`start-demo.bat 8090`（或先 `stop.bat`） |
| 直接 `java -jar ... --spring.profiles.active=demo` 重启失败 `The database is read only [90097]` | H2 打开已存在数据文件被判只读：**先删 `data\`** 再启动（`start-demo.bat`/Docker entrypoint 已自动处理；这是本机 DSH 沙箱 `Files.isWritable()` 对已有文件返回 false 的已知现象，普通桌面系统不会出现；详见 `deploy/demo-test.md`） |
| 页面能打开但接口失败 | 单 jar 同源部署应使用 `location.origin`（`js/api.js` 已实现）；8081 分离调试才请求 8080 |
| 登录后提示未登录/过期 | token 默认 2 小时；重新登录；修改 `APP_TOKEN_SECRET` 会使旧 token 失效 |
| 重启后数据回到种子 | demo 模式设计行为；需持久化切 MySQL（`SPRING_PROFILES_ACTIVE=mysql` + `DB_*`） |
| `mvn` 构建报无法写 `~/.m2` | 本机沙箱环境用 `-s <工作区>\.mvn-settings.xml`（`start-demo` 自动检测）；普通机器无需 |
| 演示账号/口令 | 见 §三（虚构演示数据；公开演示口令 `123456`） |

---

## 十一、已知限制

1. **演示模式定位**：H2 文件库单机 + 内存限流 + 每次启动重置，仅适合单用户/有限并发的评审演示；不建议作为生产部署，不存放真实数据。
2. **AI 能力**：无 `AI_API_KEY` 时为本地规则（`mode=local`），全部功能可用但语义理解为规则覆盖范围；配置 Key 后 `parse/qa` 走 LLM，失败/超时/输出非法自动降级并标 `degraded=true`；`recommend/alternatives/peak` 始终本地计算以保证数据真实可解释。
3. **注册流程**为原型占位（SRS 规定复用学校统一认证；真实环境应接入统一认证后移除该接口）。
4. **演示数据每次启动重置**：注册账号、新增场地、预约记录不跨重启；需持久化请切 MySQL/云数据库。
5. **`.sh` 脚本**（Linux/macOS）已按 `bash` 编写并通过语法审阅；本机 Windows 沙箱禁止 Git Bash 创建 signal pipe，未在本机实际执行（Windows 原生请用 `.bat`，已实测）。
6. 视觉/布局验证：本机沙箱无法启动 headless 浏览器（页面验证用 Node+jsdom，不执行布局），视觉观感需在真实浏览器人工过一遍；截图/录屏见 `参赛材料/`。
7. 平台配额/休眠/计费以各平台控制台当前策略为准（`deploy/部署说明.md` 已给出保活与兜底方案）。

> 原实验十三的 64 条后端冒烟、52 条独立验收、98 项页面验证与 JMeter 并发结论见 `docs/`；比赛版新增能力的实测见 `deploy/demo-test.md`、`booking-backend/docs/ai-api-smoke.md`、`booking-frontend/docs/ai-integration-check.md`。
