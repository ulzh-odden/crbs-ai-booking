# 比赛版 CRBS · AI 智能接口实测记录（ai-api-smoke）

> 项目：校园场地预约系统（CRBS）— 青岛科技大学 2026 人工智能应用创新大赛（AI 原生代码创意编程 / 校园服务与管理类）
> 模块：`booking-backend`（Spring Boot 2.7.18 + MyBatis-Plus 3.5.5 + MySQL 8 / H2 demo，Java 17）
> 依据：`specs/AI智能功能与演示环境实现约定.md`（V1，唯一契约）；`tests/ai_test.py`（lead 侧验收用例）
> 实测时间：2026-12-15 18:13 ~ 18:34（Asia/Shanghai）
> 角色：backend-ai（写作用域：`com.campus.booking.ai/**`、`LoginInterceptor` 白名单、`ReservationMapper` 只读统计、`resources/ai/faq.json`、本记录）
> 结论：**AI-01~AI-06 全部就绪**。`tests/ai_test.py` 40/40 通过（本地规则模式、错误 Key 降级模式、H2 demo 模式各 40/40，重灌新种子后再次 40/40）；补充用例 76/76 通过；旧接口回归 `smoke_test.py` 64/64 通过；`api_test.py` 在旧遗留基线上 49/52，**重灌新种子（`sql/01+02`）后 51/52**（仅 T32b 因晚间运行时的 24h 窗口断言失败，非回归；T39/T40 随重灌恢复通过，详见 §12）；测试数据已清理，当前 DB 为重灌种子基线（8 有效预约、id>9=0），旧遗留基线与新种子基线的核对见 §13。

---

## 0. 环境、构建与启动

| 项 | 值 |
| --- | --- |
| 数据库 | MySQL 8.0 `localhost:3306/campus_booking`；基线：6 用户（+1 禁用/逻辑删除）、5 开放场地（+1 已下线）、8 时段、8 条有效预约（+1 条逻辑删除，种子 id=1~9 未改） |
| 基线数据说明 | **开工时**库内是 12-14 遗留基线：8 条种子预约日期为 2026-12-14（周一）/2026-12-13（周日），id=1/2/5/6/9 为 APPROVED、id=3 为 REJECTED、id=4/7 为 CANCELLED、id=8 逻辑删除；场地 id=3 为「弘毅教学楼E--301」容量 60（与 `specs` 示例一致，但与 `sql/02_seed.sql` 文本不同）。该状态下完成了 §3 的 1~7 项回归与旧基线核对（前后逐行一致，id=1~9 未改）。**收尾阶段（18:35）环境已按 `sql/01_schema.sql`+`02_seed.sql` 重灌种子**：当前基线为 8 条有效预约（id1/5 PENDING、id2/6/9 APPROVED、id3 REJECTED、id4/7 CANCELLED、id8 逻辑删除）、日期 今天=2026-12-15 / 明天=2026-12-16、场地 id=3=「教学楼101」容量 80；重灌后复测 `ai_test.py` 40/40、`api_test.py` 51/52、`smoke_test.py` 64/64（§3 第 8/10 行、§12、§13） |
| 构建 | `$env:JAVA_HOME='E:\20970'`；`mvn -B -s <workspace>\.mvn-settings.xml -f 比赛版-AI原生代码创意编程\booking-backend\pom.xml clean package -DskipTests` → **BUILD SUCCESS**（64 个源文件，jar 约 29.1 MB，含 demo-deploy 的 H2/static 配置） |
| 启动（MySQL / 8080） | 以环境变量注入密钥：`DB_PASSWORD=***`、`APP_TOKEN_SECRET=***`（本地测试值，不入库/不入文档）、`PORT=8080`、`AI_API_KEY=`（空=本地规则），`java -jar booking-backend-1.0.0.jar`。日志：`FaqService - [AI-05] FAQ 加载完成：15 条`、`Tomcat started on port(s): 8080`、`Started BookingApplication in 3.595 seconds` |
| 启动（H2 demo / 8092，仅联调验证） | `SPRING_PROFILES_ACTIVE=demo DEMO_DB_PATH=.tmp/.../crbs PORT=8092 java -jar ...`（独立临时库，不读写 MySQL；验证后删除临时库并停用） |
| 降级验证（8091，仅联调验证） | `AI_API_KEY=sk-invalid-*` + `AI_API_BASE=http://127.0.0.1:1/v1`（错误 Key/不可达）或 `AI_API_BASE=http://192.0.2.1:81/v1` + `AI_TIMEOUT_MS=2000`（超时）；验证后停用 |
| 测试账号 | `admin`、`student01`~`student05`（仅演示/测试用；统一演示口令见 README/登录页，本文不复述） |
| 运行方式说明 | 测试时从 `target/booking-backend-1.0.0.jar` 复制副本到 `.tmp/ai-tests/` 运行，避免运行中的进程锁住 `target` 影响并行构建；最终交付产物仍为 `target/booking-backend-1.0.0.jar` |

---

## 1. 交付清单

**新增（`booking-backend/src/main/java/com/campus/booking/ai/`）**

| 文件 | 职责 |
| --- | --- |
| `AiProperties.java` | `@ConfigurationProperties(prefix="app.ai")`：`api-key/api-base/model/timeout-ms`（+可选 `enabled`），全部带默认值 → 未配置 `app.ai.*` 也能启动；`llmActive()` 判定“有 Key 且启用” |
| `LlmClient.java` | JDK `HttpClient` 调 OpenAI 兼容 `/chat/completions`（`temperature=0.2, max_tokens=800`）；超时/非 2xx/响应非法/网络异常全部返回 `Outcome.failure(reason)`，不抛异常；日志只打 provider/状态码/耗时，不打 Key、不打完整请求；容错剥离 ```json 围栏 |
| `AiTime.java` | 统一 `Asia/Shanghai` 时区与 24 小时窗口常量 |
| `AiRoomTypes.java` | 不新增 `room_type` 字段，按名称关键词推断：自习室/教室/会议室/研讨室/其他；提供场地全名+可识别简称（如 `图书馆自习室A` → `自习室A`） |
| `AiDataService.java` | 只读数据访问：OPEN 且未删除场地、启用时段、可约类型、当前占用统计、空闲判定、`(now, now+24h]` 窗口判定；复用现有 Mapper + 参数化查询 |
| `AiRateLimiter.java` | 内存滑动窗口限流：60 秒内 ≤20 次；超限抛 1004「请求过于频繁，请稍后再试」 |
| `NlReservationParser.java` | 本地规则解析：今天/明天/后天、周X/星期X/礼拜X（含下周三/下下周三）、M月D日、YYYY-MM-DD；上午/下午/晚上/中午；14:00-16:00、下午2点到4点、下午2点、15点；N人/中文数字；1小时/两小时；场地全名/简称→类型关键词→未知关键词（不编造场地） |
| `ParseService.java` | AI-02：本地规则 + 可选 LLM 增强（LLM 输出本地校验：日期格式与窗口、slot 存在、场地/类型真实）、候选引擎（真实空闲格、窗口、容量、排序、最多 8 条）、越窗/过期顺延与追问、`degraded` 标记 |
| `RecommendService.java` | AI-03：纯规则评分（类型+30、容量满足+20/富余+5/不足排除、时段+15、占用率低+10/中+0/高-5；同分 slot_id→room_id；最多 8）；date 缺省今天优先；指定日期无可约顺延另一窗口日并写 `warnings` |
| `AlternativeService.java` | AI-04：冲突判定（ROOM_UNAVAILABLE → SLOT_NOT_FOUND → DATE_OUT_OF_RANGE → EXPIRED → SLOT_OCCUPIED / NONE）；替代生成（同场地相邻 ≤3、其他场地同时段 ≤3、其他场地相邻时段 ≤2，全部真实空闲格） |
| `FaqService.java` | AI-05：`classpath:ai/faq.json`（15 条）加载；关键词命中（0.30/个，封顶 0.90）+ 中文二元组重合（0.50×重合率）；Top3；阈值 0.40；未匹配说明 + 3 条热门建议；可选 LLM 增强（Top3 FAQ 为唯一事实来源） |
| `PeakService.java` | AI-06：当前 8 时段占用率/标签/tip；历史按星期几+slot 聚合（Java 侧算星期几，避免 MySQL/H2 `DAYOFWEEK` 方言差异）；样本数声明；tips/weekday_hint |
| `AiController.java` | 6 个接口路由、`@Valid` 校验、`UserContext.requireUser()` 兜底、限流 key（parse→userId，qa→客户端 IP） |
| `dto/*.java`（13 个） | `AiStatusVO`、`ParseRequest/Response`、`RecommendRequest/Response`、`AlternativesRequest/Response`、`QaRequest/Response`、`PeakResponse`、`FaqItem`、`SlotDateCount`、`SlotOccupyCount`；字段 camelCase，经全局 `SNAKE_CASE` 输出为契约字段 |

**新增资源**：`booking-backend/src/main/resources/ai/faq.json`（15 条，字段 `id/question/keywords[]/answer/source`，答案只写已实现事实，出处指向 SRS 章节 / 接口契约编号 / 实现位置）。

**修改（最小改动）**

| 文件 | 改动 |
| --- | --- |
| `common/LoginInterceptor.java` | 匿名白名单：`ANONYMOUS_ANY` 增 `/api/ai/qa`；`ANONYMOUS_GET` 增 `/api/ai/status`、`/api/ai/peak`；其余 `/api/ai/**`（parse/recommend/alternatives）必须登录；同步更新类注释。未改既有 19 个接口逻辑 |
| `mapper/ReservationMapper.java` | 新增 2 个**只读**聚合查询：`countHistoryByDateAndSlot()`（全量 deleted=0 按 slot_date+slot_id 分组）、`countOccupiedByDate(slotDate)`（某日 occupancy_marker=1 且 PENDING/APPROVED 按 slot_id 分组）；均参数化/固定 SQL，无用户输入拼接 |

**未改动**：`application*.yml`、`pom.xml`、`booking-frontend/**`、`sql/**`、`scripts/**`、`README.md`（demo-deploy 负责）；未新增表/字段；未 git commit。

**说明**：按任务描述“AiExceptionHandler/统一走 Result”，本实现选择复用既有 `GlobalExceptionHandler`（`BizException` → 1001/1002/1003/1004；未预期异常 → 5000），未再加第二套 `@RestControllerAdvice`；AI 服务内部已消化全部 LLM 失败，**实测未出现 5000**。

---

## 2. 接口与契约对照

| 编号 | 方法/路径 | 权限 | LLM | 数据来源 | 状态 |
| --- | --- | --- | --- | --- | --- |
| AI-01 | `GET /api/ai/status` | 匿名 | 否 | `AiProperties` | ✅ 就绪 |
| AI-02 | `POST /api/ai/parse-reservation` | 登录 | 可选增强（失败降级） | 规则解析 + 真实库内空闲格；**只读、不自动提交** | ✅ 就绪 |
| AI-03 | `POST /api/ai/recommend` | 登录 | **否**（始终本地） | 真实场地/时段/占用率 | ✅ 就绪 |
| AI-04 | `POST /api/ai/alternatives` | 登录 | **否**（始终本地） | 冲突判定 + 真实空闲格 | ✅ 就绪 |
| AI-05 | `POST /api/ai/qa` | 匿名 | 可选增强（失败降级） | `ai/faq.json` 15 条 | ✅ 就绪 |
| AI-06 | `GET /api/ai/peak?date=` | 匿名 | **否**（始终本地） | `t_reservation` 真实统计 | ✅ 就绪 |

- 所有响应统一 `{"code":0,"msg":"操作成功","data":...}`；字段 snake_case；日期 `yyyy-MM-dd`、时间 `HH:mm:ss`、日期时间 `yyyy-MM-dd HH:mm:ss`。
- 输入校验：`text` / `question` 1–300 字符；`date` `yyyy-MM-dd`；`room_id`/`slot_id`/`slot_date` 必填且类型正确；超限/非法 → 1001；越窗/限流/业务 → 1004；未登录 → 1002 + HTTP 401。
- 安全：全部查询参数化/固定 SQL；用户文本只参与内存解析与 FAQ 检索，不拼 SQL、不做动态表名/列名；`X-Forwarded-For` 仅用于限流键并截断 64 字符；日志不输出 Key，`parse` 只记 userId/长度/解析摘要。

---

## 3. 实测结果总览

| # | 测试 | 环境/命令 | 用例数 | 结果 |
| --- | --- | --- | --- | --- |
| 1 | lead 验收 `tests/ai_test.py`（本地规则，无 Key） | 8080 MySQL，`tests/ai_test.py` | 40 | **40/40 通过**（`tests/ai_test_result.json`，mode=local） |
| 2 | 降级验收 `tests/ai_test.py`（错误 Key + 不可达 base） | 8091，`AI_API_KEY=sk-invalid-*`、`AI_API_BASE=http://127.0.0.1:1/v1`，`AI_TEST_MODE=degrade` | 40 | **40/40 通过**（`AI-T14`：`degraded=true, source=local, reason=llm_error`）；证据 `.tmp/ai-tests/ai_test_degrade_final.log` / `ai_test_result_degrade.json` |
| 3 | 超时降级探针（LLM 连接超时） | 8091，`AI_API_BASE=http://192.0.2.1:81/v1`、`AI_TIMEOUT_MS=2000` | 2 | parse 2.08s / qa 2.03s，均 `code=0, degraded=true, reason=llm_timeout`，本地候选/答案完整；证据 `.tmp/ai-tests/timeout_probe.log` |
| 4 | 补充用例（本记录 §4~§10） | 8080，`.tmp/ai-tests/ai_extra_test.py`（只读 + 限流测试） | 76 | **76/76 通过**；证据 `.tmp/ai-tests/ai_extra_final.log` / `ai_extra_result.json` |
| 5 | H2 demo 兼容性（`ai_test.py` 去除 MySQL 清理版） | 8092，`SPRING_PROFILES_ACTIVE=demo`、独立 `DEMO_DB_PATH` | 40 | **40/40 通过**；证据 `.tmp/ai-tests/ai_test_h2_final.log` |
| 6 | 旧接口回归 `booking-backend/scripts/smoke_test.py` | 8080 | 64 | **64/64 通过**（`booking-backend/docs/smoke-raw.json` 已更新）；证据 `.tmp/ai-tests/smoke_test_final.log` |
| 7 | 旧接口回归 `实验十三-核心功能编码与联调/scripts/api_test.py`（**旧遗留基线**，18:30） | 8080 | 52 | **49/52 通过**；3 项失败与既有基线/运行时点有关（T39/T40 因 id=5 开工前已是 APPROVED；T32b 因 18:30 运行时“明天 16:00”仍在 24h 窗口内）——**非回归**，详见 §12 |
| 8 | 旧接口回归 `api_test.py`（**重灌新种子**，18:37） | 8080 | 52 | **51/52 通过**；仅 T32b 失败（18:37 运行时“明天 16:00”仍在 24h 窗口内，时段性）；T39/T40 已通过（id=5 为 PENDING）——证实 T39/T40 失败仅由旧基线状态导致。证据 `.tmp/ai-tests/api_test_exp13_fresh_seed.log` |
| 9 | 新种子复测 | 8080 | 40 + 64 | 重灌种子后：`ai_test.py` **40/40**（`AI-T38 sample_size=8`、`rate=[0.2,0,…]`；`AI-T20` 7 条替代）、`smoke_test.py` **64/64**；证据 `ai_test_fresh_seed.log`、`smoke_test_fresh_seed.log` |
| 10 | 基线核对 | MySQL 导出比对 | — | 旧基线：回归前后与开工前快照**逐行一致**（`db-baseline-before.txt` vs `db-baseline-final.txt`）；新种子：重灌 → `ai_test` → `api_test` → 重灌 `02_seed.sql` → `smoke_test` → 清理 id>9 后，预约/场地/用户功能字段与重灌后基线**逐行一致**（`db-fresh-func.txt` vs `db-fresh-func-after.txt`）；当前 9 行预约（8 有效：APPROVED 3 / PENDING 2 / CANCELLED 2 / REJECTED 1 + 1 逻辑删除）、6 场地、7 用户、8 时段、id>9=0 |
| 11 | 前端联调（frontend-ai 执行，供参考） | 8081+8080 / 同源单 jar 8092 | 98 + 73 + 73 | `verify.mjs` 98/98（18:26）；最终构建 `verify-ai.mjs` 73/73（18:34）；同源单 jar+H2 新种子 `verify-ai.mjs` 73/73（出现「较忙/紧张」标签并验证详情页逐格一致）；AI 接口侧 0 失败（详见 `booking-frontend/docs/ai-integration-check.md`） |

> 说明：`tests/ai_test_result.json` 为 lead 脚本产物，当前保存的是**本地规则模式最终结果**（40/40，`AI-T38 sample_size=8`）。降级模式与 H2 模式结果分别保存在 `.tmp/ai-tests/ai_test_result_degrade.json` 与 `.tmp/ai-tests/ai_test_h2_final.log`（`.tmp` 为临时证据目录，不随交付提交）。

---

## 4. AI-01 `GET /api/ai/status`（匿名）

无 Key（本地规则）：

```json
{"code":0,"msg":"操作成功","data":{
  "mode":"local","llm_enabled":false,"model":null,"provider":"local-rules",
  "features":["parse_reservation","recommend","alternatives","qa","peak"]}}
```

配置错误 Key 时（8091，`AI_API_KEY=sk-invalid-*`、`AI_API_BASE=http://127.0.0.1:1/v1`）：

```json
{"code":0,"msg":"操作成功","data":{
  "mode":"llm","llm_enabled":true,"model":"deepseek-chat","provider":"127.0.0.1",
  "features":["parse_reservation","recommend","alternatives","qa","peak"]}}
```

- `mode=llm` 仅取决于“配置了非空 Key 且启用”，不探测 Key 是否有效（与契约“当前是本地规则还是 LLM 增强”一致）；`provider` 取 `AI_API_BASE` 的域名（`local-rules` 或 `api.deepseek.com` 等）。
- 无 Key / 未配置 `app.ai.*` 时均正常启动、不报错。

---

## 5. AI-02 `POST /api/ai/parse-reservation`（登录）

### 5.1 关键样例（真实响应摘录）

**(a) 今天下午的自习室 2 人**（18:2x 运行，今日时段已全部过期 → 自动顺延明天并写明原因；`understanding.date` 仍为今天）：

```json
POST /api/ai/parse-reservation  {"text":"帮我约今天下午的自习室，2个人"}
{"code":0,"msg":"操作成功","data":{
  "text":"帮我约今天下午的自习室，2个人","source":"local","degraded":false,"degraded_reason":null,
  "understanding":{"intent":"reserve","room_type":"自习室","room_keyword":null,"people":2,
    "date":"2026-12-15","date_text":"今天","period":"下午","slot_ids":[],"duration_hours":null,"explicit_slots":false},
  "missing":[],
  "warnings":["今天已无可预约时段（今日剩余时段均已过期或已占满），已改为推荐明天（2026-12-16）的时段"],
  "candidates":[
    {"room_id":1,"room_name":"图书馆自习室A","room_type":"自习室","room_location":"图书馆三层东侧","capacity":60,
     "date":"2026-12-16","slot_id":5,"slot_start_time":"13:00:00","slot_end_time":"14:00:00",
     "reason":"下午时段空闲，容量 60 满足 2 人"},
    {"room_id":2,"room_name":"图书馆自习室B","room_type":"自习室","room_location":"图书馆三层西侧","capacity":40,
     "date":"2026-12-16","slot_id":5,"slot_start_time":"13:00:00","slot_end_time":"14:00:00",
     "reason":"下午时段空闲，容量 40 满足 2 人"}
    /* …共 8 条：明天 slot 5~8 × 自习室 A/B，按日期→时段→场地 id 升序 */
  ],
  "follow_up":null,
  "options":{"room_types":["自习室","教室","会议室"],"dates":["2026-12-15","2026-12-16"],
    "slots":[{"slot_id":1,"start_time":"08:00:00","end_time":"09:00:00"} /* …8 个时段字典 */]},
  "need_confirm":true}}
```

**(b) 不存在的类型「羽毛球」**（不编造场地，追问 + 给出库内真实可选类型）：

```json
POST /api/ai/parse-reservation  {"text":"帮我约周三下午的羽毛球场地，2个人"}
{"code":0,"msg":"操作成功","data":{
  "understanding":{"intent":"reserve","room_type":null,"room_keyword":"羽毛球","people":2,
    "date":"2026-12-16","date_text":"周三","period":"下午","slot_ids":[],"duration_hours":null,"explicit_slots":false},
  "missing":["room_type"],"warnings":[],"candidates":[],
  "follow_up":"未找到「羽毛球」类型的场地；当前可预约的场地类型有：自习室、教室、会议室。请说明场地类型或场地名称",
  "options":{"room_types":["自习室","教室","会议室"],"dates":["2026-12-15","2026-12-16"],"slots":[/*…8*/]},
  "need_confirm":true}}
```

**(c) 超出 24 小时窗口「后天」**（不报错；`missing` 含 date；警告 + 窗口内候选）：

```json
POST /api/ai/parse-reservation  {"text":"后天下午的自习室 1个人"}
{"code":0,"msg":"操作成功","data":{
  "understanding":{"intent":"reserve","room_type":"自习室","room_keyword":null,"people":1,
    "date":"2026-12-17","date_text":"后天","period":"下午","slot_ids":[],"duration_hours":null,"explicit_slots":false},
  "missing":["date"],
  "warnings":["后天（2026-12-17）超出当前起 24 小时可预约窗口，已改推荐窗口内日期"],
  "candidates":[/* 8 条，均为 2026-12-16 下午自习室空闲格 */],
  "follow_up":"原日期超出当前起 24 小时可预约窗口，已改推荐窗口内日期；请确认日期与时段后再提交预约",
  "options":{/*…*/},"need_confirm":true}}
```

**(d) 晚上（无对应时段）**：`warnings=["系统仅开放 08:00–12:00 与 13:00–17:00，暂无晚上时段"]`、`candidates=[]`、`follow_up` 说明并建议上午/下午。

**(e) 指定场地名 + 明确时间**：`明天上午图书馆自习室A 1个人` → `room_type=自习室, room_keyword=图书馆自习室A, date=2026-12-16, period=上午`，4 条候选均为该场地上午时段；`明天下午2点到4点 教学楼202 1个人` → `slot_ids=[6,7], explicit_slots=true, duration_hours=2`，候选为 教学楼202 的 slot 6/7。

### 5.2 本地规则 17 句扩展实测（补充用例 AI-X02~AI-X18，全部通过）

| 用例 | 输入 | 解析结果（摘要） | 候选 |
| --- | --- | --- | --- |
| AI-X02 | 明天上午图书馆自习室A 2个人 | 自习室 / 图书馆自习室A / 2026-12-16 / 上午 / 2 人 | 2（该场地明天上午 slot1/2 已被种子占用，slot3/4 空闲） |
| AI-X03 | 下周三下午的会议室 5个人 | 会议室 / date=2026-12-23（越窗，warnings 说明）/ 下午 / 5 人 | 4（窗口内明天下午会议室） |
| AI-X04 | 12月20日下午的教室 3个人 | 教室 / date=2026-12-20（越窗）/ 下午 / 3 人 | 7（窗口内明天下午教室；room3 的 slot5 被种子占用） |
| AI-X05 | 2026-12-16 14:00-16:00 教学楼202 2个人 | 教室 / 教学楼202 / 2026-12-16 / slot_ids=[6,7] / explicit=true / 2 人 | 2（教学楼202 slot6/7） |
| AI-X06 | 明天下午2点 自习室 1个人 | 自习室 / 2026-12-16 / 下午 / slot_ids=[6] / explicit=true / 1 人 | 2（自习室 A/B slot6） |
| AI-X07 | 明天上午9点到11点 教学楼202 2个人 | 教室 / 教学楼202 / 2026-12-16 / 上午 / slot_ids=[2,3] / 2 人 | 2（教学楼202 slot2/3） |
| AI-X08 | 明天下午的研讨室 2个人 | 研讨室 / 2026-12-16 / 下午 / 2 人 | 0；`follow_up`=「当前没有开放中的「研讨室」场地…」 |
| AI-X09 | 帮我约明天下午的教室，两小时，3个人 | 教室 / 2026-12-16 / 下午 / 2 小时 / 3 人 | 7（教室；room3 的 slot5 被占用） |
| AI-X10 | 明天上午的图书馆自习室B 10个人 | 自习室 / 图书馆自习室B / 2026-12-16 / 上午 / 10 人 | 4（容量 40 满足） |
| AI-X11 | 明天下午自习室 100个人 | 自习室 / 2026-12-16 / 下午 / 100 人 | 0；`follow_up`=「人数 100 超过所有可用场地容量（最大 80 人）…」（新种子最大容量 80） |
| AI-X12 | 帮我预约明天15点的自习室 1个人 | 自习室 / 2026-12-16 / slot_ids=[7] / explicit=true / 1 人 | 2（自习室 A/B slot7） |
| AI-X13 | 周日 上午 自习室 | 自习室 / date=2026-12-20（越窗）/ 上午 | 6（窗口内明天上午；room1 的 slot1/2 被占用） |
| AI-X14 | 明天中午的教室 2个人 | 教室 / 2026-12-16 / 中午 / 2 人 | 0；warnings=「…暂无中午时段」，`follow_up` 说明 |
| AI-X15 | 明天下午的教室 1个人 | 教室 / 2026-12-16 / 下午 / 1 人 | 7（均为教室；room3 的 slot5 被占用） |
| AI-X16 | 帮我约明天下午的羽毛球场地 2个人 | room_type=null / room_keyword=羽毛球 / 2026-12-16 / 下午 / 2 人 | 0；`missing=["room_type"]`、`follow_up` 追问、`options.room_types` 真实类型 |
| AI-X17 | 今天下午 自习室 | 自习室 / date=2026-12-15 / 下午 | 8（顺延明天，warnings 含「今天已无可预约时段…」） |
| AI-X18 | 帮我约自习室 | 自习室 / date=null / `missing=["date"]` | 8（窗口内候选）；`follow_up` 提示确认日期 |

**候选真实性校验**：对上述每条候选逐一调用 `GET /api/rooms/{roomId}/matrix?date=` 复核：候选格状态均为 `free`/`mine`；`slot_start_time` 与 `/api/slots` 字典一致；开始时间落在 `(now, now+24h]`；候选日期均在今天/明天；`capacity ≥ people`；类型/指定场地与预期一致；排序为日期→时段→场地 id；最多 8 条。**全部通过**（0 problems）。
> 上表候选数为**新种子（18:35 重灌）**实测（`ai_extra_fresh_seed.log`，76/76）；旧遗留基线下明天无种子占用，部分句子候选数略多（X02=4、X04=8、X09=8、X13=8、X15=8 等，见 `ai_extra_final.log`），校验逻辑相同、两次均全过。

**契约细节**：`options.room_types` 为「当前 OPEN 且未删除场地」推断出的真实类型（当前库：自习室/教室/会议室；已下线/关闭的“实验楼研讨室”不列入）；`options.dates=[今天,明天]`；`options.slots` 为 8 个启用时段字典。`need_confirm` 恒为 `true`，本接口**只读库、不写预约**。

---

## 6. AI-03 `POST /api/ai/recommend`（登录）

### 6.1 评分实现（严格按契约 §2 AI-03）

- 类型匹配 `+30`（无类型要求不加）；容量满足（≥people）`+20`，容量富余合理（≤ people×3）再 `+5`，容量不足**直接排除**；时段符合 `period` `+15`；当前占用率 `rate=occupied/rooms`：`空闲`（rate<0.3）`+10`、`较忙`（0.3≤rate<0.6）`+0`、`紧张`（rate≥0.6）`−5`；同分按 `slot_id`、`room_id` 升序；最多 8 条；`reasons` 逐条由实际命中条件生成（不写死）。
- 候选只来自真实空闲格：场地 OPEN 且未删除、窗口 `(now, now+24h]`、`countActiveOccupied=0`。
- 日期策略：`date` 缺省 → 今天优先、今天无可约再看明天；`date` 传入且为今天/明天但该日无可约 → 顺延到另一窗口日，`warnings` 写明；`date` 非今天/明天 → 1004；格式非法 → 1001；`people<1` → 1001。
- `source` 恒为 `local`、`degraded=false`（recommend 始终本地计算，不调用 LLM）。

### 6.2 实测

**(a) 今天下午 2 人**（18:2x 今日已无时段 → 顺延明天；响应 `date=2026-12-16`、`query.date=2026-12-15`；8 条均下午、score=45、理由为实际命中项）：

```json
POST /api/ai/recommend  {"date":"2026-12-15","people":2,"period":"下午"}
{"code":0,"msg":"操作成功","data":{
  "date":"2026-12-16","source":"local","degraded":false,"degraded_reason":null,
  "query":{"date":"2026-12-15","room_type":null,"people":2,"period":"下午"},
  "recommendations":[
    {"rank":1,"room_id":1,"room_name":"图书馆自习室A","room_type":"自习室","room_location":"图书馆三层东侧","capacity":60,
     "slot_id":5,"slot_start_time":"13:00:00","slot_end_time":"14:00:00","score":45,
     "reasons":["容量 60 满足 2 人","下午时段空闲","该时段当前占用率低"],"peak_label":"空闲"},
    {"rank":2,"room_id":2,"room_name":"图书馆自习室B","capacity":40,"slot_id":5, /* score=45 */},
    {"rank":3,"room_id":4,"room_name":"教学楼202","room_type":"教室","capacity":50,"slot_id":5, /* score=45 */},
    {"rank":4,"room_id":5,"room_name":"学生活动中心会议室","room_type":"会议室","capacity":20,"slot_id":5, /* score=45 */},
    {"rank":5,"room_id":1,"room_name":"图书馆自习室A","slot_id":6,"slot_start_time":"14:00:00", /* score=45 */},
    {"rank":6,"room_id":2,"room_name":"图书馆自习室B","slot_id":6, /* score=45 */},
    {"rank":7,"room_id":3,"room_name":"教学楼101","room_type":"教室","capacity":80,"slot_id":6,"slot_start_time":"14:00:00", /* score=45 */},
    {"rank":8,"room_id":4,"room_name":"教学楼202","slot_id":6,"slot_start_time":"14:00:00", /* score=45 */}
  ],
  "summary":"为你推荐 8 个符合条件的时段",
  "warnings":["今天已无可预约时段（今日剩余时段均已过期或已占满），已为你推荐明天（2026-12-16）的时段"],
  "need_confirm":true}}
```

> 新种子下明天（12-16）已有 4 条有效占用：room1 slot1/slot2、room3 slot4/slot5，故 13:00 时段 room3 不出现；8 条同分（45）按 `slot_id`→`room_id` 升序。旧遗留基线（12-16 无种子占用）下前 8 条为 slot5 全部 5 间场地 + slot6 的 room1/2/3（`弘毅教学楼E--301`）。两次均 8 条、全部下午、`slot_start_time ≥ 13:00:00`。

**(b) 人数 999 超容量**（新种子最大容量 80）：`recommendations=[]`、`warnings=["人数 999 超过最大容量 80"]`、`summary` 提示调整条件；`date=2026-12-15`（保持请求日期）、`query.people=999`。

**(c) 其他场景**（补充用例）：

| 用例 | 请求 | 结果 |
| --- | --- | --- |
| AI-X26 | `{"room_type":"会议室","people":5,"period":"下午"}` | date 缺省→今天无可约→顺延明天；8 条全部「学生活动中心会议室」（4 条下午 score=75、4 条上午 score=60）；风险提示说明顺延 |
| AI-X27 | `{"date":"明天","room_type":"教室","people":3}` | 8 条全部教室、容量≥3、score 降序且同分按 slot_id→room_id 升序；理由含「容量 60 满足 3 人」等 |
| AI-X28 | `{"date":"明天","people":20,"period":"上午"}` | 命中「容量富余合理（40 人）」+5（如 图书馆自习室B；40/50/60/20 人场地均 ≤ people×3=60）；理由：容量/富余/时段/占用率 |
| AI-X29 | `{"date":"明天","room_type":"羽毛球"}` | 空推荐 + warning「库内没有类型为「羽毛球」的场地，可选类型：自习室、教室、会议室」 |
| AI-X30 | `{"date":"明天","room_type":"研讨室"}` | 空推荐 + warning（当前无开放研讨室） |
| AI-X31 | `{"date":"明天","period":"晚上"}` | 空推荐 + warning「系统仅开放 08:00–12:00 与 13:00–17:00，暂无晚上时段」 |
| AI-X32 | `{"date":"明天","people":200}` | 空推荐 + warning「人数 200 超过最大容量 80」（新种子最大容量 80；旧基线为 60） |
| AI-X33/34 | `date=2026-12-20` / `今天+5` | 1004「只能预约当前起 24 小时内的时段」 |
| AI-X35/36 | `date=not-a-date` / 注入串 | 1001「date：日期格式必须为 yyyy-MM-dd」 |
| AI-X37/38 | `people=-1` / `people="abc"` | 1001（人数必须大于 0 / 请求体格式不正确） |
| AI-X39/40 | `date=明天, people=1` | 响应 `date=明天`、`query.date=明天`、`source=local`、`degraded=false`、`need_confirm=true` |
| AI-X41 | 无 token | HTTP 401 / code 1002 |

**软偏好说明（与契约评分一致）**：`room_type` 与 `period` 是**加分项**而非硬过滤（契约只规定“容量不足直接排除”）；当指定类型/时段的可约格足够 8 条时，前 8 条均为匹配项（如 自习室/教室/会议室 场景）；当匹配格不足 8 条时，允许低分兜底项补足（如 `会议室 5 人 下午` 共 8 条 = 4 条下午 + 4 条上午，score 75/60）；匹配格为 0 时可由其他场地兜底。`room_type` 为库内不存在的类型、`period` 为晚上/中午、或 `people` 超过最大容量时直接给空结果 + 警告。

---

## 7. AI-04 `POST /api/ai/alternatives`（登录）

### 7.1 冲突判定顺序与替代生成规则

判定顺序：场地不存在/未开放 → `ROOM_UNAVAILABLE`；时段不存在/未启用 → `SLOT_NOT_FOUND`；日期不在今天/明天或时段开始时间 > now+24h → `DATE_OUT_OF_RANGE`；时段开始时间 ≤ now → `EXPIRED`；该格已被有效占用 → `SLOT_OCCUPIED`；否则 → `NONE`（`warnings` 提示可直接预约）。与 `POST /api/reservations` 的校验顺序/文案一致，**未修改预约接口**。

替代生成（仅 `SLOT_OCCUPIED` / `EXPIRED` 触发；全部真实空闲格 + 窗口过滤 + 排除冲突格）：

- `same_room_other_slots`：同场地、同日期，`slot_id` 距离 1（±1）优先，再距离 2 补足，最多 3 条；reason=`同场地相邻空档`。
- `other_rooms_same_slot`：其他场地、同日期同时段，优先同类型、容量最接近，最多 3 条；reason=`同类型其他场地同时段空闲` / `其他场地同时段空闲`。
- `other_rooms_other_slots`：其他场地、同日期相邻时段（距离 1 再 2），按同类型→容量相近选择，最多 2 条；reason=`同类型其他场地相邻时段空闲` / `其他场地相邻时段空闲`。
- 三个列表最终均按 `slot_date` 升序、`slot_id`、`room_id` 排序；`summary` 汇总数量或说明原因。
- `NONE`：三个列表为空、`warnings=["该时段当前可预约，可直接提交预约"]`、`summary="该时段当前可预约，无需替代方案"`。
- `ROOM_UNAVAILABLE` / `SLOT_NOT_FOUND` / `DATE_OUT_OF_RANGE`：列表为空 + `warnings` 说明原因 + `summary` 提示；字段缺失/格式非法 → 1001。

### 7.2 实测

**(a) 占用冲突 SLOT_OCCUPIED**（临时用 student01 预约 room1/2026-12-16/slot1，student02 调用 alternatives；采完即取消并清理）：

```json
POST /api/ai/alternatives  {"room_id":1,"slot_date":"2026-12-16","slot_id":1}
{"code":0,"msg":"操作成功","data":{
  "conflict":{"reason":"SLOT_OCCUPIED","reason_text":"该时段已被预约，请换一个时段",
    "room_id":1,"room_name":"图书馆自习室A","slot_date":"2026-12-16","slot_id":1,
    "slot_start_time":"08:00:00","slot_end_time":"09:00:00"},
  "same_room_other_slots":[
    {"room_id":1,"room_name":"图书馆自习室A","room_type":"自习室","room_location":"图书馆三层东侧","capacity":60,
     "slot_date":"2026-12-16","slot_id":2,"slot_start_time":"09:00:00","slot_end_time":"10:00:00","reason":"同场地相邻空档"},
    {"room_id":1,"room_name":"图书馆自习室A", /* slot 3 */ "reason":"同场地相邻空档"}],
  "other_rooms_same_slot":[
    {"room_id":2,"room_name":"图书馆自习室B","room_type":"自习室","capacity":40,"slot_id":1,"reason":"同类型其他场地同时段空闲"},
    {"room_id":3,"room_name":"弘毅教学楼E--301","room_type":"教室","capacity":60,"slot_id":1,"reason":"其他场地同时段空闲"},
    {"room_id":4,"room_name":"教学楼202","room_type":"教室","capacity":50,"slot_id":1,"reason":"其他场地同时段空闲"}],
  "other_rooms_other_slots":[
    {"room_id":2,"room_name":"图书馆自习室B","slot_id":2,"reason":"同类型其他场地相邻时段空闲"},
    {"room_id":3,"room_name":"弘毅教学楼E--301","slot_id":2,"reason":"其他场地相邻时段空闲"}],
  "warnings":[],
  "summary":"已为你找到 7 个可替代时段"}}
```

> 说明：`same_room_other_slots` 在冲突 slot=1 时为 slot2（距离 1）、slot3（距离 2）；若冲突 slot 在中间且 ±1 均被占，会按距离 2 补足到最多 3 条。该样例采自旧遗留基线（当时 12-16 无种子占用）；`ai_test.py AI-T20` 在冲突 slot=3 场景下（旧基线、H2 新种子、MySQL 新种子三次运行）均返回 `same_room=2, other_same=3, other_other=2`（共 7 条），结构/数量口径一致。

**(b) NONE**（空闲格调用，见 `AI-T21`/`AI-X47`）：`conflict.reason=NONE`、`warnings=["该时段当前可预约，可直接提交预约"]`、三列表为空、`summary="该时段当前可预约，无需替代方案"`。

**(c) 其他冲突原因**（以下均为 `code=0` + 明确 `conflict.reason`，不抛 500）：

| 场景 | 请求 | 结果 |
| --- | --- | --- |
| 场地不存在 | `{"room_id":99999,"slot_date":"2026-12-16","slot_id":1}` | `ROOM_UNAVAILABLE` / `reason_text=场地不存在或已下线` / `warnings=[…]` / `summary=场地不存在或未开放，无法生成替代方案` |
| 场地已下线 | `{"room_id":6,...}` | `ROOM_UNAVAILABLE` / `场地不存在或已下线` |
| 时段不存在 | `{"room_id":1,"slot_date":"2026-12-16","slot_id":999}` | `SLOT_NOT_FOUND` / `时段不存在` |
| 日期超窗（后天） | `{"room_id":1,"slot_date":"2026-12-17","slot_id":1}` | `DATE_OUT_OF_RANGE` / `只能预约当前起 24 小时内的时段` / 三列表为空 |
| 已过期（今天已过时段） | `{"room_id":1,"slot_date":"2026-12-15","slot_id":1}` | `EXPIRED` / `该时段已过期，请选择后面的时段` / 当天无其他空闲 → 三列表为空 + `summary` 说明 |
| 缺失字段/格式非法/注入串/room_id 非数字 | 缺 `room_id`/`slot_id`/`slot_date`、`slot_date=bad-date`、`slot_date=2026-12-16' OR '1'='1`、`room_id="abc"` | 1001（`room_id：不能为空`/`slot_id：不能为空`/`slot_date：不能为空`/`slot_date：日期格式必须为 yyyy-MM-dd`/`请求体格式不正确，应为合法的 JSON`） |
| 未登录 | 无 token | HTTP 401 / code 1002 |

---

## 8. AI-05 `POST /api/ai/qa`（匿名）

### 8.1 FAQ 与检索实现

- `ai/faq.json` **15 条**，覆盖契约要求：24 小时窗口；每日 8 时段；预约流程（提交→待审批→通过/拒绝）；拒绝/取消释放；学生/管理员权限；管理员审批/强制取消；场地新增/编辑/下线；密码与登录（BCrypt、Token 2 小时）；隐私（矩阵不显示他人姓名学号）；并发防重复（唯一索引）；取消需原因；演示账号（脱敏，**口令不写进答案**）；数据重置；联系管理员/反馈。
- 检索：`关键词命中数×0.30`（封顶 0.90）+ `中文二元组重合率×0.50`；归一化（小写、仅保留中文/字母/数字）；Top3 按 score 降序；最高分 `< 0.40` → 未匹配（`matched=[]`，返回未找到说明 + 3 条热门建议）。阈值经离线调优（相关问法 ≥0.5，无关问法 <0.4；“火星上有没有自习室？”“今天天气怎么样？”均不误命中）。
- `matched[].source` 为 FAQ 事实出处（SRS 章节 / 接口契约编号 / 实现位置）；`suggestions` 为热门问题 3 条（排除已命中项后补齐）。
- LLM 增强：仅配置 Key 且命中 FAQ 时调用；Top3 FAQ 作为 system prompt 的“唯一事实来源”，要求简洁回答并标注出处；失败/超时 → 本地 FAQ 原文答案 + `degraded=true` + `degraded_reason`。未命中 FAQ 时不做 LLM 调用（避免无依据生成），返回未匹配引导。

### 8.2 实测（lead 10 问 + 补充 8 问 + 未匹配，全部通过）

| 用例 | 问题 | 命中 Top1 | 答案要点（实际响应） |
| --- | --- | --- | --- |
| AI-T25 | 预约可以提前多久？ | `faq-24h-window` (1.0) | 当前时间起 24 小时内、按时刻、今天/明天、超窗 1004 |
| AI-T26 | 取消预约后，时段会释放吗？ | `faq-cancel-release` (1.0) | 「我的预约」可取消；`occupancy_marker` 置 NULL、释放、可重新预约；CANCELLED/REJECTED |
| AI-T27 | 管理员审批后状态怎么变？ | `faq-approve` (1.0) | 通过→APPROVED；拒绝→REJECTED 并置 NULL 释放；非待审批→1004 |
| AI-T28 | 学生可以审批预约吗？ | `faq-student-approve` (1.0) | 不可以；仅 ADMIN；学生调用返回 1003/HTTP 403 |
| AI-T29 | 同一时段会被重复预约吗？ | `faq-duplicate` (1.0) | 不会；`uk_reservation_active_slot` + occupancy_marker；并发仅 1 成功，其余 1004 |
| AI-T30 | 登录多久会过期？ | `faq-login` (1.0) | Token 2 小时；过期/无效返回 1002；BCrypt 哈希、不返回 password_hash |
| AI-T31 | 矩阵里能看到别人的姓名和学号吗？ | `faq-privacy` (1.0) | 不会；taken 不返回姓名/学号/userId；仅 mine 返回详情 |
| AI-T32 | 每天有哪些时段？ | `faq-slots` (1.0) | 8 段：上午 08:00–12:00（slot1-4）、下午 13:00–17:00（slot5-8）；晚上/中午不开放 |
| AI-T33 | 怎么新增场地？ | `faq-room-manage` (1.0) | 管理员「场地管理」新增/编辑/下线；下线后不可预约；类型由名称推断 |
| AI-T34 | 演示账号的密码是什么？ | `faq-demo-accounts` (1.0) | admin + student01~05；初始口令为统一演示口令；**不展示口令明文**（答案含“演示/口令”，满足用例关键词同时遵守脱敏要求） |
| AI-X55 | 预约后多久审批？ | `faq-flow` (0.93) | 提交→PENDING→审批通过 APPROVED/拒绝 REJECTED；仅待审批可审批 |
| AI-X56 | 管理员可以强制取消吗？ | `faq-cancel-reason` (1.0) | 可强制取消；未填原因默认补「管理员强制取消」；学生未填默认「学生主动取消」 |
| AI-X57 | 密码是怎么保存的？ | `faq-login` (0.80) | BCrypt 加盐哈希、不存明文 |
| AI-X58 | 演示数据怎么重置？ | `faq-data-reset` (1.0) | demo 每次启动重建 H2；MySQL 重新执行 `sql/01_schema.sql`+`02_seed.sql` |
| AI-X59 | 如何联系管理员？ | `faq-contact` (1.0) | 系统内联系管理员 / README 反馈渠道 / 重启并查看日志 |
| AI-X60 | 场地怎么下线？ | `faq-room-manage` (0.90) | 场地管理页下线（逻辑删除 deleted=1） |
| AI-X61 | 学生和管理员分别能做什么？ | `faq-roles` (1.0) | 学生：浏览/预约/取消自己的；管理员：全部预约/审批/强制取消/场地/用户 |
| AI-X62 | 怎么取消预约？ | `faq-cancel-release` (0.50) | 「我的预约」页可取消自己的预约（管理员可强制取消）…释放逻辑 |
| AI-X63 | 火星上有没有自习室？ | 未匹配 | `matched=[]`、`answer` 说明未找到、`suggestions` 3 条 |
| AI-X64 | 今天天气怎么样？ | 未匹配 | 不误命中 |
| AI-X65/66/67 | 300 字 / 301 字 / 空问题 | — | 300 字正常返回 0；301 字与空 → 1001 |
| AI-X68 | `'; DROP TABLE t_user; --` | 未匹配 | code=0、表完好（固定 FAQ 检索，无 SQL 拼接） |
| AI-X69 | 预约可以提前多久？（无 token） | `faq-24h-window` | 匿名可访问，`source=local, degraded=false` |

**未匹配响应样例**：

```json
POST /api/ai/qa  {"question":"火星上有没有自习室？"}
{"code":0,"msg":"操作成功","data":{
  "answer":"抱歉，我暂时没有找到与该问题匹配的规则说明。你可以换一种问法，或从下面的常见问题中选择；如需人工帮助，请联系系统管理员，或通过项目 README / 演示环境说明中的反馈渠道反馈。",
  "source":"local","degraded":false,"degraded_reason":null,"matched":[],
  "suggestions":["预约可以提前多久？可以预约今天还是明天的时段？","管理员审批后预约状态会怎么变化？","同一时段会被重复预约吗？"]}}
```

**降级实测**（8091）：`AI-T25`/`AI-T26` 等 10 问均 `degraded=true, source=local`，答案仍为本地 FAQ 原文、`matched` 正常；`degraded_reason=llm_error`（错误 Key/不可达）；超时探针为 `llm_timeout`。

---

## 9. AI-06 `GET /api/ai/peak?date=yyyy-MM-dd`（匿名）

### 9.1 统计口径（全部来自库内真实数据，不伪造历史）

- `rooms` = 当前 `OPEN` 且 `deleted=0` 的场地数（当前 5）；`occupied` = 该日期该时段 `deleted=0 AND occupancy_marker=1 AND status IN ('PENDING','APPROVED')` 的行数；`rate = occupied / rooms`；`label`：`rate≥0.6`→`紧张`、`≥0.3`→`较忙`、否则`空闲`；`tip="当前 {occupied}/{rooms} 场地被占用"`。
- 历史统计：`t_reservation` 全量 `deleted=0`；`sample_size` = 全量未删除预约行数；按「星期几 + slot_id」聚合；历史占用率 = 该星期几该时段行数 ÷（当前开放场地数 × 该星期几在库内出现的日期数），上限 1；排序：占用率降序→行数降序→星期几→slot_id。
- `tips`：样本 ≥5 时取前 2 条；样本 1~4 时仅 1 条并强调「样本较少」；样本 0 时 `tips=[]`、`weekday_hint="暂无历史数据"`。每条 tips 必写样本数。`weekday_hint` = 最高项「周X HH:mm-HH:mm 历史占用率最高（样本 N 条）」。
- 日期：缺省今天；仅今天/明天；格式非法 → 1001；非今天/明天 → 1004「只能预约当前起 24 小时内的时段」。
- 实现说明：不使用数据库 `DAYOFWEEK()`（MySQL 与 H2 返回/取值不同），SQL 只做可移植的 `GROUP BY slot_date, slot_id`，星期几在 Java 侧由 `slot_date` 计算。

### 9.2 实测

**(a) 新种子基线（8 条有效预约 + 1 条逻辑删除；18:37 重灌后）**，`GET /api/ai/peak?date=2026-12-15`：

```json
{"code":0,"msg":"操作成功","data":{
  "date":"2026-12-15","sample_size":8,
  "disclaimer":"统计基于库内现有 8 条预约记录（演示数据），样本较少，仅供参考；不代表长期规律。",
  "slots":[
    {"slot_id":1,"start_time":"08:00:00","end_time":"09:00:00","label":"空闲","occupied":1,"rooms":5,"rate":0.2,"tip":"当前 1/5 场地被占用"},
    {"slot_id":2, /* … occupied=0, rate=0.0, tip="当前 0/5 场地被占用" */},
    /* …共 8 个时段；新种子今日 08:00 有 id9 APPROVED 占用 1 格 → 0.2，仍低于 0.3 故标签「空闲」 */
    {"slot_id":8,"start_time":"16:00:00","end_time":"17:00:00","label":"空闲","occupied":0,"rooms":5,"rate":0.0,"tip":"当前 0/5 场地被占用"}],
  "tips":[
    "周三 08:00-09:00 在历史记录中相对紧张（样本 8 条，仅供参考），建议提前预约。",
    "周二 08:00-09:00 历史预约也较集中（样本 8 条，仅供参考）。"],
  "weekday_hint":"周三 08:00-09:00 历史占用率最高（样本 8 条）"}}
```

> 新种子 8 条：2026-12-16（周三）7 条、2026-12-15（周二）1 条；周三 08:00-09:00 有 2 条（id1 PENDING + id3 REJECTED）→ 历史占用率 2/(5×1)=0.4；其余 1 条组 0.2（tie-break：占用率→行数→星期几→slot_id，故第二条为 周二 08:00-09:00）。今日 08:00-09:00 当前占用 1/5=0.2（id9），标签仍「空闲」。
> 旧遗留基线（开工时 12-14/12-13 数据）下同一接口为 `sample_size=8`、今日全 0、`tips=["周一 08:00-09:00…","周一 09:00-10:00…"]`——统计随库内真实数据变化。`sample_size` 为实时值：若存在额外未删除测试预约（含已取消未 `DELETE` 行）会如实变为 9、24 等——`AI-T38` 只断言存在且与声明一致，不限固定值。

**(b) 其他用例**：`peak` 不传 date → 今天；`date=2026-12-17` → 1004；`date=not-a-date` / 注入串 / `2026-13-40` → 1001；均通过（AI-T38~T41、AI-X70~X74）。

**(c) H2 demo 实测**（8092，`ai_test.py` 40/40）：H2 种子日期为“今天/明天”，`AI-T38` 返回 `sample_size=9`（含 T20 临时预约 1 条）、`rate=[0.2, 0.0, …]`（今天 08:00 有 1 条 APPROVED 占用 → 1/5=0.2，标签仍为「空闲」）；说明新聚合 SQL 在 H2 MySQL 模式下可正常执行，且当前占用率真实反映库内占用。

---

## 10. 权限、校验、注入与限流

| 项 | 实测 | 结果 |
| --- | --- | --- |
| 匿名 | `GET /api/ai/status`、`POST /api/ai/qa`、`GET /api/ai/peak` 无 token | 200 / code=0 |
| 必须登录 | `POST /api/ai/parse-reservation`、`/recommend`、`/alternatives` 无 token；无 token/伪造 token | HTTP 401 + code=1002（拦截器）；`AI-T12/19/23`、`AI-X24/41/54` |
| token 失效 | 拦截器沿用既有 JWT 校验（2 小时）；匿名接口容忍无效 token | 未改动 |
| 文本长度 | `text` / `question`：1–300 正常；0/空白/缺失 → 1001；301 → 1001 | `AI-T10/11/36`、`AI-X19~X22/65~X67` |
| 日期/参数 | `date`/`slot_date` 格式非法 → 1001；超今天/明天 → 1004；`people<1` → 1001；`room_id`/`slot_id`/`slot_date` 缺失 → 1001；`room_id` 非数字 → 1001；非法 JSON → 1001；错误 Content-Type → 1001（全局处理器） | 全部通过 |
| 注入串 | parse 文本、qa 问题、peak/alternatives 的 date 参数均含 `'; DROP TABLE …` / `' OR '1'='1` | 均返回 0/1001，表数据完好（`rooms=5`），无 SQL 拼接；参数化/内存解析 |
| 限流 | `qa` 同一 IP（X-Forwarded-For 独立桶）1 分钟内第 21 次；`parse` 同一 userId（student05 独立桶）1 分钟内第 21 次 | 前 20 次 code=0，第 21 次 code=1004 `请求过于频繁，请稍后再试`（`AI-X75/X76`） |
| 限流维度 | parse 按登录 `userId`；qa 按客户端 IP（`X-Forwarded-For` 首段 → `X-Real-IP` → `remoteAddr`，截断 64 字符）；各 20 次/分钟，互不合计 | 实测符合；单机内存计数（演示环境单用户/有限并发边界，见 specs §4） |
| 误限流风险 | 仅对 parse/qa 限流；recommend/alternatives/peak/status 不限流 | 实测大量 recommend/peak 调用不受影响 |

---

## 11. LLM 可选增强与降级（契约 §3）

| 场景 | 配置 | 实测结果 |
| --- | --- | --- |
| 无 Key（默认） | `AI_API_KEY=`（空），其余 `app.ai.*` 走默认值 | 不发任何外部请求；`status` → `mode=local, llm_enabled=false, model=null, provider=local-rules`；parse/qa `source=local, degraded=false, degraded_reason=null`；40/40 |
| 错误 Key + 不可达 base | 8091，`AI_API_KEY=sk-invalid-*`、`AI_API_BASE=http://127.0.0.1:1/v1` | `status` → `mode=llm, llm_enabled=true, model=deepseek-chat, provider=127.0.0.1`；每次调用快速失败 → parse/qa `source=local, degraded=true, degraded_reason=llm_error`、本地候选/答案完整；**40/40**，无 5000 |
| 调用超时 | 8091，`AI_API_BASE=http://192.0.2.1:81/v1`、`AI_TIMEOUT_MS=2000` | parse 2.08s / qa 2.03s，`code=0, degraded=true, reason=llm_timeout, source=local`；候选 8 条 / 本地答案完整；不阻塞过久 |
| HTTP 非 2xx / 响应缺 `choices[0].message.content` / 网络异常 | 代码路径（`LlmClient`） | 统一 `llm_error`；日志仅打 `http/provider/model/costMs`，不打 Key/请求体 |
| LLM 输出非法（parse） | 代码路径（`ParseService#validateLlmOutput`） | 校验失败 → `degraded=true, degraded_reason=llm_invalid_output`，回退本地规则结果：日期须 `yyyy-MM-dd` 且仅今天/明天；`slot_ids` 必须为真实启用时段；`room_type` 须为系统类型词；`room_keyword` 匹配真实 OPEN 场地才锁定，否则不编造（类型已定时忽略不存在的场地名）；类型/数值范围校验；空对象/非法 JSON 均判失败 |
| LLM 输出非法（qa） | 代码路径（`FaqService`） | 空内容/取不到 → `degraded=true, reason=llm_invalid_output`，回退本地 FAQ 原文；非空内容剥离围栏后作为答案，`source=llm` |
| LLM 成功路径 | 需真实 Key / 可用 LLM 服务 | **本次环境无可用真实 Key，未做端到端成功调用验证**；代码按 OpenAI 兼容 `/chat/completions` 实现并已覆盖失败/超时/非法输出/无 Key 全部降级路径；若演示需要展示 `source=llm`，请在联调时配置真实 Key 并验证一次（`AI_TIMEOUT_MS` 建议 8000） |
| 适用范围 | — | 仅 parse / qa 调用 LLM；`recommend` / `alternatives` / `peak` **始终本地计算**（`source=local, degraded=false`） |
| 无 Key 的 `degraded` 语义 | — | 实现为 `degraded=false, degraded_reason=null`（无 Key 视为正常本地模式，与 `AI-01 status` 的 local 模式、`tests/ai_test.py AI-T14` 的期望一致；`no_api_key` 常量保留但不会出现在响应中）。注意契约 §2 AI-02 的文字把“无 Key”列在 `degraded=true` 的括号内，与 AI-05“无 Key 时 source=local”及 lead 验收用例存在表述冲突；**本实现以验收用例与“无 Key=正常本地模式”为准**，如需改为 `degraded=true/no_api_key` 仅需在 `ParseService`/`FaqService` 分支加一行标记，请 lead 定夺（建议保持现状） |

---

## 12. 旧接口回归（19 个接口未被改动逻辑）

| 回归脚本 | 结果 | 说明 |
| --- | --- | --- |
| `booking-backend/scripts/smoke_test.py`（旧基线 & 新种子各一次） | **64/64 通过** | 覆盖认证、场地 CRUD、时段/矩阵、预约/审批/拒绝/取消、用户、统计等；`smoke-raw.json` 已刷新。运行产生的临时场地/用户/预约已按 id 清理 |
| `实验十三-核心功能编码与联调/scripts/api_test.py`（**旧遗留基线**，18:30） | 49/52 | 失败 T32b + T39 + T40（T39/T40 因旧基线 id=5 已是 APPROVED；见下） |
| `api_test.py`（**重灌新种子**，18:37） | **51/52** | 仅 T32b 失败（时段性，见下）；T39/T40 通过（id=5 为 PENDING）；其余 49 项全过 |

**失败项根因（均非回归；AI 改动仅为新增包 + 只读 Mapper 方法 + 白名单）：**

1. **T39 / T40（种子 id=5 审批状态）**：旧遗留基线中 id=5 已是 `APPROVED`（`review_time=2026-12-14 08:46:58`，12-14 的既有数据；id=1 亦为 APPROVED；`sql/02_seed.sql` 文本期望 PENDING）。`POST /api/reservations/5/reject` 返回 1004「只有待审批的预约可以审批」→ T39 失败；T40 因 id=5 非 REJECTED 失败。**本次未改 id=1~9 任何字段**（旧基线快照逐行一致）。**重灌新种子后复测：T39/T40 均通过（51/52）**——证实失败仅由旧基线状态导致；重灌后 T39 将 id=5 置为 REJECTED，已用 `02_seed.sql` 再次重灌还原为 PENDING。
2. **T32b（“明天 slot8 超出 24 小时窗口”期望）**：脚本在 18:30/18:37 运行，“明天=2026-12-16，slot8=16:00-17:00”，此时 `now+24h = 2026-12-16 18:3x`，16:00 仍**在窗口内**，故预约成功（旧基线 id=65 / 新种子 id=12，均为 PENDING）而非返回 400；该断言只在 `now < 16:00`（白天运行）时成立。既有 `ReservationService`/矩阵窗口逻辑未改（`(now, now+24h]` 时刻级，`AI-*` 复用同一口径），建议白天运行该旧脚本或更新其用例数据。
3. 其余 49 项（含权限、24h 越窗（后天）、过期时段、唯一索引冲突、审批/拒绝/取消、隐私矩阵、CORS、Token 2h、DATETIME 格式等）全部通过，说明 19 个旧接口行为无回归。

> 备注：`api_test.py` 运行会先 `DELETE` id>9 预约/场地/用户并创建临时数据、且 T39 会拒绝 id=5；每次运行后均已清理全部临时数据并核对功能字段基线（旧基线一次、新种子重灌一次）。`experiment13/docs/api_test_result.json` 为该脚本自动写入的产物（lead 侧文件；当前为 18:37 新种子 51/52 结果）。

---

## 13. 数据清理与基线核对

**（一）旧遗留基线阶段（18:13~18:35）**

- 开工前快照：`.tmp/ai-tests/db-baseline-before.txt`（预约 9 行含 1 逻辑删除、场地 6 行、用户 7 行；id1/2/5/6/9 APPROVED、id3 REJECTED、id4/7 CANCELLED、id8 逻辑删除；日期 12-14/12-13；room3=弘毅教学楼E--301/60）。
- 测试期间仅创建/清理 `id>9` 的预约、`id>6` 的场地、`id>7` 的用户；**未修改种子 id=1~9 的任何字段**（id=5 在开工前即 APPROVED，旧基线上 T39 拒绝未成功，故未改动它）。
- 清理 SQL（与旧脚本同口径，每次回归后执行）：
  ```sql
  DELETE FROM t_reservation WHERE id > 9;
  DELETE FROM t_room WHERE id > 6;
  DELETE FROM t_user WHERE id > 7;
  ```
- 旧基线核对：`db-baseline-final.txt` 与 `db-baseline-before.txt` **逐行一致**（`FINAL_BASELINE_IDENTICAL`）；frontend-ai 18:34 复跑 verify-ai 后也自行清理，我复核 extra=0、逐行一致。
- 备注：`tests/ai_test.py` 内置 MySQL 清理逻辑依赖 `DB_PASSWORD` 环境变量或工程根 `.env`（默认无 `.env` 时 `cleanup_artifacts` 会打印 `cleanup skipped` 并跳过）；跳过时 T20 的临时预约会留在库内，使 `AI-T38 sample_size` 由 8 变 9（不影响其断言）。我在最终验证时通过 `DB_PASSWORD` 环境变量让清理生效。

**（二）重灌新种子阶段（18:35 之后，当前状态）**

- 收尾阶段环境已按 `sql/01_schema.sql`+`sql/02_seed.sql` 重灌（`scripts/db_init.ps1` 同口径）：id1/5 PENDING、id2/6/9 APPROVED、id3 REJECTED、id4/7 CANCELLED、id8 逻辑删除；日期 今天=12-15 / 明天=12-16；场地 id=3=教学楼101/80。重灌后快照：`db-baseline-fresh.txt`。
- 在新种子上复测并再次清理：
  1. `ai_test.py`（带 `DB_PASSWORD`）→ 40/40；其内置清理删除 id>9，`sample_size=8`；
  2. `api_test.py` → 51/52（仅 T32b；T39 将 id=5 置 REJECTED），产生 id>9 预约/场地/用户；
  3. 再次执行 `02_seed.sql`（`SOURCE`，ASCII 临时路径）还原种子基线（id=5 恢复 PENDING）；
  4. `smoke_test.py` → 64/64；随后执行上面的清理 SQL 删除 id>9/rooms>6/users>7；
  5. 核对：`db-fresh-func.txt`（重灌后功能字段）与 `db-fresh-func-after.txt`（全部复测+清理后）**逐行一致**（`FRESH_BASELINE_IDENTICAL`）。
- **当前 DB 状态**：`t_reservation` 9 行（`id>9=0`；deleted=0 共 8 行：APPROVED 3 / PENDING 2 / CANCELLED 2 / REJECTED 1；另 1 行逻辑删除）、`t_room` 6 行（`id>6=0`，5 开放 + 1 下线）、`t_user` 7 行（`id>7=0`）、`t_slot` 8 行；`/api/ai/peak` `sample_size=8`、今日 08:00 `occupied=1, rate=0.2`。种子 id=1~9 为 `sql/02_seed.sql` 语义（未被手工改字段）。
- 建议 lead 最终跑测试时设置 `DB_PASSWORD`（或在工程根放 `.env`，已 gitignore），测试后按清理 SQL 复核；如需从任何脏状态恢复，直接执行 `scripts/db_init.ps1` 或 `sql/02_seed.sql`。

---

## 14. 已知边界与契约说明（供 lead/前端/评审对齐）

1. **`degraded` 与无 Key**：见 §11 末行。无 Key = 正常本地模式（`source=local, degraded=false`）；配置了 Key 但失败才 `degraded=true`（`llm_error/llm_timeout/llm_invalid_output`）。
2. **日期顺延语义**：`recommend` 请求 `date=今天` 但今天已无可约时段时，响应 `date` 为顺延后的实际推荐日期（如 2026-12-16），`query.date` 仍回显请求日期，`warnings` 写明原因；`parse` 同理：`understanding.date` 保持解析出的日期（今天/越窗日期），`candidates[].date` 为窗口内实际候选日期，并在 `warnings` 说明。前端请以 `candidates[].date` / 响应 `date` 为准（已同步 frontend-ai）。
3. **`options.room_types`**：取「当前 OPEN 且未删除场地」的真实类型（当前为 自习室、教室、会议室）；与契约示例中额外列出「研讨室」略有差异（示例把已下线/关闭的研讨室也列为选项）。如评审要求始终列 4 类，可改为固定类型清单（一行改动）。未编造任何场地。
4. **推荐软偏好**：`room_type`/`period` 为加分项（契约只明确“容量不足直接排除”）；匹配格足够时前 8 条均为匹配项，不足时由低分兜底项补足；未知类型/晚上中午/人数超最大容量 → 空结果 + 警告。如需将类型/时段改为硬过滤，请 lead 确认后调整（会影响 `会议室 5人 下午` 之类的候选数量）。
5. **替代方案**：仅 `SLOT_OCCUPIED` / `EXPIRED` 生成列表；同场地/其他场地相邻均限制在冲突日期（同一天）内；`NONE`/`ROOM_UNAVAILABLE`/`SLOT_NOT_FOUND`/`DATE_OUT_OF_RANGE` 三列表为空 + `warnings` + `summary`。`other_rooms_other_slots` 最多 2 条按“距离近→同类型→容量相近”选取后按 `slot_date, slot_id, room_id` 输出。
6. **历史占用率公式**：`行数 ÷ (开放场地数 × 该星期几在库内出现的日期数)`，上限 1；分母使用“该星期几出现过的日期数”而非自然周数，因此演示数据少时数值偏高（如 0.4）；tips/weekday_hint 均写明样本数，仅供参考。若 lead 希望改为“全量行数占比”或“仅统计有效占用行”，可调整（当前按契约“全量 deleted=0”统计）。
7. **限流**：单机内存计数（每实例独立），重启清零；`qa` 的 IP 取 `X-Forwarded-For` 首段（代理/隧道场景），直连时取 `remoteAddr`；如需防伪造可改为仅用 `remoteAddr`。演示模式为单用户/有限并发（specs §4）。
8. **未新增 `room_type`/表/字段**；映射只在 `ReservationMapper` 增加两条只读聚合 SQL；未改 19 个旧接口代码。
9. **`AiExceptionHandler`**：未新增独立 advice，统一复用 `GlobalExceptionHandler`（见 §1 末）；AI 接口的 1001/1002/1004 与既有接口同构，未观测到 5000。
10. **LLM 成功路径**：无真实 Key 环境，仅验证了无 Key、错误 Key/不可达、超时、非法输出校验/降级；`source=llm` 的成功链路需在有 Key 环境实测一次（演示若只用本地规则，则全部功能已实测可用）。
11. **`app.ai.enabled`**：未写入 yml；`AiProperties` 默认 `true`，可用 `app.ai.enabled=false` 强制关闭（即使有 Key 也走本地）。
12. **FAQ 口令**：`faq-demo-accounts` 答案说明账号范围与“统一演示口令见登录页/演示环境说明”，不输出明文口令；`AI-T34` 通过“演示/口令”关键词命中，不违反契约 §5 脱敏要求。

---

## 15. 复现命令

```powershell
# 1) 构建（工作区根目录；JAVA_HOME 与 settings 按本机）
$env:JAVA_HOME='E:\20970'
mvn -B -s .mvn-settings.xml -f "比赛版-AI原生代码创意编程\booking-backend\pom.xml" clean package -DskipTests

# 2) 启动 MySQL 模式 8080（DB_PASSWORD/APP_TOKEN_SECRET 从本地 .env 或环境变量提供，勿写进仓库）
$env:DB_PASSWORD='<本地 MySQL 口令>'; $env:APP_TOKEN_SECRET='<本地 token 密钥>'; $env:PORT='8080'; $env:AI_API_KEY=''
java -jar "比赛版-AI原生代码创意编程\booking-backend\target\booking-backend-1.0.0.jar"

# 3) lead 验收（本地规则；建议先设 DB_PASSWORD 让测试内置清理生效）
.venvs\ds\Scripts\python.exe "比赛版-AI原生代码创意编程\tests\ai_test.py"

# 4) 降级验收（另起 8091，错误 Key + 不可达 base；共享 MySQL，测试后清理 id>9）
$env:PORT='8091'; $env:AI_API_KEY='sk-invalid-test'; $env:AI_API_BASE='http://127.0.0.1:1/v1'
java -jar "比赛版-AI原生代码创意编程\booking-backend\target\booking-backend-1.0.0.jar"
$env:AI_TEST_BASE='http://localhost:8091'; $env:AI_TEST_MODE='degrade'; $env:DB_PASSWORD='<本地 MySQL 口令>'
.venvs\ds\Scripts\python.exe "比赛版-AI原生代码创意编程\tests\ai_test.py"

# 5) 补充用例（只读 + 限流；脚本在 .tmp/ai-tests/ai_extra_test.py，属于临时证据目录）
.venvs\ds\Scripts\python.exe ".tmp\ai-tests\ai_extra_test.py"

# 6) 旧接口回归
.venvs\ds\Scripts\python.exe "实验十三-核心功能编码与联调\scripts\api_test.py"
.venvs\ds\Scripts\python.exe "比赛版-AI原生代码创意编程\booking-backend\scripts\smoke_test.py"
# 回归后清理（保留种子 id=1~9）：
#   DELETE FROM t_reservation WHERE id > 9; DELETE FROM t_room WHERE id > 6; DELETE FROM t_user WHERE id > 7;

# 7) H2 demo 兼容性（独立端口/独立临时库，不读写 MySQL；每次启动自动重置数据）
#    注意：沙箱下 H2 文件库若已存在可能被判只读，重复启动前请删除 DEMO_DB_PATH 目录（start-demo 脚本已自动处理）
$env:SPRING_PROFILES_ACTIVE='demo'; $env:DEMO_DB_PATH='.tmp/ai-tests/h2-demo/crbs'; $env:PORT='8092'
java -jar "比赛版-AI原生代码创意编程\booking-backend\target\booking-backend-1.0.0.jar"
```

**证据文件索引**（工作区 `.tmp/ai-tests/`，临时目录，不随交付提交；关键结论已内联在本文档）：

| 文件 | 内容 |
| --- | --- |
| `ai_test_local_final3.log` / `tests/ai_test_result.json` | 本地规则最终 40/40（`AI-T38 sample=8`）；`ai_test_result.md` 为对应表格 |
| `ai_test_degrade_final.log` / `ai_test_result_degrade.json` | 错误 Key/不可达降级 40/40；`AI-T01 mode=llm`、`AI-T14 reason=llm_error` |
| `timeout_probe.log` | 超时降级：parse/qa `llm_timeout`、约 2.0s、code=0 |
| `ai_test_h2_final.log` | H2 demo 8092：40/40、sample=9、rate[0]=0.2 |
| `ai_extra_final.log` / `ai_extra_result.json` | 补充 76/76 明细（本记录 §4~§10） |
| `ai_extra_test.py` | 补充用例脚本（只读 + 限流；可复跑） |
| `capture_samples.py` / `samples.json` | 本记录响应样例的原始采集（含 SLOT_OCCUPIED；临时预约已取消并清理） |
| `api_test_exp13_final.log` / `smoke_test_final.log` | 旧接口回归输出（旧基线 49/52、64/64） |
| `ai_test_fresh_seed.log` / `api_test_exp13_fresh_seed.log` / `smoke_test_fresh_seed.log` | **重灌新种子**后的复测输出（40/40、51/52、64/64） |
| `db-baseline-before.txt` / `db-baseline-final.txt` | 旧遗留基线与收尾逐行快照（一致） |
| `db-baseline-fresh.txt` / `db-fresh-func.txt` / `db-fresh-func-after.txt` | 重灌新种子快照与复测+清理后的功能字段快照（一致） |
| `booking-backend/docs/smoke-raw.json` | `smoke_test.py` 自动写入的 64 条原始响应 |
| `booking-frontend/docs/ai-integration-check.md` | 前端 verify/verify-ai 联调记录（frontend-ai 产出） |
