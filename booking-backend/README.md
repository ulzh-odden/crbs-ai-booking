# booking-backend · CRBS 后端（比赛版：19 个既有接口 + 6 个 AI 智能接口 + H2 演示模式）

校园自习室/场地分时段预约系统（CRBS）的 Spring Boot 后端，实现
[`docs/01_接口契约表.md`](../docs/01_接口契约表.md)（终版 V1.0）中的 **19 个 MVP 接口**，
以及比赛版新增的 `/api/ai/*` 智能接口（自然语言预约解析、推荐、冲突替代、规则问答、高峰预测）。
既支持本地 MySQL（默认 profile），也支持 H2 文件库演示模式（`demo` profile，单 jar 同源部署）。

- 技术栈：**Spring Boot 2.7.18**（web / jdbc / validation）+ **MyBatis-Plus 3.5.5**
  + **MySQL 8.0**（`com.mysql:mysql-connector-j:8.0.33`）/ **H2 2.1.214**（demo）+ **jBCrypt 0.4**，JDK **17**
- 统一响应：`{"code":0,"msg":"操作成功","data":…}`，错误码 `0/1001/1002/1003/1004/5000`（契约 §0.1）
- 认证：HMAC-SHA256 无状态 token（`user_id.expire.signature`，8 小时），
  `Authorization: Bearer <token>`，由 `LoginInterceptor` 统一校验
- 命名与格式：JSON 全局 **snake_case**；`DATETIME → yyyy-MM-dd HH:mm:ss`、`TIME → HH:mm:ss`、`DATE → yyyy-MM-dd`

---

## 一、目录结构

```
booking-backend/
├─ pom.xml                          # Maven 工程（Spring Boot 2.7.18 父 POM）
├─ README.md                        # 本文件：构建 / 启动 / 账号 / 排错
├─ docs/
│  ├─ api-smoke.md                  # 19 个接口 + 38 条业务失败用例的实测记录
│  └─ smoke-raw.json                # 冒烟测试原始响应（实测证据）
├─ scripts/
│  └─ smoke_test.py                 # 接口冒烟脚本（仅标准库，后端启动后运行）
└─ src/main/
   ├─ java/com/campus/booking/
   │  ├─ BookingApplication.java    # 启动类（@MapperScan 扫描 mapper 包）
   │  ├─ common/                    # Result / ResultCode / BizException / GlobalExceptionHandler
   │  │                             # JwtUtil / LoginInterceptor / WebMvcConfig / UserContext / JacksonConfig
   │  ├─ entity/                    # User / Room / Slot / Reservation（@TableName + @TableLogic）
   │  ├─ mapper/                    # 4 个 Mapper（BaseMapper + 连表/统计自定义 SQL）
   │  ├─ dto/                       # 请求 DTO + 响应 VO（LoginVO/ReservationVO/MatrixItemVO/StatsVO）
   │  ├─ service/                   # UserService / RoomService / SlotService / ReservationService / StatsService
   │  └─ controller/                # Auth / Room / Slot / Reservation / User / Stats（19 个接口）
   └─ resources/
      ├─ application.yml           # 端口/数据源/token 密钥/AI 配置（全部环境变量化）
      ├─ application-demo.yml      # demo profile：H2 文件库 + spring.sql.init 自动重置种子
      ├─ db/h2/{schema,data}.sql   # H2 建表与种子（与 sql/01+02 同构）
      └─ ai/faq.json               # 规则问答 15 条 FAQ（本地事实来源）
```

分层职责：**Controller** 只做 HTTP 映射、参数校验（`@Valid`）与角色守卫；
**Service** 承载业务规则与事务（含契约 §3 的校验顺序与提示文案）；
**Mapper** 只做数据访问，SQL 全部在 `mapper/` 内（自定义 SQL 显式写 `deleted = 0`）。

---

## 二、前置条件

| 项 | 要求 |
| --- | --- |
| JDK | 17（本机 `JAVA_HOME=E:\20970`） |
| Maven | 3.9.x（已在 PATH） |
| MySQL | 8.0，`localhost:3306`（**仅默认 MySQL profile 需要**；demo profile 用 H2 文件库，无需 MySQL） |
| 数据库 | `campus_booking` 已用 `../sql/01_schema.sql` + `../sql/02_seed.sql` 初始化；或用 `demo` profile 自动建 H2 库 |
| 环境变量 | 默认 profile 需 `DB_PASSWORD`、`APP_TOKEN_SECRET`（`APP_TOKEN_SECRET` 缺失启动失败并提示；`DB_PASSWORD` 无默认值，`run_backend.ps1`/`start-local` 会先校验提示；模板 `../.env.example`）；**本仓库不保存任何真实口令/密钥** |

> **比赛版两种启动方式**（任选其一）：
> - **演示模式（推荐评审/无 MySQL 环境）**：`java -jar target\booking-backend-1.0.0.jar --spring.profiles.active=demo --server.port=8090`
>   → H2 文件库（`./data/crbs`）+ 启动时自动重建种子 + 单端口同源访问 `/`（前端静态资源已打进 jar）。
>   每次启动需先清空 `./data`（`start-demo.bat` 已自动处理；原因见 `../deploy/demo-test.md`）。
> - **本地 MySQL 模式**：复制 `.env.example` 为 `.env` 并填写 `DB_PASSWORD`/`APP_TOKEN_SECRET`，运行 `../start-local.bat`（或 `scripts/run_backend.ps1`）。
> 详细部署（Railway/Render/Sealos/Zeabur/cloudflared）见 [`../deploy/部署说明.md`](../deploy/部署说明.md)。

> 首次构建需要联网下载依赖。**必须**使用工作区内的 Maven 设置
> （本地仓库指向工作区 `.m2repo`，否则默认 `~/.m2` 在沙箱下无写权限）：

```powershell
$ws = "C:\Users\20970\Documents\deepseek-harness\default-workspace"
mvn -B -s "$ws\.mvn-settings.xml" -f "$ws\比赛版-AI原生代码创意编程\booking-backend\pom.xml" clean package -DskipTests
```

---

## 三、构建与启动

### 3.1 打包

```powershell
cd 比赛版-AI原生代码创意编程\booking-backend
mvn -B -s C:\Users\20970\Documents\deepseek-harness\default-workspace\.mvn-settings.xml clean package -DskipTests
```

产物：`target/booking-backend-1.0.0.jar`（Spring Boot 可执行 jar，约 29MB；**已内含前端静态资源** `BOOT-INF/classes/static/`）。

### 3.2 启动（任选其一）

```powershell
# 方式 A：直接运行 jar（默认 MySQL profile；需已配置 DB_PASSWORD / APP_TOKEN_SECRET）
java -jar target\booking-backend-1.0.0.jar

# 方式 B：Maven 插件
mvn -s C:\Users\20970\Documents\deepseek-harness\default-workspace\.mvn-settings.xml spring-boot:run

# 方式 C：H2 演示模式（无需 MySQL / 无需环境变量；单端口同源访问 / 与 /api/**）
java -jar target\booking-backend-1.0.0.jar --spring.profiles.active=demo --server.port=8090
```

看到 `Tomcat started on port(s): ...` 与 `Started BookingApplication` 即启动成功。

### 3.3 验证

```powershell
# 匿名接口，能返回 code=0 即表示后端 + 数据库都通了
curl.exe http://localhost:8080/api/stats
# {"code":0,"msg":"操作成功","data":{"room_count":5,"open_room_count":5,"slot_count":8,"reservation_count":8,"pending_count":2}}
```

---

## 四、端口与前端联调

| 项 | 值 |
| --- | --- |
| 后端 | `http://localhost:8080`（context path 为空，接口均以 `/api/` 开头） |
| 前端 | `http://localhost:8081`（静态服务器）或 Live Server `http://localhost:5500` |
| CORS | 已放行 `localhost:8081` / `127.0.0.1:8081` / `localhost:5500` / `127.0.0.1:5500`；方法 `GET/POST/PUT/DELETE/OPTIONS`；允许 `Authorization`、`Content-Type` 请求头 |
| 预检 | `OPTIONS` 请求在拦截器中直接放行，带 `authorization` 头的预检实测返回 200 |

前端请求头约定：

```http
Content-Type: application/json; charset=UTF-8
Authorization: Bearer <token>
```

> 仅判 `code`：`code===0` 视为成功；`1002` 清登录态并跳登录页；其余把 `msg` 直接 toast。
> 具体见 `docs/api-smoke.md` 第 4 节的实际 HTTP 输出。

---

## 五、测试账号（口令统一 `123456`，库内为真实 BCrypt 哈希）

| 账号 | 角色 | 姓名 | 学号 |
| --- | --- | --- | --- |
| `admin` | ADMIN | 系统管理员 | — |
| `student01` | STUDENT | 张三 | 20260001 |
| `student02` | STUDENT | 李四 | 20260002 |
| `student03` | STUDENT | 王五 | 20260003 |
| `student04` | STUDENT | 赵六 | 20260004 |
| `student05` | STUDENT | 孙七 | 20260005 |

（`student06` 在种子数据中为停用 + 逻辑删除，用于验证异常口径。）

---

## 六、19 个接口清单

| 编号 | 方法 | 路径 | 权限 | 说明 |
| --- | --- | --- | --- | --- |
| API-01 | POST | `/api/auth/login` | 匿名 | 登录 → `{token,user}` |
| API-02 | POST | `/api/auth/register` | 匿名 | 注册（role 固定 STUDENT） |
| API-03 | GET | `/api/auth/me` | 登录 | 当前用户 |
| API-04 | POST | `/api/auth/logout` | 登录 | 退出（语义占位） |
| API-05 | GET | `/api/rooms` | 匿名 | 场地列表（`include_deleted` 仅 ADMIN 生效） |
| API-06 | GET | `/api/rooms/{id}` | 匿名 | 场地详情 |
| API-07 | POST | `/api/rooms` | ADMIN | 新增场地 |
| API-08 | PUT | `/api/rooms/{id}` | ADMIN | 编辑场地 |
| API-09 | DELETE | `/api/rooms/{id}` | ADMIN | 下线场地（逻辑删除） |
| API-10 | GET | `/api/slots` | 匿名 | 时段字典 |
| API-11 | GET | `/api/rooms/{roomId}/matrix?date=` | 登录 | 时段矩阵（free/taken/mine/expired） |
| API-12 | POST | `/api/reservations` | STUDENT | 提交预约（唯一索引兜底冲突） |
| API-13 | GET | `/api/reservations/mine` | 登录 | 我的预约 |
| API-14 | GET | `/api/reservations?status=` | ADMIN | 全部预约（审批列表） |
| API-15 | POST | `/api/reservations/{id}/cancel` | 本人或 ADMIN | 取消 / 强制取消 |
| API-16 | POST | `/api/reservations/{id}/approve` | ADMIN | 审批通过 |
| API-17 | POST | `/api/reservations/{id}/reject` | ADMIN | 审批拒绝 |
| API-18 | GET | `/api/users` | ADMIN | 用户列表 |
| API-19 | GET | `/api/stats` | 匿名 | 首屏统计 |

逐条实测结果（请求/响应/code/msg/实际 HTTP 输出）见 **[docs/api-smoke.md](docs/api-smoke.md)**：
**64 条用例全部通过**，其中业务失败用例 38 条（远超验收要求的 8 条）。

---

## 七、关键实现点（讲解/答辩用）

1. **统一响应 + 全局异常**：`Result<T>` 三字段；`GlobalExceptionHandler` 把
   `BizException`、`@Valid` 校验异常、类型不匹配、缺参、唯一键冲突、未知异常
   统一转成 `{code,msg,data}`，并按契约 §0.1 映射 HTTP 状态（1002→401、1003→403、1001/1004→200、5000→500）。
2. **无状态 token**：`JwtUtil` 用 HMAC-SHA256 对 `userId.expire` 签名，格式 `userId.expire.signature`；
   不存库、8 小时过期；`LoginInterceptor` 解析并校验签名/有效期，写入 `UserContext`
   （ThreadLocal，请求结束 `afterCompletion` 清理），业务层用 `UserContext.requireUser()/requireAdmin()` 取当前用户。
3. **BCrypt 口令**：登录用 `BCrypt.checkpw` 校验库内真实哈希；注册用 `BCrypt.hashpw(..., gensalt(10))`，
   任何接口都不返回 `password_hash`（`@JsonIgnore`）。
4. **逻辑删除**：MyBatis-Plus 全局 `logic-delete-field: deleted`，`@TableLogic` 标注在实体字段上，
   默认查询自动加 `deleted = 0`；`DELETE /api/rooms/{id}` 实际是 `UPDATE ... SET deleted=1`。
   场地管理页需要看历史记录时，`RoomMapper` 用自定义 SQL 显式绕过逻辑删除（`selectAllIncludingDeleted`）。
5. **预约冲突兜底**：Service 先做业务预检（同场地+日期+时段已有 `occupancy_marker=1` → 1004），
   插入时捕获 `DuplicateKeyException` 转同一文案——真正的并发防线是数据库唯一索引
   `uk_reservation_active_slot (room_id, slot_date, slot_id, occupancy_marker)`
   （拒绝/取消把 `occupancy_marker` 置 NULL 即释放时段，不会再冲突）。
6. **日期时间格式**：`JacksonConfig` 注册 `LocalDateTime/LocalTime/LocalDate` 的序列化/反序列化器，
   配合 `spring.jackson.property-naming-strategy: SNAKE_CASE`，做到字段名与时间格式完全对齐数据字典。
7. **列表增强字段**：`ReservationMapper` 用连表 SQL 一次性返回
   `room_name / room_location / slot_start_time / slot_end_time / user_real_name / user_student_no`，
   前端无需按 id 再查三次表（契约 §2.4）。
8. **CORS**：`WebMvcConfig#addCorsMappings` 放行前端 8081/5500，允许 `Authorization` 头；
   `LoginInterceptor` 对 `OPTIONS` 预检直接放行，避免带 token 的跨域请求被拦。

---

## 八、接口冒烟测试（可复现）

后端启动后执行（脚本只依赖 Python 标准库）：

```powershell
$ws = "C:\Users\20970\Documents\deepseek-harness\default-workspace"
& "$ws\.venvs\ds\Scripts\python.exe" "$ws\比赛版-AI原生代码创意编程\booking-backend\scripts\smoke_test.py"
```

- 脚本会顺序调用 19 个接口 + 38 条业务失败用例，输出 PASS/FAIL 并写 `docs/smoke-raw.json`；
- 脚本默认请求 `http://localhost:8080`；对 8090 上的 demo 实例验证时，可复制脚本到 `.tmp` 改 `BASE`/`OUT_FILE` 后运行（演示库可随意写，重启即重置）；
- 比赛版在 H2 demo 模式（8090）实测 64/64 通过；新增的 6 个 AI 接口与验证见 [`../deploy/demo-test.md`](../deploy/demo-test.md) 与 `docs/ai-api-smoke.md`；
- 脚本会**产生测试数据**（3 条预约、2 个场地、1 个注册用户），跑完请用下面的 SQL 清理（保持种子数据原样）：

```sql
DELETE FROM t_reservation WHERE id IN (10, 11, 12);   -- 脚本输出的 test_data 里有实际 id
DELETE FROM t_user       WHERE username = 'student09';
DELETE FROM t_room       WHERE id IN (7, 8);
```

清理后 `t_reservation`（未删除）应为 8 条、`t_room`（未删除）5 条、`t_user`（未删除）6 条，
`GET /api/stats` 应回到 `room_count=5, slot_count=8, reservation_count=8, pending_count=2`。

---

## 九、常见问题（联调排错）

| 现象 | 原因 / 处理 |
| --- | --- |
| 构建报 `AccessDenied` / 无法写 `~/.m2` | 沙箱环境必须带 `-s <工作区>/.mvn-settings.xml`（本地仓库在工作区 `.m2repo`） |
| 启动报 `Could not resolve placeholder 'APP_TOKEN_SECRET'` | 默认 MySQL profile 下 `APP_TOKEN_SECRET` 无默认值、必填，缺失即启动失败；复制 `../.env.example` 为 `../.env` 填写，或改用 demo profile |
| 启动成功但接口 500 / 日志 `Access denied` | `DB_PASSWORD` 未设置或错误（无默认值）；配置 `../.env` 或用 `scripts/run_backend.ps1`（会先校验提示）；或改用 demo profile |
| 启动报 `Communications link failure` | MySQL 未启动，或 `.env` 里的 `DB_URL`/账号/口令与本机不一致 |
| `The database is read only [90097]`（demo 重复启动） | H2 打开已存在文件被判定只读：受限沙箱下 `Files.isWritable()` 对已有文件为 false；删 `data\` 后重启（`start-demo.bat` 已自动处理） |
| 演示模式重启后数据回种子 | 设计如此：demo profile 每次启动执行 `db/h2/schema.sql`+`data.sql` 重置；需持久化请用 MySQL profile |
| 中文乱码 | 控制台用 GBK 显示会导致日志中文乱码，接口响应统一 `application/json;charset=UTF-8`；浏览器/前端按 UTF-8 解析即可 |
| 前端报 CORS | 确认前端端口是 8081 / 5500，且请求带 `Origin`；后端已放行并允许 `Authorization` 头 |
| 401 但已登录 | token 过期（默认 2 小时，`APP_TOKEN_EXPIRE_HOURS`）或前端未带 `Authorization: Bearer <token>`；`localStorage` key 为 `crbs_token_v1` |
| 404 | 路径/方法拼写与契约不一致（注意 `/api/reservations/mine`、`/api/rooms/{id}/matrix`） |
| 时段冲突提示 | 是唯一索引兜底后的正常业务提示，换时段即可 |

---

## 十、当前运行状态

- 比赛版演示环境（demo profile / H2 / 单 jar 同源）实测：旧接口冒烟 64/64、`deploy/demo_verify.py` 76/76、旧接口与 AI 接口在 H2 下均可用；证据见 [`../deploy/demo-test.md`](../deploy/demo-test.md)。
- 本地 MySQL 模式基线仍为 6 用户 / 5 开放+1 下线场地 / 8 时段 / 8 条有效预约；测试产生数据可用 `sql/02_seed.sql` 或 `scripts/db_init.ps1` 复位。
- 演示环境停服/重置：`start-demo.bat`（H2）、`start-local.bat`（MySQL）、`stop.bat`、`reset-demo.bat`；部署与保活见 [`../deploy/部署说明.md`](../deploy/部署说明.md)。
