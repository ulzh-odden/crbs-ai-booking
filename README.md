# 实验十三 · 核心功能编码与前后端联调（Vibe Coding 编码 · 下）

校园自习室/场地分时段预约系统（CRBS）的 SpringBoot 后端 + 前端联调工程。
课程：Web 高级开发 ｜ 实验：实验十三 ｜ 完成时间：2026-12

本工程在《实验四 原型与前端编码》的 8 个静态页面基础上：
1. 按《实验十三 接口契约表 V1.0》实现 19 个 MVP 接口（Spring Boot 2.7.18 + MyBatis-Plus 3.5.5）；
2. 把前端 `localStorage + mock` 数据层整体替换为真实 HTTP 接口（页面渲染逻辑未改动）；
3. 四轮独立测试（后端 64 条 / 独立验收 52 条 / 页面 98 条 / JMeter 1210 样本，全部通过）；
4. 沉淀 10 条五要素联调缺陷记录与 8 段 Vibe Coding 对话记录。

---

## 一、目录结构

```
实验十三-核心功能编码与联调/
├─ booking-backend/          # SpringBoot 后端（38 个 Java 文件）
│  ├─ src/main/java/com/campus/booking/{common,entity,mapper,service,dto,controller}
│  ├─ src/main/resources/application.yml
│  ├─ scripts/smoke_test.py  # 64 条后端冒烟脚本
│  ├─ docs/api-smoke.md      # 19 接口 + 38 条失败用例实测记录
│  └─ README.md              # 后端构建/启动/排错
├─ booking-frontend/         # 实验四 8 页 + 本次联调改造（js/api.js、Promise 版 store.js）
│  ├─ scripts/verify.mjs     # Node+jsdom 页面验证脚本（97 项）
│  └─ docs/integration-check.md
├─ sql/                      # 01_schema.sql（实验三最终 DDL）+ 02_seed.sql（真实 BCrypt 种子）
├─ scripts/                  # db_init / run_backend / serve_frontend / api_test / make_* / package
├─ docs/                     # 契约表、缺陷记录、对话记录、接口测试报告、报告插图
├─ 实验十三-核心功能编码与联调-实验报告.docx
└─ 实验十三-核心功能编码与联调.zip   # 提交用代码包（scripts/package.ps1 生成）
```

## 二、环境要求

| 项 | 要求 |
| --- | --- |
| JDK | 17（本机 `JAVA_HOME=E:\20970`） |
| Maven | 3.9+（本机 `F:\apache-maven-3.9.16`，已在 PATH） |
| MySQL | 8.0（本机 localhost:3306，账号 `root` / `070323lzhgd`） |
| Python | 工作区 `.venvs\ds\Scripts\python.exe`（测试脚本与静态服务器） |
| Node | 20+（仅前端验证脚本需要，`npm i jsdom`） |

> Maven 本地仓库必须指向工作区（当前会话沙箱只允许写工作区，默认 `~/.m2` 会 `AccessDeniedException`）：
> 统一使用工作区根目录的 `.mvn-settings.xml`，所有脚本已内置该参数。

## 三、快速开始（PowerShell）

```powershell
# 1) 初始化数据库：建表 + 种子数据（会重建 campus_booking）
powershell -ExecutionPolicy Bypass -File scripts\db_init.ps1

# 2) 启动后端（8080）
powershell -ExecutionPolicy Bypass -File scripts\run_backend.ps1

# 3) 启动前端静态服务器（8081）
powershell -ExecutionPolicy Bypass -File scripts\serve_frontend.ps1

# 4) 浏览器打开 http://localhost:8081/index.html
```

### 测试账号（口令统一 `123456`，库内为真实 BCrypt 哈希）

| 账号 | 角色 | 姓名 |
| --- | --- | --- |
| `admin` | 管理员 | 系统管理员 |
| `student01` | 学生 | 张三 |
| `student02` | 学生 | 李四 |
| `student03` | 学生 | 王五 |
| `student04` | 学生 | 赵六 |
| `student05` | 学生 | 孙七 |

## 四、测试与验证

```powershell
# 后端冒烟：64 条（19 接口 + 38 条失败路径）
.\.venvs\ds\Scripts\python.exe booking-backend\scripts\smoke_test.py

# 独立验收：48 条（不同脚本、独立清理口径）
.\.venvs\ds\Scripts\python.exe scripts\api_test.py

# 前端页面验证：97 项（Node+jsdom 执行真实页面脚本 + 真实 8080 接口）
cd booking-frontend\scripts
npm install        # 首次需要 jsdom
node verify.mjs    # 需 8080 后端 + 8081 前端已启动
```

实测结果（2026-12-10，含外部代码审查修复后回归）：后端 64/64、独立验收 52/52、页面 98/98；JMeter 10 并发 1 成功 9 拦截、20 并发 1200 样本 0 错误（P95=5ms）。

## 五、接口与文档索引

| 文档 | 内容 |
| --- | --- |
| [`docs/01_接口契约表.md`](docs/01_接口契约表.md) | 19 个接口、统一响应、错误码、业务规则（终版 V1.0，联调期 0 变更） |
| [`docs/02_联调缺陷记录.md`](docs/02_联调缺陷记录.md) | 10 条缺陷五要素记录 + 1 条"疑似缺陷"排查结论 |
| [`docs/03_AI对话记录.md`](docs/03_AI对话记录.md) | 8 段对话（含 4 段修正型）与 5 个提示词模板 |
| [`docs/04_接口测试报告.md`](docs/04_接口测试报告.md) | 112 条接口用例汇总 + 独立验收逐条明细 |
| [`booking-backend/docs/api-smoke.md`](booking-backend/docs/api-smoke.md) | 后端 19 接口逐条实测（含 curl -i 原文） |
| [`booking-frontend/docs/integration-check.md`](booking-frontend/docs/integration-check.md) | 8 页逐页检查 + 两条主流程 + 前端缺陷记录 |

## 六、常见问题（排错）

| 现象 | 原因 / 处理 |
| --- | --- |
| `mvn` 报 `AccessDeniedException: ...\.m2\repository\...` | 没带工作区 settings；改用 `-s .mvn-settings.xml`（脚本已内置） |
| `mysql SOURCE` 报 `Failed to open file` | 中文路径问题；`db_init.ps1` 已先复制 SQL 到 `.tmp` 的 ASCII 路径再执行 |
| 页面接口全部 `fetch failed` | 后端 8080 没起；先 `curl http://localhost:8080/api/slots` 确认，再跑联调 |
| `CORS` 报错 | 前端必须用 8081（或 5500）访问；后端已放行这两个源与 `Authorization` 头 |
| 演示数据状态不对 | 重跑 `sql/02_seed.sql` 还原种子基线（2 条待审批 / 3 已通过 / 1 拒绝 / 2 取消） |
| `mvn package` 通过但启动 404 | 后端端口被占用或路径拼错（注意 `/api/reservations/mine`、`/api/rooms/{id}/matrix`） |

## 七、数据基线（答辩演示用）

种子数据（`sql/02_seed.sql`，日期用 CURDATE()/CURDATE()+1 相对生成）：

- 用户 6 个（`admin` + `student01`~`student05`），另有 1 个停用+逻辑删除账号 `student06`；
- 场地 5 个开放（id=1~5）+ 1 个已下线（id=6，逻辑删除）；
- 时段 8 个（08:00–12:00、13:00–17:00 各 4 格，固定 1 小时）；
- 预约 8 条有效：PENDING 2、APPROVED 3、REJECTED 1、CANCELLED 2；另有 1 条逻辑删除演示记录。

## 八、已知限制

1. 视觉/布局验证：本机沙箱无法启动 headless 浏览器（mojo 命名管道被禁），页面验证用 Node+jsdom（不执行布局），
   视觉观感需在真实浏览器人工过一遍；
2. 注册流程为原型占位（SRS 规定复用学校统一认证，真实环境应对接统一认证后删除该接口）；
3. 截图/录屏需在真实浏览器补充（清单见实验报告附录 C）。

> 5000 系统异常与「账号已停用」两条异常路径已补充真实构造验证（见 docs/05），不再是遗留项。
