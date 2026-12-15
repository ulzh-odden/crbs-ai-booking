# AI 智能功能测试结果（mode=local）

> 时间：2026-12-15 20:31:01 ｜ 服务：https://crbs-demo-production-73362ff8.up.railway.app ｜ 结果：40/40 通过（100.0%）；规则问答 10/10

| 编号 | 功能 | 用例 | 输入 | 预期 | 实际 | 状态 |
| --- | --- | --- | --- | --- | --- | --- |
| AI-T01 | 状态 | 无 Key 时 status 显示本地规则模式 | GET /api/ai/status | mode=local, llm_enabled=false, features 含 5 项 | code=0 mode=local llm_enabled=False provider=local-rules features=['parse_reservation', 'recommend', 'alternatives', 'qa', 'peak'] | 通过 |
| AI-T02 | 自然语言预约 | 解析：今天下午的自习室 2 人 | 帮我约今天下午的自习室，2个人 | room_type=自习室、people=2、date=今天、period=下午、candidates≥1、need_confirm=true | type=自习室 people=2 date=2026-12-15 period=下午 src=local cands=8 first=图书馆自习室A/2026-12-16/13:00:00 | 通过 |
| AI-T03 | 自然语言预约 | 解析：明天上午图书馆自习室A 1 人 | 明天上午图书馆自习室A 1个人 | room_type=自习室、指定场地=图书馆自习室A、date=明天、period=上午、候选均为该场地上午时段 | type=自习室 date=2026-12-16 period=上午 cands=[('图书馆自习室A', '10:00:00'), ('图书馆自习室A', '11:00:00')] | 通过 |
| AI-T04 | 自然语言预约 | 解析：明确时段 14:00-16:00 + 指定场地 | 明天下午2点到4点 教学楼202 1个人 | 识别 14:00-16:00 → slot 6/7，候选均为教学楼202 | explicit=True slot_ids=[6, 7] dur=2 cands=[('教学楼202', 6), ('教学楼202', 7)] | 通过 |
| AI-T05 | 自然语言预约 | 解析：不存在的场地类型「羽毛球」应追问/给候选类型 | 帮我约周三下午的羽毛球场地，2个人 | room_type=null、missing 含 room_type、follow_up 非空、options.room_types 列出真实类型 | type=None keyword=羽毛球 missing=['room_type'] follow_up=未找到「羽毛球」类型的场地；当前可预约的场地类型有：自习室、教室、会议室。请说明场地类型或场地名称 types=['自习室', '教室', '会议室'] | 通过 |
| AI-T06 | 自然语言预约 | 解析：超出 24 小时窗口的「后天」应提示并只给窗口内候选 | 后天下午的自习室 1个人 | 缺 date/警告含窗口说明；candidates 仅今天/明天 | date=2026-12-17 missing=['date'] warnings=['后天（2026-12-17）超出当前起 24 小时可预约窗口，已改推荐窗口内日期'] cands=[('2026-12-16', '13:00:00'), ('2026-12-16', '13:00:00'),  | 通过 |
| AI-T07 | 自然语言预约 | 解析：晚上无时段应提示（仅 08-12/13-17） | 明天晚上 自习室 1个人 | warnings 说明无晚间时段，或 candidates 为空并追问 | period=晚上 warnings=['系统仅开放 08:00–12:00 与 13:00–17:00，暂无晚上时段'] cands=0 | 通过 |
| AI-T08 | 自然语言预约 | 缺项（无日期/时段）应追问并给窗口内候选 | 帮我约自习室 | need_confirm=true；missing 含 date 或给出候选；不自动提交 | missing=['date'] date=None cands=8 follow_up=未识别到日期，已按当前可预约窗口（今天/明天）给出候选；请确认日期与时段后再提交预约 | 通过 |
| AI-T09 | 自然语言预约 | 人数超最大容量 → 不给超容量候选 | 今天下午的自习室 200个人 | candidates 为空（或全部容量≥200）；有 follow_up 说明 | people=200 cands=0 follow_up=人数 200 超过所有可用场地容量（最大 80 人），请减少人数或更换场地类型 | 通过 |
| AI-T10 | 自然语言预约 | 空文本 → 1001 参数校验 | {"text":""} | code=1001 | code=1001 msg=text：长度需在 1-300 个字符之间 | 通过 |
| AI-T11 | 自然语言预约 | 超长文本(301) → 1001 | text 长度 301 | code=1001 | code=1001 msg=text：长度需在 1-300 个字符之间 | 通过 |
| AI-T12 | 权限 | 未登录调用解析 → 401/1002 | 无 token | HTTP 401, code=1002 | HTTP 401 code=1002 | 通过 |
| AI-T13 | 安全 | 文本含 SQL 注入串：接口不报错、数据表未被破坏 | '; DROP TABLE t_room; -- | 响应 code ∈ {0,1001,1004}，/api/rooms 仍返回 5 条 | parse code=0；rooms HTTP 200 条数=5 | 通过 |
| AI-T14 | 降级/来源 | 无 Key 模式：source=local 且 degraded=false | 无 AI_API_KEY | code=0, degraded=false, source=local | code=0 degraded=False source=local reason=None | 通过 |
| AI-T15 | 智能推荐 | 推荐：今天下午 2 人，返回排序+理由 | {"date":今天,"people":2,"period":"下午"} | recommendations≥1，每条含 reasons/capacity≥2/下午时段/score，need_confirm=true | code=0 recs=8 first=('图书馆自习室A', '13:00:00', 45, ['容量 60 满足 2 人', '下午时段空闲', '该时段当前占用率低']) | 通过 |
| AI-T16 | 智能推荐 | 人数 999 超容量 → 空推荐 + 警告 | {"date":今天,"people":999} | code=0, recommendations=[], warnings 非空 | code=0 recs=0 warnings=['人数 999 超过最大容量 80'] | 通过 |
| AI-T17 | 智能推荐 | 非法日期（后天）→ 1004 | {"date":后天,"people":1} | code=1004 | HTTP 200 code=1004 msg=只能预约当前起 24 小时内的时段 | 通过 |
| AI-T18 | 智能推荐 | people=0 → 1001 参数校验 | {"date":今天,"people":0} | code=1001 | code=1001 msg=people：人数必须大于 0 | 通过 |
| AI-T19 | 权限 | 未登录推荐 → 401/1002 | 无 token | HTTP 401, code=1002 | HTTP 401 code=1002 | 通过 |
| AI-T20 | 冲突替代 | 冲突时段 → 返回冲突原因 + 替代列表 | room=1,date=2026-12-16,slot=3（先由 student01 占用） | conflict.reason=SLOT_OCCUPIED；替代列表≥1，且不含冲突格本身 | code=0 reason=SLOT_OCCUPIED text=该时段已被预约，请换一个时段 same_room=2 other_same=3 other_other=2 summary=已为你找到 7 个可替代时段 | 通过 |
| AI-T21 | 冲突替代 | 空闲格调用 → reason=NONE 并提示可直接预约 | room=1,date=2026-12-16,slot=4 | conflict.reason=NONE，warnings 提示可预约 | code=0 reason=NONE warnings=['该时段当前可预约，可直接提交预约'] | 通过 |
| AI-T22 | 冲突替代 | 不存在场地 → 明确冲突原因 | {"room_id":99999} | 1004 或 conflict.reason=ROOM_UNAVAILABLE | code=0 reason=ROOM_UNAVAILABLE msg=操作成功 | 通过 |
| AI-T23 | 权限 | 未登录替代 → 401/1002 | 无 token | HTTP 401, code=1002 | HTTP 401 code=1002 | 通过 |
| AI-T25 | 规则问答 | 问答：预约可以提前多久？ | 预约可以提前多久？ | 根据 FAQ 命中并给出答案+出处；降级模式下自动回退本地 | code=0 source=local degraded=False matched=1 ans=预约只能选择当前时间起 24 小时内的时段（SRS 中的“未来一天”，按时刻计算 | 通过 |
| AI-T26 | 规则问答 | 问答：取消预约后，时段会释放吗？ | 取消预约后，时段会释放吗？ | 根据 FAQ 命中并给出答案+出处；降级模式下自动回退本地 | code=0 source=local degraded=False matched=2 ans=在「我的预约」页学生可以取消自己的预约（管理员可强制取消任意未结束的预约）。取消 | 通过 |
| AI-T27 | 规则问答 | 问答：管理员审批后状态怎么变？ | 管理员审批后状态怎么变？ | 根据 FAQ 命中并给出答案+出处；降级模式下自动回退本地 | code=0 source=local degraded=False matched=3 ans=管理员审批待审批（PENDING）的预约：通过后状态变为 APPROVED，oc | 通过 |
| AI-T28 | 规则问答 | 问答：学生可以审批预约吗？ | 学生可以审批预约吗？ | 根据 FAQ 命中并给出答案+出处；降级模式下自动回退本地 | code=0 source=local degraded=False matched=3 ans=不可以。审批通过/拒绝、查看全部预约、管理场地与查看用户列表仅管理员（ADMIN | 通过 |
| AI-T29 | 规则问答 | 问答：同一时段会被重复预约吗？ | 同一时段会被重复预约吗？ | 根据 FAQ 命中并给出答案+出处；降级模式下自动回退本地 | code=0 source=local degraded=False matched=3 ans=不会。同一场地、日期、时段的有效占用由数据库唯一索引 uk_reservatio | 通过 |
| AI-T30 | 规则问答 | 问答：登录多久会过期？ | 登录多久会过期？ | 根据 FAQ 命中并给出答案+出处；降级模式下自动回退本地 | code=0 source=local degraded=False matched=1 ans=登录成功后返回 Token，有效期为 2 小时（当前配置 app.token.e | 通过 |
| AI-T31 | 规则问答 | 问答：矩阵里能看到别人的姓名和学号吗？ | 矩阵里能看到别人的姓名和学号吗？ | 根据 FAQ 命中并给出答案+出处；降级模式下自动回退本地 | code=0 source=local degraded=False matched=1 ans=不会。时段矩阵只返回每个时段的状态（free / taken / mine /  | 通过 |
| AI-T32 | 规则问答 | 问答：每天有哪些时段？ | 每天有哪些时段？ | 根据 FAQ 命中并给出答案+出处；降级模式下自动回退本地 | code=0 source=local degraded=False matched=1 ans=系统每天开放 8 个时段，每段 1 小时：上午 08:00–12:00 共 4  | 通过 |
| AI-T33 | 规则问答 | 问答：怎么新增场地？ | 怎么新增场地？ | 根据 FAQ 命中并给出答案+出处；降级模式下自动回退本地 | code=0 source=local degraded=False matched=1 ans=管理员登录后在「场地管理」页可以新增场地（填写名称、位置、容量、描述与开放状态） | 通过 |
| AI-T34 | 规则问答 | 问答：演示账号的密码是什么？ | 演示账号的密码是什么？ | 根据 FAQ 命中并给出答案+出处；降级模式下自动回退本地 | code=0 source=local degraded=False matched=2 ans=演示环境提供 1 个管理员账号 admin 与 5 个学生账号 student0 | 通过 |
| AI-T35 | 规则问答 | 无关问题 → 未匹配提示 + 推荐问题 | 火星上有没有自习室？ | code=0，answer 说明未找到，suggestions≥1 | code=0 matched=0 suggestions=3 ans=抱歉，我暂时没有找到与该问题匹配的规则说明。你可以换一种问法，或从下面的常见问题 | 通过 |
| AI-T36 | 规则问答 | 空问题 → 1001 | {"question":""} | code=1001 | code=1001 msg=question：不能为空 | 通过 |
| AI-T37 | 安全 | 问答含 SQL 注入串：正常响应、数据表完好 | '; DROP TABLE t_user; -- | code ∈ {0,1001,1004}，/api/rooms 仍 200 | code=0 rooms HTTP 200 | 通过 |
| AI-T38 | 高峰提醒 | 高峰统计：今天 8 时段 + 占用率 + 标签 + 样本声明 | GET /api/ai/peak?date=2026-12-15 | code=0；slots=8；label ∈ {空闲,较忙,紧张}；disclaimer 含样本说明；sample_size 非空 | code=0 slots=8 sample=15 labels=['空闲', '空闲', '空闲', '空闲', '空闲', '空闲', '空闲', '空闲'] rate=[0.2, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0] tips=2 | 通过 |
| AI-T39 | 高峰提醒 | 不传日期默认今天 | GET /api/ai/peak | code=0，date=今天 | code=0 date=2026-12-15 | 通过 |
| AI-T40 | 高峰提醒 | 非法日期（后天）→ 1004 | date=2026-12-17 | code=1004 | HTTP 200 code=1004 msg=只能预约当前起 24 小时内的时段 | 通过 |
| AI-T41 | 高峰提醒 | 非法日期格式 → 1001 | date=not-a-date | code=1001 | code=1001 msg=date：日期格式必须为 yyyy-MM-dd | 通过 |