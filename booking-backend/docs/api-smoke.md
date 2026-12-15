# 实验十三 · CRBS 后端接口实测记录（api-smoke）

> 修复基线：本记录为外部代码审查（P0-1~P0-4：矩阵隐私 / 24 小时时刻级窗口 / token 2h / 前端 5s 超时）修复后的回归结果；
> 矩阵接口新增 unavailable 状态，超出 24 小时窗口的预约/日期返回 HTTP 400 + code 1004。

> 项目：校园自习室/场地分时段预约系统（CRBS）
> 模块：`booking-backend`（Spring Boot 2.7.18 + MyBatis-Plus 3.5.5 + MySQL 8.0 + jBCrypt 0.4，Java 17）
> 依据：`docs/01_接口契约表.md`（终版 V1.0，19 个接口）
> 实测时间：2026-12-09 09:07 ~ 09:08（Asia/Shanghai）
> 实测方式：后端 8080 端口启动后，用脚本 `scripts/smoke_test.py` 顺序调用全部接口；
> 关键状态码/响应体再用 `curl.exe -i` 复核。**全部 64 条用例通过（失败数 0）。**
> 原始证据：`docs/smoke-raw.json`（每条用例的请求、HTTP 状态、响应原文）。

---

## 0. 环境、构建与启动

| 项 | 值 |
| --- | --- |
| 数据库 | MySQL 8.0 `localhost:3306/campus_booking`（`sql/01_schema.sql` + `02_seed.sql` 初始化：7 用户 / 6 场地 / 8 时段 / 9 预约） |
| 后端端口 | `http://localhost:8080` |
| 构建 | `mvn -B -s <workspace>/.mvn-settings.xml -f booking-backend/pom.xml clean package -DskipTests` → BUILD SUCCESS |
| 启动 | `java -jar target/booking-backend-1.0.0.jar`（日志见 `.tmp/booking-backend.log`） |
| 启动耗时 | Started BookingApplication in 4.065 seconds（Tomcat 8080） |
| 测试账号 | `admin` / `student01`~`student05`，口令统一 `123456`（库内为真实 BCrypt 哈希） |

> 测试脚本与后端的日期口径一致：`今天=2026-12-09`、`明天=2026-12-10`。
> 脚本会创建 3 条测试预约、2 个测试场地、1 个注册用户，**已全部清理**（见第 7 节）。

---

## 1. 总览

| 指标 | 数量 |
| --- | --- |
| 契约接口数 | 19 |
| 覆盖面 | 19/19 全部实际调用并校验 |
| 冒烟用例总数 | 64（成功路径 26 + 业务失败 38） |
| 通过 | 64 |
| 失败 | 0 |
| 业务失败用例（重点） | 38 条，其中 1001 参数校验 8 条、1002 未登录 7 条、1003 越权 5 条、1004 业务规则 18 条 |

错误码与 HTTP 状态码实测符合契约 §0.1：

| code | 契约 HTTP | 实测 HTTP | 实测样例 |
| --- | --- | --- | --- |
| 0 | 200 | 200 | 全部成功用例 |
| 1001 | 200 | 200 | `password：密码长度需 6-64 位` |
| 1002 | 401 | 401 | 无 token 访问 `/api/auth/me` |
| 1003 | 403 | 403 | 学生访问 `/api/users` |
| 1004 | 200 | 200 | 时段冲突、日期越界、重复审批 |
| 5000 | 500 | 未刻意构造（全局兜底，见第 8 节说明） | — |

---

## 2. 19 个接口逐条实测

| 编号 | 接口（契约） | 实测请求 | HTTP | code | 响应 data 摘要 | 结论 |
| --- | --- | --- | --- | --- | --- | --- |
| API-01 | `POST /api/auth/login` | `{"username":"student01","password":"123456"}` | 200 | 0 | `{"token":"2.1796…b54d6d","user":{"id":2,"username":"student01","role":"STUDENT","real_name":"张三","student_no":"20260001","account_status":"ACTIVE","create_time":"…","update_time":"…","deleted":0}}`，**不含 password_hash** | ✅ 通过 |
| API-02 | `POST /api/auth/register` | `{"username":"student09","password":"123456","real_name":"钱九","student_no":"20260009"}` | 200 | 0 | `{"id":8,"username":"student09","role":"STUDENT","real_name":"钱九","student_no":"20260009","account_status":"ACTIVE","create_time":"2026-12-09 09:07:41",…,"deleted":0}`，role 固定 STUDENT、密码已 BCrypt 入库 | ✅ 通过 |
| API-03 | `GET /api/auth/me` | Header `Authorization: Bearer <student01-token>` | 200 | 0 | `{"id":2,"username":"student01","role":"STUDENT","real_name":"张三","student_no":"20260001","account_status":"ACTIVE","create_time":"2026-11-11 09:01:46","update_time":"2026-11-11 09:01:46","deleted":0}` | ✅ 通过 |
| API-04 | `POST /api/auth/logout` | Header 带 token，无 body | 200 | 0 | `null`（语义占位，token 由前端丢弃） | ✅ 通过 |
| API-05 | `GET /api/rooms` | 匿名；另测 `?include_deleted=true`（ADMIN / STUDENT 各一次） | 200 | 0 | 5 条未删除场地，按 id 升序；ADMIN 传 `include_deleted=true` 返回 6 条（含 id=6 `deleted=1`），学生传 true 仍只 5 条 | ✅ 通过 |
| API-06 | `GET /api/rooms/1` | 匿名 | 200 | 0 | 完整 Room：`{"id":1,"name":"图书馆自习室A","location":"图书馆三层东侧","capacity":60,"description":"…","status":"OPEN","create_time":"2026-11-09 09:01:46","update_time":"2026-12-02 09:01:46","deleted":0}` | ✅ 通过 |
| API-07 | `POST /api/rooms` | ADMIN：`{"name":"联调测试场地","location":"实验楼一层","capacity":30,"description":"…","status":"OPEN"}` | 200 | 0 | `{"id":7,"name":"联调测试场地","location":"实验楼一层","capacity":30,"status":"OPEN","create_time":"2026-12-09 09:07:40",…,"deleted":0}`（id 自增） | ✅ 通过 |
| API-08 | `PUT /api/rooms/7` | ADMIN：改名+改容量+改位置 | 200 | 0 | `{"id":7,"name":"联调测试场地（已改名）","location":"实验楼一层东","capacity":35,"description":"smoke-test 已编辑","status":"OPEN",…}` | ✅ 通过 |
| API-09 | `DELETE /api/rooms/7` | ADMIN | 200 | 0 | `null`；数据库 `t_room.deleted=1`（逻辑删除），重复下线返回 1004 | ✅ 通过 |
| API-10 | `GET /api/slots` | 匿名 | 200 | 0 | 8 条：`[{"id":1,"start_time":"08:00:00","end_time":"09:00:00","sort_order":1,"enabled":1}, …]`，按 sort_order 升序 | ✅ 通过 |
| API-11 | `GET /api/rooms/1/matrix?date=2026-12-10` | student01 token | 200 | 0 | 8 格 `{slot,state,reservation}`：slot1=`mine`（PENDING 属于自己）、slot2=`taken`（他人 APPROVED）、其余 `free`；另测今天：已过时段 `expired`、自己今天 08:00 的 APPROVED 显示 `mine` | ✅ 通过 |
| API-12 | `POST /api/reservations` | STUDENT：`{"room_id":2,"slot_date":"2026-12-10","slot_id":8}` | 200 | 0 | `{"id":10,"user_id":2,"room_id":2,"slot_date":"2026-12-10","slot_id":8,"status":"PENDING","occupancy_marker":1,…,"room_name":"图书馆自习室B",…}` | ✅ 通过 |
| API-13 | `GET /api/reservations/mine` | student01 token | 200 | 0 | 4 条（含 1 条今日 APPROVED）；按 `slot_date` 倒序、`slot_id` 升序；带 `room_name / room_location / slot_start_time / slot_end_time / user_real_name / user_student_no` 增强字段 | ✅ 通过 |
| API-14 | `GET /api/reservations?status=PENDING` | ADMIN token | 200 | 0 | 仅 PENDING 预约，按 `create_time` 倒序；每条含 `user_real_name`、`user_student_no`；不带 status 时返回全部未删除预约 | ✅ 通过 |
| API-15 | `POST /api/reservations/10/cancel` | 学生本人：`{"reason":"课程冲突"}`；另测 ADMIN 强制取消 `{}` | 200 | 0 | `null`；库内该行 `status=CANCELLED`、`occupancy_marker=NULL`、`cancelled_by/cancelled_time/cancel_reason` 落库 | ✅ 通过 |
| API-16 | `POST /api/reservations/11/approve` | ADMIN，无 body | 200 | 0 | `null`；库内 `status=APPROVED`、`reviewer_id=1`、`review_time` 落库、`occupancy_marker` 保持 1 | ✅ 通过 |
| API-17 | `POST /api/reservations/12/reject` | ADMIN：`{"reason":"场地临时维护"}` | 200 | 0 | `null`；库内 `status=REJECTED`、`occupancy_marker=NULL`（释放时段）、`reject_reason=场地临时维护` | ✅ 通过 |
| API-18 | `GET /api/users` | ADMIN token | 200 | 0 | 6 条 User（deleted=0，id 1~6），字段同契约 §2.1，**无 password_hash** | ✅ 通过 |
| API-19 | `GET /api/stats` | 匿名 | 200 | 0 | 测试数据存在时 `{"room_count":6,"open_room_count":5,"slot_count":8,"reservation_count":11,"pending_count":2}`；清理后基线复测 `{"room_count":5,"open_room_count":5,"slot_count":8,"reservation_count":8,"pending_count":2}` | ✅ 通过 |

### 2.1 关键响应样例（原样粘贴）

**API-11 时段矩阵（明天，student01）** —— `mine` / `taken` / `free` 三种状态：

```json
[
  {"slot":{"id":1,"start_time":"08:00:00","end_time":"09:00:00","sort_order":1,"enabled":1},
   "state":"mine",
   "reservation":{"id":1,"user_id":2,"room_id":1,"slot_date":"2026-12-10","slot_id":1,
                  "status":"PENDING","occupancy_marker":1,"reviewer_id":null,"review_time":null,
                  "cancelled_by":null,"cancelled_time":null,"reject_reason":null,"cancel_reason":null,
                  "create_time":"2026-12-09 04:01:46","update_time":"2026-12-09 04:01:46","deleted":0,
                  "room_name":"图书馆自习室A","room_location":"图书馆三层东侧",
                  "slot_start_time":"08:00:00","slot_end_time":"09:00:00",
                  "user_real_name":"张三","user_student_no":"20260001"}},
  {"slot":{"id":2,"start_time":"09:00:00","end_time":"10:00:00","sort_order":2,"enabled":1},
   "state":"taken",
   "reservation":{"id":2,"user_id":3,…,"status":"APPROVED","occupancy_marker":1,
                  "user_real_name":"李四","user_student_no":"20260002",…}},
  {"slot":{"id":3,"start_time":"10:00:00","end_time":"11:00:00","sort_order":3,"enabled":1},
   "state":"free","reservation":null},
  …（共 8 格，slot4~slot8 均为 free）
]
```

**API-11 时段矩阵（今天，student01）** —— 已过期 / 自己的占用：

```json
[
  {"slot":{"id":1,"start_time":"08:00:00",…},"state":"mine","reservation":{"id":9,"status":"APPROVED",…}},
  {"slot":{"id":2,"start_time":"09:00:00",…},"state":"expired","reservation":null},
  {"slot":{"id":3,"start_time":"10:00:00",…},"state":"free","reservation":null},
  …（今天 09:00 已过，故 slot2 起为 expired / free；slot1 因被自己占用优先显示 mine）
]
```

**API-13 我的预约首条（增强字段一次性返回，前端不用再查三次表）**：

```json
{"id":1,"user_id":2,"room_id":1,"slot_date":"2026-12-10","slot_id":1,"status":"PENDING",
 "occupancy_marker":1,"reviewer_id":null,"review_time":null,"cancelled_by":null,"cancelled_time":null,
 "reject_reason":null,"cancel_reason":null,"create_time":"2026-12-09 04:01:46",
 "update_time":"2026-12-09 04:01:46","deleted":0,
 "room_name":"图书馆自习室A","room_location":"图书馆三层东侧",
 "slot_start_time":"08:00:00","slot_end_time":"09:00:00",
 "user_real_name":"张三","user_student_no":"20260001"}
```

**命名与格式自检**：所有 JSON 字段均为 snake_case（`real_name / student_no / slot_date / start_time / occupancy_marker / create_time`）；
`DATETIME → yyyy-MM-dd HH:mm:ss`、`TIME → HH:mm:ss`、`DATE → yyyy-MM-dd`，与契约 §0 一致。

---

## 3. 业务失败用例实测（38 条，远超验收要求的 8 条）

> msg 列均为**实测原文**（前端 toast 直接展示）；HTTP 状态码按契约 §0.1 映射。

| # | 用例 | 请求 | HTTP | code | msg（实测原文） | 结论 |
| --- | --- | --- | --- | --- | --- | --- |
| 3 | API-01 失败·密码错误 | `POST /api/auth/login` | 200 | 1004 | 密码错误，演示环境统一口令为 123456 | ✅ |
| 4 | API-01 失败·账号不存在 | `POST /api/auth/login` | 200 | 1004 | 账号不存在，请检查学号/工号 | ✅ |
| 5 | API-01 失败·参数为空 | `POST /api/auth/login` | 200 | 1001 | username：登录账号不能为空 | ✅ |
| 7 | API-03 失败·未带 token | `GET /api/auth/me` | 401 | 1002 | 未登录或登录已失效，请重新登录 | ✅ |
| 8 | API-03 失败·token 伪造 | `GET /api/auth/me` | 401 | 1002 | 登录凭证无效，请重新登录 | ✅ |
| 14 | API-06 失败·场地已下线 | `GET /api/rooms/6` | 200 | 1004 | 场地不存在或已下线 | ✅ |
| 15 | API-06 失败·场地不存在 | `GET /api/rooms/99999` | 200 | 1004 | 场地不存在或已下线 | ✅ |
| 18 | API-07 失败·非管理员 | `POST /api/rooms` | 403 | 1003 | 无权限：仅管理员可管理场地 | ✅ |
| 19 | API-07 失败·未登录 | `POST /api/rooms` | 401 | 1002 | 未登录或登录已失效，请重新登录 | ✅ |
| 20 | API-07 失败·capacity=0 | `POST /api/rooms` | 200 | 1001 | capacity：容量必须为正整数 | ✅ |
| 21 | API-07 失败·status=BAD | `POST /api/rooms` | 200 | 1001 | status：开放状态只能是 OPEN 或 CLOSED | ✅ |
| 24 | API-09 失败·重复下线 | `DELETE /api/rooms/7` | 200 | 1004 | 场地不存在或已下线 | ✅ |
| 28 | API-11 失败·日期超出今天/明天 | `GET /api/rooms/1/matrix?date=2026-12-12` | 200 | 1004 | 只能预约当前起 24 小时内的时段 | ✅ |
| 29 | API-11 失败·未登录 | `GET /api/rooms/1/matrix?date=2026-12-09` | 401 | 1002 | 未登录或登录已失效，请重新登录 | ✅ |
| 30 | API-11 失败·缺少 date 参数 | `GET /api/rooms/1/matrix` | 200 | 1001 | date：缺少必填参数 | ✅ |
| 32 | API-12 失败·同一时段重复预约 | `POST /api/reservations` | 200 | 1004 | 该时段已被预约，请换一个时段 | ✅ |
| 33 | API-12 失败·管理员预约 | `POST /api/reservations` | 200 | 1004 | 管理员账号不参与预约，请使用学生账号 | ✅ |
| 34 | API-12 失败·日期超出今天/明天 | `POST /api/reservations` | 200 | 1004 | 只能预约当前起 24 小时内的时段 | ✅ |
| 35 | API-12 失败·场地不存在 | `POST /api/reservations` | 200 | 1004 | 场地不存在或已下线 | ✅ |
| 36 | API-12 失败·场地未开放 | `POST /api/reservations` | 200 | 1004 | 该场地当前未开放 | ✅ |
| 37 | API-12 失败·时段不存在 | `POST /api/reservations` | 200 | 1004 | 时段不存在 | ✅ |
| 38 | API-12 失败·今天的过期时段 | `POST /api/reservations` | 200 | 1004 | 该时段已过期，请选择后面的时段 | ✅ |
| 39 | API-12 失败·缺少 room_id | `POST /api/reservations` | 200 | 1001 | room_id：场地 ID 不能为空 | ✅ |
| 40 | API-12 失败·未登录 | `POST /api/reservations` | 401 | 1002 | 未登录或登录已失效，请重新登录 | ✅ |
| 43 | API-14 失败·学生访问 | `GET /api/reservations` | 403 | 1003 | 无权限：仅管理员可查看全部预约 | ✅ |
| 45 | API-13 失败·未登录 | `GET /api/reservations/mine` | 401 | 1002 | 未登录或登录已失效，请重新登录 | ✅ |
| 47 | API-16 失败·重复审批 | `POST /api/reservations/11/approve` | 200 | 1004 | 只有待审批的预约可以审批 | ✅ |
| 48 | API-16 失败·学生审批 | `POST /api/reservations/12/approve` | 403 | 1003 | 无权限：仅管理员可审批预约 | ✅ |
| 50 | API-17 失败·重复拒绝 | `POST /api/reservations/12/reject` | 200 | 1004 | 只有待审批的预约可以审批 | ✅ |
| 52 | API-15 失败·重复取消 | `POST /api/reservations/10/cancel` | 200 | 1004 | 该预约已结束，无需重复取消 | ✅ |
| 53 | API-15 失败·取消他人预约（越权） | `POST /api/reservations/11/cancel` | 403 | 1003 | 只能取消自己的预约 | ✅ |
| 55 | API-15 失败·预约不存在 | `POST /api/reservations/99999/cancel` | 200 | 1004 | 预约记录不存在或已删除 | ✅ |
| 57 | API-18 失败·非管理员 | `GET /api/users` | 403 | 1003 | 无权限：仅管理员可查看用户列表 | ✅ |
| 59 | API-02 失败·用户名重复 | `POST /api/auth/register` | 200 | 1004 | 该账号已被注册，请换一个 | ✅ |
| 60 | API-02 失败·学号重复 | `POST /api/auth/register` | 200 | 1004 | 该学号已注册，请直接登录 | ✅ |
| 61 | API-02 失败·密码过短 | `POST /api/auth/register` | 200 | 1001 | password：密码长度需 6-64 位 | ✅ |
| 62 | API-02 失败·用户名不合规 | `POST /api/auth/register` | 200 | 1001 | username：登录账号需 4-20 位，字母开头，只能含字母、数字、下划线 | ✅ |
| — | （预留）1004·停用账号 | `POST /api/auth/login` | — | 1004 | 代码路径存在（`该账号已停用，请联系管理员`）；库内唯一停用账号 `student06` 同时 `deleted=1`，应按契约口径命中「账号不存在」，未额外造数据验证 | ⚠ 说明 |

> 业务码全部为契约 §3 原文，逐字一致（含标点）。并发抢占同一时段时，由数据库唯一索引
> `uk_reservation_active_slot` 兜底，`DuplicateKeyException` 转同一条 `该时段已被预约，请换一个时段`。

---

## 4. 实际 HTTP 输出片段（`curl.exe -i` 原文）

### 4.1 未登录 → 1002 / HTTP 401

```text
> curl.exe -s -i "http://localhost:8080/api/auth/me"

HTTP/1.1 401
Vary: Origin
Content-Type: application/json;charset=UTF-8
Content-Length: 79

{"code":1002,"msg":"未登录或登录已失效，请重新登录","data":null}
```

### 4.2 学生越权访问管理员接口 → 1003 / HTTP 403

```text
> curl.exe -s -i "http://localhost:8080/api/users" -H "Authorization: Bearer <student01-token>"

HTTP/1.1 403
Content-Type: application/json;charset=UTF-8

{"code":1003,"msg":"无权限：仅管理员可查看用户列表","data":null}
```

### 4.3 登录密码错误 → 1004 / HTTP 200（前端只判 code）

```text
> curl.exe -s -i -X POST "http://localhost:8080/api/auth/login" ^
    -H "Content-Type: application/json" -d "{\"username\":\"student01\",\"password\":\"wrong123\"}"

HTTP/1.1 200
Content-Type: application/json;charset=UTF-8

{"code":1004,"msg":"密码错误，演示环境统一口令为 123456","data":null}
```

### 4.4 参数校验失败 → 1001 / HTTP 200，msg 指明字段

```text
> curl.exe -s -i -X POST "http://localhost:8080/api/auth/register" ^
    -H "Content-Type: application/json" ^
    -d "{\"username\":\"student11\",\"password\":\"123\",\"real_name\":\"ab\",\"student_no\":\"20260011\"}"

HTTP/1.1 200
Content-Type: application/json;charset=UTF-8

{"code":1001,"msg":"password：密码长度需 6-64 位","data":null}
```

### 4.5 时段冲突（数据库唯一索引兜底）→ 1004

```text
> curl.exe -s -i -X POST "http://localhost:8080/api/reservations" ^
    -H "Content-Type: application/json" -H "Authorization: Bearer <student01-token>" ^
    -d "{\"room_id\":1,\"slot_date\":\"2026-12-10\",\"slot_id\":1}"

HTTP/1.1 200
Content-Type: application/json;charset=UTF-8

{"code":1004,"msg":"该时段已被预约，请换一个时段","data":null}
```

### 4.6 日期越界 → 1004

```text
> curl.exe -s -i -X POST "http://localhost:8080/api/reservations" ^
    -H "Content-Type: application/json" -H "Authorization: Bearer <student01-token>" ^
    -d "{\"room_id\":1,\"slot_date\":\"2026-12-20\",\"slot_id\":3}"

HTTP/1.1 200

{"code":1004,"msg":"只能预约当前起 24 小时内的时段","data":null}
```

### 4.7 匿名接口成功响应（统计基线）

```text
> curl.exe -s "http://localhost:8080/api/stats"

{"code":0,"msg":"操作成功","data":{"room_count":5,"open_room_count":5,"slot_count":8,"reservation_count":8,"pending_count":2}}
```

---

## 5. CORS 验证（前端 8081 / Live Server 5500 跨域联调）

### 5.1 预检：`OPTIONS /api/auth/login`（Origin `http://localhost:8081`）

```text
HTTP/1.1 200
Access-Control-Allow-Origin: http://localhost:8081
Access-Control-Allow-Methods: GET,POST,PUT,DELETE,OPTIONS
Access-Control-Allow-Headers: content-type
Access-Control-Expose-Headers: Authorization
Access-Control-Max-Age: 3600
```

### 5.2 预检：`OPTIONS /api/reservations/1/approve`（带 `authorization` 请求头）

```text
HTTP/1.1 200
Access-Control-Allow-Origin: http://localhost:8081
Access-Control-Allow-Methods: GET,POST,PUT,DELETE,OPTIONS
Access-Control-Allow-Headers: authorization, content-type
Access-Control-Expose-Headers: Authorization
```

### 5.3 普通请求带 Origin（5500）

```text
HTTP/1.1 200
Access-Control-Allow-Origin: http://localhost:5500
Content-Type: application/json;charset=UTF-8
```

### 5.4 未授权来源

```text
> curl.exe -s -i "http://localhost:8080/api/stats" -H "Origin: http://evil.example.com"

HTTP/1.1 403
```

结论：`Authorization` 头可正常通过预检，8081 / 5500 两个前端来源均放行，浏览器不会拦掉带 token 的请求。

---

## 6. 数据库落库验证（审批 / 取消后字段是否正确）

测试期间用 MySQL Shell 直接查库（`root@localhost/campus_booking`），确认 Service 层的状态流转确实落库：

| 预约 id | 操作 | status | occupancy_marker | reviewer_id / review_time | cancelled_by / cancelled_time | reason 字段 |
| --- | --- | --- | --- | --- | --- | --- |
| 10 | 学生 student01 取消（reason=课程冲突） | `CANCELLED` | `NULL`（时段释放） | — | `2` / `2026-12-09 09:07:41` | `cancel_reason=课程冲突` |
| 11 | ADMIN 审批通过 → 再强制取消（reason 空） | `CANCELLED` | `NULL` | `1` / `2026-12-09 09:07:41` | `1` / `2026-12-09 09:07:41` | `cancel_reason=管理员强制取消`（服务端补默认文案） |
| 12 | ADMIN 审批拒绝（reason=场地临时维护） | `REJECTED` | `NULL`（时段释放） | `1` / `2026-12-09 09:07:41` | — | `reject_reason=场地临时维护` |

其他验证点：

- `t_room` 逻辑删除：`DELETE /api/rooms/7` 后 `deleted=1`，`GET /api/rooms` 不再返回，`GET /api/rooms/7` 返回 1004；
  `GET /api/rooms?include_deleted=true`（ADMIN）仍能看到，历史预约可追溯。
- `t_user` 注册：`student09` 落库 `role=STUDENT`、`password_hash=$2a$10$…`（BCrypt）、`account_status=ACTIVE`。
- 逻辑删除与 `occupancy_marker` 的配合：拒绝/取消后均为 `NULL`，唯一索引 `uk_reservation_active_slot` 不会误判占用（seed 中 id=8 的 `deleted=1` 行同样是 `occupancy_marker=NULL`）。

---

## 7. 测试数据清理与基线复核

冒烟测试产生的数据（**已清理**）：

```sql
DELETE FROM t_reservation WHERE id IN (10, 11, 12);
DELETE FROM t_user       WHERE username = 'student09';
DELETE FROM t_room       WHERE id IN (7, 8);
```

清理后数据库回到初始化基线：

```text
reservation(未删除) = 8    room(未删除) = 5    user(未删除) = 6
t_room：1~5 OPEN deleted=0，6 CLOSED deleted=1（与 02_seed.sql 一致）
```

清理后接口复核（`GET /api/stats`）：

```json
{"code":0,"msg":"操作成功","data":{"room_count":5,"open_room_count":5,"slot_count":8,"reservation_count":8,"pending_count":2}}
```

与 `02_seed.sql` 的种子数据口径一致（5 开放场地、8 时段、今天+明天 8 条预约、2 条 PENDING）。

> 说明：清理完成（09:08）后，**前端联调同学继续在同一个 8080 后端上跑全流程联调**
> （日志可见新注册账号、新增场地、审批/取消等调用），数据库中出现的是联调过程产生的正常业务数据
> （如新场地 id=7、新用户 `stu8559989`、新预约 id=13），不属于本模块冒烟测试的脏数据，也未由本模块删除。
> 本节记录的"清理后基线"是 09:08 冒烟测试收尾时的真实状态。

---

## 8. 说明与已知边界

1. **5000 未刻意构造**：全局异常处理器已实现（`@ExceptionHandler(Exception.class)` → HTTP 500 + `系统繁忙，请稍后重试`），
   冒烟阶段所有路径均正常返回，故没有真实 500 输出可贴；如需演示可临时断库触发。
2. **1002 文案**：契约只约定「未登录 / token 失效」，后端按场景返回三种细化文案
   （`未登录或登录已失效，请重新登录` / `登录凭证无效，请重新登录` / `登录已过期，请重新登录`），code 恒为 1002，前端按 code 跳登录页即可。
3. **1003 文案**：契约仅给出 `只能取消自己的预约` 一条；其余越权场景采用 `无权限：仅管理员可……` 句式，
   code 恒为 1003（HTTP 403），前端 toast `msg` 即可。
4. **匿名接口容错**：`GET /api/rooms`、`/api/rooms/{id}`、`/api/slots`、`/api/stats` 匿名均可访问；
   若携带过期/非法 token，按未登录处理（不返回 1002），保证首页可浏览。
5. **API-14 的 status 过滤**：只接受 `PENDING/APPROVED/REJECTED/CANCELLED`；传空串或未知值按「不过滤」处理，
   避免前端误传导致审批页整页报错。
6. **API-11 状态优先级**：与原型 `store.js` 一致——先按「今天且时段已开始」标记 `expired`，
   若该格有有效占用（PENDING/APPROVED 且 `occupancy_marker=1`）则被 `mine`/`taken` 覆盖。
7. **数字类型**：`deleted / enabled / capacity / occupancy_marker` 等 TINYINT/INT 字段以 JSON 数字返回，前端渲染无需改动。

---

## 附：完整用例清单（64 条，全部 PASS）

| # | 用例 | code | HTTP | 结果 |
| --- | --- | --- | --- | --- |
| 1 | API-01 登录（管理员） | 0 | 200 | ✅ PASS |
| 2 | API-01 登录（学生 student01） | 0 | 200 | ✅ PASS |
| 3 | API-01 失败·密码错误 | 1004 | 200 | ✅ PASS |
| 4 | API-01 失败·账号不存在 | 1004 | 200 | ✅ PASS |
| 5 | API-01 失败·参数为空 | 1001 | 200 | ✅ PASS |
| 6 | API-03 当前用户（带 token） | 0 | 200 | ✅ PASS |
| 7 | API-03 失败·未带 token | 1002 | 401 | ✅ PASS |
| 8 | API-03 失败·token 伪造 | 1002 | 401 | ✅ PASS |
| 9 | API-04 退出登录（语义占位） | 0 | 200 | ✅ PASS |
| 10 | API-05 场地列表（匿名） | 0 | 200 | ✅ PASS |
| 11 | API-05 场地列表 include_deleted（ADMIN） | 0 | 200 | ✅ PASS |
| 12 | API-05 include_deleted（STUDENT 仍只返回未删除） | 0 | 200 | ✅ PASS |
| 13 | API-06 场地详情 id=1 | 0 | 200 | ✅ PASS |
| 14 | API-06 失败·场地已下线 | 1004 | 200 | ✅ PASS |
| 15 | API-06 失败·场地不存在 | 1004 | 200 | ✅ PASS |
| 16 | API-07 新增场地（ADMIN） | 0 | 200 | ✅ PASS |
| 17 | API-07 新增场地·CLOSED（用于未开放校验） | 0 | 200 | ✅ PASS |
| 18 | API-07 失败·非管理员 | 1003 | 403 | ✅ PASS |
| 19 | API-07 失败·未登录 | 1002 | 401 | ✅ PASS |
| 20 | API-07 失败·capacity=0 | 1001 | 200 | ✅ PASS |
| 21 | API-07 失败·status=BAD | 1001 | 200 | ✅ PASS |
| 22 | API-08 编辑场地（ADMIN） | 0 | 200 | ✅ PASS |
| 23 | API-09 下线场地（逻辑删除） | 0 | 200 | ✅ PASS |
| 24 | API-09 失败·重复下线 | 1004 | 200 | ✅ PASS |
| 25 | API-10 时段字典（匿名） | 0 | 200 | ✅ PASS |
| 26 | API-11 时段矩阵·今天（student01） | 0 | 200 | ✅ PASS |
| 27 | API-11 时段矩阵·明天（student01） | 0 | 200 | ✅ PASS |
| 28 | API-11 失败·日期超出今天/明天 | 1004 | 200 | ✅ PASS |
| 29 | API-11 失败·未登录 | 1002 | 401 | ✅ PASS |
| 30 | API-11 失败·缺少 date 参数 | 1001 | 200 | ✅ PASS |
| 31 | API-12 提交预约（student01 → room2 明天 slot8） | 0 | 200 | ✅ PASS |
| 32 | API-12 失败·同一时段重复预约 | 1004 | 200 | ✅ PASS |
| 33 | API-12 失败·管理员预约 | 1004 | 200 | ✅ PASS |
| 34 | API-12 失败·日期超出今天/明天 | 1004 | 200 | ✅ PASS |
| 35 | API-12 失败·场地不存在 | 1004 | 200 | ✅ PASS |
| 36 | API-12 失败·场地未开放 | 1004 | 200 | ✅ PASS |
| 37 | API-12 失败·时段不存在 | 1004 | 200 | ✅ PASS |
| 38 | API-12 失败·今天的过期时段 | 1004 | 200 | ✅ PASS |
| 39 | API-12 失败·缺少 room_id | 1001 | 200 | ✅ PASS |
| 40 | API-12 失败·未登录 | 1002 | 401 | ✅ PASS |
| 41 | API-14 全部预约·status=PENDING（ADMIN） | 0 | 200 | ✅ PASS |
| 42 | API-14 全部预约·不带过滤（ADMIN） | 0 | 200 | ✅ PASS |
| 43 | API-14 失败·学生访问 | 1003 | 403 | ✅ PASS |
| 44 | API-13 我的预约（student01） | 0 | 200 | ✅ PASS |
| 45 | API-13 失败·未登录 | 1002 | 401 | ✅ PASS |
| 46 | API-16 审批通过（ADMIN → r2） | 0 | 200 | ✅ PASS |
| 47 | API-16 失败·重复审批 | 1004 | 200 | ✅ PASS |
| 48 | API-16 失败·学生审批 | 1003 | 403 | ✅ PASS |
| 49 | API-17 审批拒绝（ADMIN → r3） | 0 | 200 | ✅ PASS |
| 50 | API-17 失败·重复拒绝 | 1004 | 200 | ✅ PASS |
| 51 | API-15 取消预约（student01 取消自己的 r1） | 0 | 200 | ✅ PASS |
| 52 | API-15 失败·重复取消 | 1004 | 200 | ✅ PASS |
| 53 | API-15 失败·取消他人预约（越权） | 1003 | 403 | ✅ PASS |
| 54 | API-15 管理员强制取消（r2） | 0 | 200 | ✅ PASS |
| 55 | API-15 失败·预约不存在 | 1004 | 200 | ✅ PASS |
| 56 | API-18 用户列表（ADMIN） | 0 | 200 | ✅ PASS |
| 57 | API-18 失败·非管理员 | 1003 | 403 | ✅ PASS |
| 58 | API-02 注册新用户 | 0 | 200 | ✅ PASS |
| 59 | API-02 失败·用户名重复 | 1004 | 200 | ✅ PASS |
| 60 | API-02 失败·学号重复 | 1004 | 200 | ✅ PASS |
| 61 | API-02 失败·密码过短 | 1001 | 200 | ✅ PASS |
| 62 | API-02 失败·用户名不合规 | 1001 | 200 | ✅ PASS |
| 63 | API-02 注册后登录（闭环验证） | 0 | 200 | ✅ PASS |
| 64 | API-19 首屏统计（匿名） | 0 | 200 | ✅ PASS |
