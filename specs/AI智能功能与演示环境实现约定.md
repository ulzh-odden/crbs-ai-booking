# 比赛版 · AI 智能功能与演示环境实现约定（V1）

> 项目：校园场地预约系统（CRBS）— 青岛科技大学 2026 人工智能应用创新大赛（AI 原生代码创意编程 / 校园服务与管理类）
> 基线：`实验十三-核心功能编码与联调`（原工程/旧 zip 保持不动，全部改动只在本目录 `比赛版-AI原生代码创意编程/`）
> 原则：**保留原有 19 个接口与 8 个页面的行为不变**；智能能力一律新增 `/api/ai/*` + 新页面入口；无外部 API Key 时全部功能可用（本地规则），LLM 仅作可选增强。

---

## 0. 通用约定（沿用原工程）

- 统一响应：`{"code":0,"msg":"操作成功","data":...}`；错误码：1001 参数 / 1002 未登录(401) / 1003 无权限(403) / 1004 业务(200) / 5000 系统(500)。
- JSON 字段 **snake_case**（Jackson 全局策略已配置）。
- 鉴权：`Authorization: Bearer <token>`；拦截器 `LoginInterceptor` 已对 `/api/**` 生效，匿名白名单在 `ANONYMOUS_ANY` / `ANONYMOUS_GET` 里维护。
- 日期格式：`DATE` → `yyyy-MM-dd`；`TIME` → `HH:mm:ss`；`DATETIME` → `yyyy-MM-dd HH:mm:ss`。
- 时区 `Asia/Shanghai`；「未来一天」= 当前时间起 **24 小时**（`(now, now+24h]`，与既有实现一致）。
- 时段字典：slot 1=08:00、2=09:00、3=10:00、4=11:00、5=13:00、6=14:00、7=15:00、8=16:00（各 1 小时）。
- 场地无 `room_type` 字段（本次不新增）：**类型从名称/描述关键词推断**：
  - `自习室`：名称含「自习」；`教室`：名称含「教学楼」或「教室」；`会议室`：名称含「会议室」；`研讨室`：名称含「研讨」；其余=「其他」。
  - 用户说「羽毛球」等无匹配类型时：`understanding.room_type=null`，给出 `options.room_types`（当前库内实际存在的类型）与追问，**不编造场地**。
- 不新增数据库表/字段（H2 演示库与 MySQL 同构 4 表）；不删除任何旧接口/旧页面/旧脚本。

---

## 1. 新增接口清单

| 编号 | 方法 | 路径 | 权限 | 说明 |
| --- | --- | --- | --- | --- |
| AI-01 | GET | `/api/ai/status` | 匿名 | 智能能力状态：当前是本地规则还是 LLM 增强 |
| AI-02 | POST | `/api/ai/parse-reservation` | 登录 | 自然语言 → 结构化预约参数 + 候选方案（**不直接提交**） |
| AI-03 | POST | `/api/ai/recommend` | 登录 | 按条件推荐场地/时段 + 推荐理由 |
| AI-04 | POST | `/api/ai/alternatives` | 登录 | 预约冲突原因 + 同场地相邻空档 + 其他场地可替代时段 |
| AI-05 | POST | `/api/ai/qa` | 匿名 | 预约规则问答（本地 FAQ 检索；可选 LLM 增强） |
| AI-06 | GET | `/api/ai/peak?date=yyyy-MM-dd` | 匿名 | 高峰预测/提醒（基于库内真实预约统计，不伪造历史） |

- 拦截器白名单新增：`/api/ai/status`、`/api/ai/qa`、`/api/ai/peak`；其余 `/api/ai/**` 需登录（沿用 `UserContext.requireUser()`）。
- 均走 `Result<T>` 统一返回；新增 Controller 放 `com.campus.booking.ai`。
- 输入校验：`text` 1–300 字符、`question` 1–300 字符、`date` `yyyy-MM-dd`、`room_id/slot_id` 必须存在；超限返回 1001。
- 防注入：所有查询走参数化 Mapper/QueryWrapper；**禁止**把用户输入拼进 SQL；解析结果字段仅作数据返回，不用于动态 SQL。
- 限流（防 LLM 刷）：内存计数（按 userId / IP），`parse` 与 `qa` 每分钟 ≤ 20 次，超限返回 1004「请求过于频繁，请稍后再试」。可简单实现，不必引入 Redis。

---

## 2. 接口明细（字段名必须一致）

### AI-01 GET /api/ai/status（匿名）

```json
{"code":0,"msg":"操作成功","data":{
  "mode":"local",
  "llm_enabled":false,
  "model":null,
  "provider":"local-rules",
  "features":["parse_reservation","recommend","alternatives","qa","peak"]
}}
```
- `mode`：`llm`（配置了 `AI_API_KEY` 且启用）或 `local`；`provider`：`local-rules` 或配置的 `AI_API_BASE` 域名/简称。
- 无 Key 时 `llm_enabled=false`、`model=null`；不报错。

### AI-02 POST /api/ai/parse-reservation（登录）

请求：`{"text":"帮我约今天下午的自习室，2个人"}`

响应 `data`：
```json
{
  "text": "帮我约今天下午的自习室，2个人",
  "source": "local",
  "degraded": false,
  "degraded_reason": null,
  "understanding": {
    "intent": "reserve",
    "room_type": "自习室",
    "room_keyword": null,
    "people": 2,
    "date": "2026-12-15",
    "date_text": "今天",
    "period": "下午",
    "slot_ids": [],
    "duration_hours": null,
    "explicit_slots": false
  },
  "missing": [],
  "warnings": [],
  "candidates": [
    {"room_id":1,"room_name":"图书馆自习室A","room_type":"自习室","room_location":"图书馆三层东侧",
     "capacity":60,"date":"2026-12-15","slot_id":5,"slot_start_time":"13:00:00","slot_end_time":"14:00:00",
     "reason":"下午时段空闲，容量 60 满足 2 人"}
  ],
  "follow_up": null,
  "options": {
    "room_types": ["自习室","教室","会议室","研讨室"],
    "dates": ["2026-12-15","2026-12-16"],
    "slots": [{"slot_id":1,"start_time":"08:00:00","end_time":"09:00:00"}]
  },
  "need_confirm": true
}
```

**解析规则（本地规则，必须可判定）**：
- 日期：`今天`→today；`明天`→today+1；`后天`→today+2；`周X/星期X/礼拜X`→下一个该星期几（含今天，若今天是该星期）；`下周三`→下周该星期几；`M月D日`→当年该日期（已过则明年）；`YYYY-MM-DD`；找不到→`date=null`，`missing` 含 `"date"`。
- 时段：`上午`→slot 1–4；`下午`→slot 5–8；`晚上`→无（warning：「系统仅开放 08:00–12:00 与 13:00–17:00」）；`中午`→无（同样 warning）；`14:00-16:00` 或 `下午2点` 等→映射到 slot（13:00=s5、14:00=s6、15:00=s7、16:00=s8）；`1小时/2小时/两小时`→`duration_hours`。
- 人数：`N人 / 两个人 / 三人` 等（支持 1–10 及中文数字）；缺省 `people=null`（不算 missing，推荐/筛选不强制）。
- 场地：先按场地全名/简称匹配（如「图书馆自习室A」「教学楼202」）；否则按类型关键词（见 §0）；无法识别（如「羽毛球」）→ `room_type=null`、`room_keyword="羽毛球"`、`missing` 含 `"room_type"`、`follow_up` 提示 + `options.room_types` 列出库内真实类型。
- **候选 `candidates` 只从真实库内生成**：场地 `status=OPEN` 且 `deleted=0`；slot 开始时间落在 `(now, now+24h]`；该 room+date+slot 为空闲；容量 ≥ people（若 people 有值）。按「日期近→时段早→场地 id」排序，最多 8 条。
- 若解析出的日期不在窗口内（如「周三」为后天）→ 不报错：`warnings` 写明（例：`"周三（2026-12-17）超出当前起 24 小时可预约窗口，已改推荐窗口内日期"`），`missing` 含 `"date"`，`candidates` 用窗口内日期（今天/明天）中满足其他条件的空闲格；没有候选则 `candidates=[]`、`follow_up` 给出原因。
- 若根本无候选 → `follow_up` 说明原因（如「该时段已满/人数超过所有可用场地容量/超出可预约窗口」），并附 `options.dates/slots/room_types` 供用户改条件。
- `source`：本地规则为 `"local"`；LLM 调用成功且校验通过为 `"llm"`。**无 Key 时未尝试 LLM**：`source="local"`、`degraded=false`、`degraded_reason=null`（本地规则即正常模式）；**配置了 Key 但调用失败/超时/输出非法** 时回退本地规则且 `degraded=true` + `degraded_reason`（`llm_timeout` / `llm_error` / `llm_invalid_output`），结果仍完整返回。
- 无论 `source` 是什么，**后端绝不自动提交预约**；前端必须走二次确认后调原 `POST /api/reservations`。

### AI-03 POST /api/ai/recommend（登录）

请求：`{"date":"2026-12-15","room_type":"自习室","people":2,"period":"下午"}`（字段均可空；`date` 空→今天优先，今天无可约再看明天；`period` 空→不限）
响应 `data`：
```json
{
  "date": "2026-12-15",
  "source": "local",
  "degraded": false,
  "degraded_reason": null,
  "query": {"date":"2026-12-15","room_type":"自习室","people":2,"period":"下午"},
  "recommendations": [
    {"rank":1,"room_id":1,"room_name":"图书馆自习室A","room_type":"自习室","room_location":"图书馆三层东侧",
     "capacity":60,"slot_id":5,"slot_start_time":"13:00:00","slot_end_time":"14:00:00",
     "score":86,"reasons":["类型匹配：自习室","容量 60 满足 2 人","下午时段空闲","该时段当前占用率低"],"peak_label":"空闲"}
  ],
  "summary": "为你推荐 3 个符合条件的时段",
  "warnings": [],
  "need_confirm": true
}
```
**评分（纯规则、可解释）**：类型匹配 +30（无类型要求不加）；容量满足（>=people）+20，容量富余合理（<=people*3）再 +5，容量不足直接排除；时段符合 period +15；当前占用率 peak 低 +10 / 中 +0 / 高 -5；同分按 slot_id、room_id 升序。最多 8 条。`reasons` 必须由实际命中的条件生成（不得模板化写死"很好"）。无候选时返回空数组 + `warnings`（如「该时段无可预约空闲场地」「人数 200 超过最大容量 80」）+ `summary`。
- `date` 若传入且非今天/明天 → 1004「只能预约当前起 24 小时内的时段」；`people` 若传且 <1 → 1001。

### AI-04 POST /api/ai/alternatives（登录）

请求：`{"room_id":1,"slot_date":"2026-12-15","slot_id":5}`（预约失败时的参数）
响应 `data`：
```json
{
  "conflict": {
    "reason": "SLOT_OCCUPIED",
    "reason_text": "该时段已被预约，请换一个时段",
    "room_id": 1, "room_name": "图书馆自习室A",
    "slot_date": "2026-12-15", "slot_id": 5,
    "slot_start_time": "13:00:00", "slot_end_time": "14:00:00"
  },
  "same_room_other_slots": [
    {"room_id":1,"room_name":"图书馆自习室A","room_type":"自习室","room_location":"图书馆三层东侧","capacity":60,
     "slot_date":"2026-12-15","slot_id":6,"slot_start_time":"14:00:00","slot_end_time":"15:00:00","reason":"同场地相邻空档"}
  ],
  "other_rooms_same_slot": [
    {"room_id":3,"room_name":"弘毅教学楼E--301","room_type":"教室","room_location":"弘毅楼三楼","capacity":60,
     "slot_date":"2026-12-15","slot_id":5,"slot_start_time":"13:00:00","slot_end_time":"14:00:00","reason":"同类型其他场地同时段空闲"}
  ],
  "other_rooms_other_slots": [],
  "warnings": [],
  "summary": "已为你找到 5 个可替代时段"
}
```
- `conflict.reason` 枚举：`SLOT_OCCUPIED`（该时段已被占用）、`EXPIRED`（已过期）、`DATE_OUT_OF_RANGE`（超出 24 小时窗口）、`ROOM_UNAVAILABLE`（场地不存在/未开放）、`SLOT_NOT_FOUND`、`NONE`（其实未被占用，可直接预约，此时 `warnings` 提示「该时段当前可预约」）。
- 替代仅从真实空闲格生成（同 §0 窗口与占用规则），最多：同场地相邻空档 3 条（slot_id ±1，按距离）、其他场地同时段 3 条（优先同类型、容量相近）、其他场地相邻时段 2 条；全部按 `slot_date` 升序、`slot_id`、`room_id` 排序；「其他场地」排除当前冲突场地。
- 无替代 → 三个列表为空、`summary` 说明（如「今天与明天该场地已无其他空闲时段，请更换日期或场地」）。
- 不修改 `POST /api/reservations` 的行为与返回结构；前端仅在收到 1004 冲突时调用本接口。

### AI-05 POST /api/ai/qa（匿名）

请求：`{"question":"取消预约后时段会释放吗？"}`
响应 `data`：
```json
{
  "answer": "会。取消或拒绝预约后，该记录的 occupancy_marker 会被置为 NULL（释放占用），同一场地/日期/时段即可被重新预约。",
  "source": "local",
  "degraded": false,
  "degraded_reason": null,
  "matched": [
    {"id":"faq-cancel-release","question":"取消或拒绝预约后，时段会释放吗？","source":"SRS 2.3.7 / 2.3.9；契约 API-15/API-17","score":0.86}
  ],
  "suggestions": ["预约可以提前多久？","管理员多久审批我的预约？","同一时段会被重复预约吗？"]
}
```
- FAQ 文件：`booking-backend/src/main/resources/ai/faq.json`，**15 条**，字段：`id / question / keywords[] / answer / source`。答案只写已实现的事实，出处指向 SRS 章节、契约接口或实现位置（不得编造）。
- 检索：关键词命中（权重高）+ 中文二元组重合（权重低），Top3 按 score 降序；最高分低于阈值 → 不匹配：`answer` 说明未找到，给出 `suggestions`（FAQ 里热门问题 3 条），`matched=[]`。
- LLM 可选增强：仅在配置 Key 时；把 Top3 FAQ 作为**唯一事实来源**放进 system prompt，要求简洁回答并引用出处；LLM 失败/超时/无 Key 时使用本地 FAQ 原文答案，`degraded=true` + `degraded_reason`。无 Key 时 `source="local"`。
- 必须覆盖的业务事实（至少）：24 小时窗口；每日 8 个时段；预约流程（提交→待审批→通过/拒绝）；拒绝/取消释放；学生/管理员权限；管理员审批/强制取消；场地新增/编辑/下线；密码与登录（BCrypt、Token 2 小时）；隐私（矩阵不显示他人姓名学号）；并发防重复（唯一索引）；取消需原因；演示账号（脱敏，口令不写进答案）；数据重置；如何联系管理员/反馈。

### AI-06 GET /api/ai/peak?date=yyyy-MM-dd（匿名）

- `date` 可空（默认今天）；仅接受今天/明天，否则 1004「只能预约当前起 24 小时内的时段」；非法格式 1001。
响应 `data`：
```json
{
  "date": "2026-12-15",
  "sample_size": 8,
  "disclaimer": "统计基于库内现有 8 条预约记录（演示数据），样本较少，仅供参考；不代表长期规律。",
  "slots": [
    {"slot_id":1,"start_time":"08:00:00","end_time":"09:00:00","label":"空闲","occupied":0,"rooms":5,"rate":0.0,
     "tip":"当前 0/5 场地被占用"}
  ],
  "tips": ["13:00-14:00 在历史记录中相对紧张（样本 8 条，仅供参考），建议提前预约。"],
  "weekday_hint": "周一 13:00-14:00 历史占用率最高（样本 8 条）"
}
```
- 统计口径：`rooms` = 当前 `OPEN` 且 `deleted=0` 的场地数；`occupied` = 该日期该时段 `deleted=0 AND occupancy_marker=1 AND status IN ('PENDING','APPROVED')` 的行数；`rate=occupied/rooms`；`label`：rate≥0.6→`紧张`，≥0.3→`较忙`，否则 `空闲`。
- `tips`：从 `t_reservation` 全量（`deleted=0`）按 `DAYOFWEEK(slot_date)`（或等价）与 `slot_id` 聚合得出占用率最高的 1–2 个时段；样本数 = 全量未删除预约数；**必须写明样本数**；若样本 < 5 则 tips 仅保留 1 条并强调「样本较少」；无数据时 tips 为空数组、`weekday_hint` 为「暂无历史数据」。
- 不得伪造/生成不存在的历史记录；只做库内真实统计。

---

## 3. LLM 接入约定（可选增强，必须优雅降级）

- 配置（环境变量，禁止硬编码 Key）：
  - `AI_API_KEY`（空=关闭 LLM）
  - `AI_API_BASE`（默认 `https://api.deepseek.com/v1`，OpenAI 兼容 `/chat/completions`）
  - `AI_MODEL`（默认 `deepseek-chat`）
  - `AI_TIMEOUT_MS`（默认 `8000`）
- 实现：`AiProperties`（`@ConfigurationProperties(prefix="app.ai")`）+ `LlmClient`（`java.net.http.HttpClient`，`Content-Type: application/json`，`Authorization: Bearer <key>`，超时 + 捕获所有异常返回 `null`）；请求体 `{model, messages:[{role:"system"},{role:"user"}], temperature:0.2, max_tokens:800}`；解析 `choices[0].message.content`，容错剥离 ```json 围栏。
- 仅用于：`parse-reservation`（解析文本，输出再经**本地校验**：日期格式/是否窗口内、slot 是否存在、room 是否存在、类型是否在库内），`qa`（基于 Top3 FAQ 生成答案）。`recommend/alternatives/peak` **始终本地计算**（保证数据真实、可解释）。
- 任意失败（无 Key、超时、HTTP 非 200、JSON 解析失败、字段非法）→ 回退本地规则并 `degraded=true`，**绝不抛 5000、绝不阻塞请求**；日志只打摘要（不打 Key）。
- 输出 JSON 需校验字段类型/范围；LLM 返回的 room_id 必须存在且 OPEN，否则忽略该字段、回退本地结果。

---

## 4. 演示环境（H2 文件模式 + 可选云数据库开关）

- 默认 profile（未指定）= 原 MySQL 模式（本地开发）：`application.yml` 中数据源全部读环境变量：
  `DB_URL`（默认 `jdbc:mysql://localhost:3306/campus_booking?...`）、`DB_USERNAME`（默认 `root`）、`DB_PASSWORD`（**无默认值**，从 `.env`/环境变量读）；`APP_TOKEN_SECRET`（无默认值，本地 `.env` 提供；缺失时启动失败并提示）。
  `AI_*` 见 §3。
- `demo` profile：`application-demo.yml`
  - `spring.datasource.url: jdbc:h2:file:${DEMO_DB_PATH:./data/crbs};MODE=MySQL;DATABASE_TO_LOWER=TRUE;CASE_INSENSITIVE_IDENTIFIERS=TRUE;AUTO_SERVER=FALSE`
  - `driver-class-name: org.h2.Driver`，`username: sa`，`password:` 空
  - `spring.sql.init.mode: always`，`schema-locations: classpath:db/h2/schema.sql`，`data-locations: classpath:db/h2/data.sql`（启动时建表+种子，幂等：schema 里 `DROP TABLE IF EXISTS`；**每次启动重置演示数据**，文档写明）
  - `app.token.secret: ${APP_TOKEN_SECRET:crbs-demo-only-secret-change-me}`（纯演示默认值，文档注明可覆盖）
  - 关闭 SQL 日志打印（mapper INFO）；`spring.h2.console.enabled: false`
- H2 SQL：`booking-backend/src/main/resources/db/h2/schema.sql`、`data.sql`（与 `sql/01_schema.sql`、`02_seed.sql` 同构：4 表、唯一索引 `uk_reservation_active_slot`、相同种子 6 用户/5 开放+1 下线场地/8 时段/8 有效预约+1 逻辑删除；日期用 H2 函数相对当前日期；口令仍为 `123456` 的 BCrypt 哈希）。**必须实测**：启动 `--spring.profiles.active=demo` 后 19 个旧接口回归通过 + 并发 10 次仍仅 1 条入库（验证 H2 唯一索引行为）。
- 前端静态资源进 jar：Maven `maven-resources-plugin` 在 `process-resources` 把 `../booking-frontend/**` 复制到 `${project.build.outputDirectory}/static`（构建时自动完成）→ 单端口 8080 直接访问 `/`（Spring Boot 默认欢迎页）；原 8081 分离模式仍保留。
- `server.port: ${PORT:8080}`（云平台常用 `PORT` 环境变量）；`SPRING_PROFILES_ACTIVE` 决定 H2/MySQL。
- **云数据库降级开关**：部署时设 `SPRING_PROFILES_ACTIVE=mysql`（默认 profile 即 MySQL）+ `DB_URL/DB_USERNAME/DB_PASSWORD`（云 MySQL/TiDB 等），无需改代码；文档给切换步骤与 `sql/01+02` 导入说明。
- 演示模式边界（写入 README/访问说明）：**单用户/有限并发演示环境**（H2 文件单机、内存限流；不要同时多人压测）；演示视频按单用户流程录制。

---

## 5. 安全与脱敏（必须）

- 禁止硬编码/提交：MySQL 密码、`APP_TOKEN_SECRET`、`AI_API_KEY`；`application.yml`/`.env.example`/README/脚本/文档中不得出现真实密码；本地 `.env` 不进 git（`.gitignore` 已含）。
- 原 `scripts/db_init.ps1`、`run_backend.ps1` 中的数据库口令改为读 `.env`/环境变量（无则报错提示），保留兼容本机开发的 `.env.example`。
- 旧文档/README 中的密码、账号信息清理（比赛版目录内）；演示数据全部虚构（张三/李四…学号 2026xxxx），无真实师生信息。
- 新接口输入校验 + 登录/角色校验 + 参数化查询 + 限流；前端渲染一律 `escapeHtml`（已有 `UI.escapeHtml`），AI 文本不直插 `innerHTML` 未转义内容。
- 部署后不暴露 `/actuator`、H2 console；错误响应不返回堆栈（已有 GlobalExceptionHandler 兜底）。

---

## 6. 文件与写作用域（并行分工）

| 角色 | 写作用域 | 交付 |
| --- | --- | --- |
| backend-ai | `booking-backend/src/main/java/com/campus/booking/ai/**`、`.../common/LoginInterceptor.java`、`.../controller/`（若需新增 mapper 方法可改 `mapper/ReservationMapper.java` 等）、`resources/ai/faq.json` | §1/§2/§3 全部接口 + 本地规则 + LLM 降级 + 自测记录 `docs/ai-api-smoke.md` |
| demo-deploy | `booking-backend/src/main/resources/application*.yml`、`pom.xml`、`resources/db/h2/**`、根 `Dockerfile`、`deploy/**`、`scripts/**`、`README.md`、`.env.example`、`.gitignore` | H2 demo 模式、单 jar、启动脚本、部署文档、二维码脚本、密钥环境变量化 |
| frontend-ai | `booking-frontend/**` | `ai-assistant.html` + `js/ai.js` + `css/ai.css`、入口（ui.js/index.html）、详情页高峰徽标+冲突替代、原有页面不被破坏 |
| lead | `tests/**`、`参赛材料/**`、`specs/**`、`sql/**`（若需）、整合适配、最终验证/打包 | AI 测试用例与执行、参赛材料（设计文档/截图清单/测试报告/视频脚本）、总包 |

> 接口字段以本文件 §2 为准；如实现时发现需调整，先在本文件更新并通知 lead，前端按同一版本对齐。契约版本 V1，任何变更必须同步前端。
