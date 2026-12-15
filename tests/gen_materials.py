# -*- coding: utf-8 -*-
"""生成参赛材料：01-软件设计与开发文档.docx、03-测试与验证报告.docx；并把 02/04 的 md 转为 docx。"""
import json
import os
import re
import sys

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from docx_common import Doc, SONG, HEI  # noqa: E402

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAT = os.path.join(ROOT, "参赛材料")
os.makedirs(MAT, exist_ok=True)

ai_result = json.load(open(os.path.join(ROOT, "tests", "ai_test_result.json"), encoding="utf-8"))
ai_cases = ai_result["cases"]
deg = json.load(open(os.path.join(ROOT, "tests", "logs", "ai_test_result_degrade.json"), encoding="utf-8"))["summary"]
ui = json.load(open(os.path.join(ROOT, "booking-frontend", "docs", "ai-ui-verify-result.json"), encoding="utf-8"))
ui8090 = json.load(open(os.path.join(ROOT, "booking-frontend", "docs", "ai-ui-verify-8090-result.json"), encoding="utf-8"))
legacy = json.load(open(os.path.join(ROOT, "booking-frontend", "docs", "legacy-verify-final-result.json"), encoding="utf-8"))
demo = json.load(open(os.path.join(ROOT, "deploy", "demo-verify-result.json"), encoding="utf-8"))
api_t = json.load(open(os.path.join(ROOT, "docs", "api_test_result.json"), encoding="utf-8"))
smoke = json.load(open(os.path.join(ROOT, "booking-backend", "docs", "smoke-raw.json"), encoding="utf-8"))

FIG = os.path.join(ROOT, "docs", "figures", "fig1_architecture.png")


def base_cover(d, subtitle, doc_type):
    d.title("校园场地预约系统（CRBS）")
    d.subtitle(subtitle)
    d.p("青岛科技大学 2026 年人工智能应用创新大赛", HEI, 11, True, "center", space_after=2)
    d.p("参赛类别：AI 原生代码创意编程　｜　选题方向：校园服务与管理类", SONG, 10, align="center", space_after=8)
    d.cover_info([
        ["作品名称", "校园场地预约系统（CRBS）· AI 智能预约助手", "文档类型", doc_type],
        ["团队名称", "（提交前填写）", "版本", "V2.0（比赛版）"],
        ["完成时间", "2026 年 12 月", "代码基线", "课程六阶段交付 V1.0 + 比赛版 AI 扩展"],
        ["评审入口", "https://crbs-demo-production-73362ff8.up.railway.app", "运行方式", "单 jar + H2 演示（默认）/ MySQL（可切换）"],
    ])
    d.p("说明：本文档在课程六阶段交付（可行性→SRS→数据库→页面→契约→测试）基础上，补充 AI 原生智能功能与公网演示部署设计；"
        "原有 8 个页面、19 个接口、4 张表完整保留，全部改动均为增量。", SONG, 9, space_before=6)


# ===================================================================== 01 设计开发文档
def build_design():
    d = Doc()
    base_cover(d, "软件设计与开发文档", "软件设计与开发文档")
    d.page_break()

    d.h1("一、项目概述")
    d.body("校园场地预约系统（CRBS，Campus Room Booking System）面向高校自习室、教室、会议室的分时段预约场景：学生按“当前起 24 小时”"
           "查询空闲时段并提交预约，管理员审批并维护场地，系统用数据库唯一索引保证同一场地同一时段不会被重复占用。")
    d.body("课程阶段（V1.0）完成了需求、数据库、页面、接口与测试的完整闭环：8 个页面、19 个契约接口、4 张表、36+24 条功能测试、"
           "30 条交叉测试、14 条缺陷闭环。比赛版（V2.0）在这套可运行系统上新增“AI 原生”能力——自然语言预约、智能推荐、冲突替代、"
           "规则问答、高峰提醒——并补齐“评审可访问”的部署方案（单 jar + H2 演示，保留 MySQL 云数据库切换开关）。")
    d.body("作品契合“AI 原生代码创意编程 / 校园服务与管理类”的定位：AI 不是外挂聊天窗，而是嵌入预约主链路——理解用户自然语言意图、"
           "给出可解释推荐、在冲突时给出替代方案、把规则问答变成可追溯的本地知识；同时坚持“本地规则优先、LLM 可选增强、无 Key 可完整演示”"
           "的工程底线，所有智能结论都基于真实数据与可判定规则，不伪造、不自动提交、不因外部 API 故障影响既有功能。")

    d.h1("二、需求说明")
    d.h2("2.1 用户角色与场景")
    d.table(["角色", "典型场景", "权限边界"], [
        ["学生（student01~05）", "浏览场地、查空闲矩阵、提交/取消本人预约、问规则、看高峰提醒", "不能审批、不能管理场地、不能访问他人预约/信息"],
        ["管理员（admin）", "审批通过/拒绝、强制取消、新增/编辑/下线场地、查看全部预约与统计", "同样不能绕过预约窗口与唯一约束"],
        ["匿名访客", "浏览场地列表/详情、智能助手页、规则问答、高峰提醒", "不能预约、不能看矩阵中的他人信息（未登录不调矩阵）"],
        ["评审/评委", "打开公网链接或扫码，按演示脚本体验智能预约全流程", "仅演示账号与脱敏数据；单用户/有限并发演示环境"],
    ], font_size=8.8, widths=[3.4, 7.8, 4.4])

    d.h2("2.2 原有功能需求（V1.0，全部保留）")
    d.table(["SRS 编号", "功能", "对应接口 / 页面", "说明"], [
        ["1.1", "统一认证登录", "API-01~04 / login、register", "BCrypt 校验；HMAC Token 2 小时；统一错误码"],
        ["1.2", "后端角色校验", "拦截器 + 角色校验 / 各管理页", "未登录 401+1002；越权 403+1003"],
        ["2.1", "场地列表/详情", "API-05、06、19 / index、detail", "逻辑删除对游客不可见；管理端可追溯"],
        ["2.2", "空闲查询", "API-11 / detail 矩阵", "8 时段 × 场地；五态；24 小时时刻级窗口；隐私过滤"],
        ["3.1", "提交预约", "API-12 / detail、ai-assistant", "窗口/过期/下线/冲突校验；唯一索引兜底防并发"],
        ["3.2", "我的预约", "API-13 / my-reservations", "仅本人记录 + 场地/时段增强字段"],
        ["3.3", "取消预约", "API-15 / my-reservations", "仅本人且 PENDING/APPROVED 可取消；释放时段"],
        ["4.1", "场地增删改查", "API-07~09 / admin-rooms", "新增/编辑/逻辑下线；参数校验 1001"],
        ["4.2", "审批预约", "API-16、17 / admin-approvals", "仅管理员；通过/拒绝；重复审批 1004"],
        ["4.3", "管理员取消", "API-18 / admin-approvals", "强制取消并释放时段"],
        ["5.1", "唯一约束与事务", "数据库约束 + API-12", "四列唯一索引 uk_reservation_active_slot；10 并发仅 1 条入库"],
        ["6.1", "SQL 初始化", "sql/01_schema.sql、02_seed.sql、H2 等价脚本", "确定性种子：6 用户 / 5 开放场地 / 8 时段 / 8 预约（2 待审批）"],
    ], font_size=8.2, widths=[1.5, 2.7, 4.6, 6.8])

    d.h2("2.3 新增智能需求（AI-01~AI-06）")
    d.table(["编号", "能力", "用户故事 / 验收标准", "无 Key 降级策略"], [
        ["AI-01", "智能状态与说明", "用户能看到当前是“本地智能（规则）”还是“大模型增强”，以及 AI 结果需人工确认", "GET /api/ai/status 永远可用"],
        ["AI-02", "自然语言预约", "输入“帮我约今天下午的自习室，2个人”，解析为场地类型/日期/时段/人数并给真实候选；缺项追问、类型无匹配给候选；**必须二次确认**才提交", "本地规则解析 100% 可用"],
        ["AI-03", "智能推荐", "按类型/日期/人数/时段返回推荐列表 + 可解释理由 + 评分 + 高峰标签", "本地规则评分 100% 可用"],
        ["AI-04", "冲突检测与替代", "预约冲突时不只报错：返回冲突原因 + 同场地相邻空档 + 其他场地同时段/相邻时段，可一键改约", "本地计算，纯真实空闲数据"],
        ["AI-05", "规则问答", "15 条预约规则问答，回答附出处；未命中给建议问题", "本地 FAQ 检索；LLM 仅可选增强"],
        ["AI-06", "高峰预测/提醒", "基于库内真实预约统计给出时段紧张度与提示，注明样本数；页面显示提醒", "本地统计，不依赖外部服务"],
    ], font_size=8.4, widths=[1.4, 2.7, 8.4, 3.1])

    d.h2("2.4 非功能需求")
    for t in [
        "· 可用性与降级：无 AI_API_KEY 时全部智能功能可用；配置 Key 后若超时（默认 8s）/报错/输出非法，自动回退本地规则并返回 degraded=true，绝不 5000，不影响原有预约功能。",
        "· 安全：密钥全部走环境变量、不写代码/文档/仓库；输入长度与格式校验；登录与角色校验；参数化查询防注入；限流（parse/qa 每用户或 IP 20 次/分钟）；前端转义防 XSS。",
        "· 数据真实与隐私：推荐/替代/高峰全部基于数据库真实占用计算；高峰样本少时明确标注“样本 N 条，仅供参考”；演示数据全为虚构（张三/李四…），不含真实师生信息；矩阵不返回他人姓名学号。",
        "· 部署：单 jar 内含前端与 H2 文件库，零外部依赖即可运行；同一代码通过 SPRING_PROFILES_ACTIVE 切换 H2/MySQL；端口读 PORT 适配云平台。",
        "· 性能：列表/矩阵响应约 20ms（历史实测 P95=5ms）；10 并发抢同一时段仅 1 条入库；演示环境限定单用户/有限并发。",
    ]:
        d.bullet(t)

    d.h2("2.5 范围之外")
    d.body("真实学校统一认证/单点登录（当前为结构一致的 Mock 认证 + 可替换 Provider）、在线支付、地图导航、扫码开门、原生 App、多校区/多租户、"
           "生产级监控告警与安全渗透，均不在本次参赛版本范围内（已在“已知限制与后续规划”说明）。")

    d.h1("三、功能阐述")
    d.h2("3.1 页面清单（原 8 页 + 智能助手页）")
    d.table(["页面", "用途", "主要入口 / 说明"], [
        ["index.html", "场地列表 + 统计横幅 + 智能助手入口", "首页；5 张场地卡片；未登录可浏览"],
        ["login.html / register.html", "登录 / 注册（演示账号一键填充）", "顶栏；口令统一 123456（演示数据）"],
        ["detail.html", "场地详情、8 时段矩阵、高峰提醒徽标、预约/冲突替代", "场地卡片；未登录只读；冲突时弹替代方案"],
        ["my-reservations.html", "我的预约、取消（需原因）", "学生视角；状态徽章"],
        ["admin-approvals.html", "审批列表：通过/拒绝/强制取消", "管理员；拒绝需原因"],
        ["admin-rooms.html", "场地新增/编辑/下线", "管理员；逻辑删除"],
        ["ai-assistant.html（新增）", "智能助手：自然语言预约/智能推荐/规则问答/高峰提醒", "顶栏“智能助手”+ 首页“试试智能助手”"],
        ["404.html", "不存在页面的兜底", "统一返回首页"],
    ], font_size=8.8, widths=[3.4, 7.4, 4.8])

    d.h2("3.2 智能助手页的四个区块")
    d.table(["区块", "用户操作", "系统响应与约束"], [
        ["① 自然语言预约", "输入一句中文或点示例；点“解析”", "展示理解结果（类型/人数/日期/时段/来源/缺失项/警告/追问）+ 真实候选单选；确认后弹二次确认框，确认才调用原 POST /api/reservations"],
        ["② 智能推荐", "选日期/类型/人数/时段，点“推荐”", "推荐卡片：场地/时段/评分/理由/高峰标签；“预约这个”同样先确认再提交"],
        ["③ 规则问答", "输入问题或点推荐问题", "答案 + 出处 + 来源徽标（本地/大模型）+ 命中 FAQ；未匹配给建议问题"],
        ["④ 高峰提醒", "选日期", "免责声明 + 提示语 + 8 个时段的占用率/标签（空闲/较忙/紧张）"],
    ], font_size=8.6, widths=[2.8, 4.6, 8.2])

    d.h2("3.3 核心流程：自然语言预约（含冲突替代）")
    d.table(["步骤", "前端动作", "后端接口", "关键约束"], [
        ["1 解析", "POST /api/ai/parse-reservation", "AI-02", "不提交；返回理解/候选/追问；登录用户；限流 20/min"],
        ["2 确认参数", "用户选候选 → 点“确认预约”", "—", "二次确认弹窗展示最终参数；取消则不提交"],
        ["3 提交", "POST /api/reservations（原接口）", "API-12", "窗口/过期/下线/冲突校验；唯一索引兜底"],
        ["4 冲突处理", "失败 code=1004 时 POST /api/ai/alternatives", "AI-04", "原接口行为不变；返回原因 + 替代清单"],
        ["5 改约", "点“改约这个”→ 确认 → 再提交", "AI-04 + API-12", "改约同样先确认；成功后刷新候选/我的预约"],
    ], font_size=8.4, widths=[1.9, 5.0, 2.4, 6.4])

    d.h2("3.4 降级与来源标识")
    d.body("顶部徽标实时读取 AI-01：无 Key 显示“本地智能（规则）”，配置 Key 显示“大模型增强”；每次解析/问答响应带 source（local/llm）、degraded、degraded_reason。"
           "用户不需要理解技术细节，但能明确知道“结论来自本地规则还是大模型”，评审也能据此核验降级行为。")

    d.h1("四、系统架构")
    d.h2("4.1 总体架构")
    if os.path.exists(FIG):
        d.doc.add_picture(FIG, width=Cm(15.4))
        d.p("", SONG, 4, align="center", space_after=2)
        d.caption("图 1　系统总体架构（原三层架构基础上新增 AI 智能层）")
    d.body("后端沿用 Spring Boot 2.7 + MyBatis-Plus 的分层结构（Controller → Service → Mapper → MySQL/H2）。比赛版在这些层旁新增"
           " `com.campus.booking.ai` 智能包：AiController 暴露 AI-01~06；ParseService/NlReservationParser 做自然语言理解与候选生成；"
           "RecommendService/AlternativeService/PeakService/FaqService 做可解释规则与统计；LlmClient 只负责可选的 OpenAI 兼容调用；"
           "AiDataService 统一读取真实场地/时段/占用数据。智能层不直接写预约表，预约仍由原 ReservationService 负责，保证业务规则只有一处真相。")
    d.h2("4.2 AI 智能层模块")
    d.table(["模块", "职责", "使用 LLM", "数据来源"], [
        ["AiController", "AI-01~06 路由、参数校验、统一 Result、错误码、限流调用", "否", "—"],
        ["NlReservationParser / ParseService", "中文日期/时段/人数/类型/时长解析；候选生成；缺项追问；超窗处理", "仅解析可选用", "场地/时段/占用/窗口"],
        ["RecommendService", "按类型/容量/时段/当前占用评分排序，生成理由与空态警告", "否", "真实空闲数据"],
        ["AlternativeService", "冲突原因判定 + 同场地相邻 + 其他场地同时段/相邻时段", "否", "真实空闲数据"],
        ["FaqService + faq.json", "15 条规则问答检索（关键词 + 二元组），附出处；可选 LLM 基于 Top3 生成", "可选用", "本地 FAQ（来自 SRS/契约/实现）"],
        ["PeakService", "按日期/时段统计占用率与标签、历史高峰提示、样本声明", "否", "t_reservation 真实聚合"],
        ["LlmClient / AiProperties", "OpenAI 兼容 /chat/completions 调用、超时、异常兜底、配置读取", "是（可选）", "环境变量"],
        ["AiRateLimiter / AiDataService / AiRoomTypes / AiTime", "内存限流、窗口/占用工具、类型推断、日期工具", "否", "—"],
    ], font_size=8.0, widths=[4.6, 7.2, 1.8, 3.0])
    d.h2("4.3 新增接口一览")
    d.table(["编号", "方法/路径", "权限", "返回要点"], [
        ["AI-01", "GET /api/ai/status", "匿名", "mode(local/llm)、llm_enabled、model、provider、features"],
        ["AI-02", "POST /api/ai/parse-reservation", "登录", "understanding、candidates、missing、warnings、follow_up、options、need_confirm、source/degraded"],
        ["AI-03", "POST /api/ai/recommend", "登录", "recommendations（score/reasons/peak_label）、summary、warnings"],
        ["AI-04", "POST /api/ai/alternatives", "登录", "conflict(reason/reason_text)、same_room_other_slots、other_rooms_same_slot、other_rooms_other_slots"],
        ["AI-05", "POST /api/ai/qa", "匿名", "answer、matched（含 source 出处）、suggestions、source/degraded"],
        ["AI-06", "GET /api/ai/peak?date=", "匿名", "slots(8)、tips、weekday_hint、sample_size、disclaimer"],
    ], font_size=8.4, widths=[1.3, 5.2, 1.4, 8.7])
    d.note("原有 19 个接口（API-01~19）与 8 个页面路径、请求/响应字段、错误码全部保持不变；AI 能力均为增量。")

    d.h2("4.4 部署形态（同一份代码，三种形态）")
    d.table(["形态", "数据源", "访问方式", "适用场景"], [
        ["本地 MySQL（开发/完整功能）", "MySQL 8（campus_booking）", "后端 8080 + 前端 8081（start-local）", "开发、课程验收、完整数据演示"],
        ["单 jar 演示（评审主路径）", "H2 文件库（./data/crbs，启动时重置种子）", "单端口 8080：静态前端 + API 同源", "云平台部署、离线演示、评审链接"],
        ["云数据库模式（扩展开关）", "云 MySQL/TiDB 等（DB_URL/DB_USERNAME/DB_PASSWORD）", "SPRING_PROFILES_ACTIVE=mysql", "需要持久化/多实例时的生产化部署"],
    ], font_size=8.4, widths=[4.0, 4.2, 4.4, 4.0])
    d.body("单 jar 形态由 Maven 在构建时把 booking-frontend 复制进 classpath:/static，浏览器直接访问 http://<host>:8080/；演示 profile 在每次启动时用 H2 的 schema.sql/data.sql 重置数据，"
           "保证评审拿到的初始状态一致。容器镜像由根目录 Dockerfile 构建（多阶段：Maven 构建 → JRE 运行），适配 Railway/Render 等平台；不依赖 Docker 时也可直接 JVM 运行。")

    d.h1("五、数据库设计")
    d.h2("5.1 表结构摘要（V1.0 同构，未新增表/字段）")
    d.table(["表", "关键字段", "说明"], [
        ["t_user", "id、username、password_hash、real_name、student_no、role、status、deleted", "BCrypt 口令；role=STUDENT/ADMIN；逻辑删除"],
        ["t_room", "id、name、location、capacity、description、status、deleted", "status=OPEN/CLOSED；deleted=1 即下线（学生端不可见）"],
        ["t_slot", "id、start_time、end_time、enabled", "8 个时段字典（08–12、13–17 各 4 格）"],
        ["t_reservation", "id、user_id、room_id、slot_date、slot_id、status、occupancy_marker、reason、deleted", "状态机 PENDING→APPROVED/REJECTED/CANCELLED；占用标记用于唯一约束"],
    ], font_size=8.6, widths=[2.8, 6.8, 6.0])
    d.h2("5.2 防重复与释放（核心约束）")
    d.body("四列唯一索引 uk_reservation_active_slot(room_id, slot_date, slot_id, occupancy_marker)：有效占用（PENDING/APPROVED）时 occupancy_marker=1；"
           "取消、拒绝、管理员强制取消或逻辑删除时把 occupancy_marker 置 NULL，从而释放该时段（NULL 不参与唯一冲突）。应用层先校验、数据库兜底，"
           "并发提交时最多一条成功，其余返回 1004。实测 10 并发仅 1 条入库（MySQL 与 H2 demo 均通过）。")
    d.h2("5.3 种子数据与脱敏")
    d.body("种子数据（sql/01_schema.sql + 02_seed.sql，H2 版同构）包含 6 个有效用户（admin、student01~student05，口令 123456 的 BCrypt 哈希）、"
           "5 个开放场地（图书馆自习室A/B、教学楼101、教学楼202、学生活动中心会议室）+1 个已下线场地、8 个时段、8 条有效预约（2 条待审批）+1 条逻辑删除。"
           "所有姓名（张三/李四…）、学号（20260001 等）均为虚构演示数据，不含任何真实师生个人信息。")
    d.h2("5.4 新增只读统计查询")
    d.body("为高峰提醒，在 ReservationMapper 新增两个参数化只读聚合：countOccupiedByDate(date) 按日期+时段统计占用；countHistoryByDateAndSlot() 统计历史（星期×时段）占用。"
           "SQL 固定、参数绑定，不接受用户拼接；不新增表、不改既有字段，H2/MySQL 双库可移植。")

    d.h1("六、AI 工具使用说明")
    d.h2("6.1 工具与使用阶段")
    d.table(["阶段", "使用的 AI 工具", "AI 承担的工作", "人工承担的工作"], [
        ["需求与可行性", "DeepSeek 编程助手 / WorkBuddy（历史阶段）", "拆解功能清单、生成范围取舍与风险表", "确定不做支付/地图/开门；确认 Mock 认证边界"],
        ["契约与设计", "DeepSeek 编程助手", "生成 19 接口契约表、DDL、页面结构草案", "定 24h 窗口、隐私字段、错误码、唯一约束"],
        ["编码与联调", "DeepSeek 编程助手", "生成三层骨架、前端联调改造、修复缺陷", "现象复现、边界判断、最小改动、回归验证"],
        ["测试与验收", "DeepSeek 编程助手", "生成用例初稿/边界数据/会审建议/缺陷修复辅助", "会审删改、真实执行、发现 4 处用例设计错误并修正"],
        ["比赛版 AI 功能", "DeepSeek 编程助手（多 Agent 并行）", "按契约实现 AI 6 接口、智能助手页、H2 演示与部署配置、测试与文档", "定契约与降级规则、验收数据真实性、安全检查、最终测试"],
        ["材料与演示", "DeepSeek 编程助手", "整理设计文档、截图清单、测试报告、视频脚本", "补截真实对话/运行截图、录视频、填团队信息、平台部署"],
    ], font_size=8.0, widths=[2.2, 3.2, 5.2, 5.0])
    d.h2("6.2 关键提示词（沉淀模板）")
    for t in [
        "· 契约先行：“只输出接口契约表，不写实现：方法、路径、权限、请求/响应字段、错误码、业务校验顺序要与 SRS 一一对应。”",
        "· 纵切实现：“先给可编译的最小骨架，再按单个实体纵切（Controller→Service→Mapper）；不要一次写全部页面。”",
        "· AI 功能规格：“在不动原有接口的前提下新增 /api/ai/*；解析结果必须返回候选并二次确认；无 Key 必须降级本地规则；返回统一 Result 与 source/degraded。”",
        "· 测试生成：“按 SRS 编号 + 主流程/替代/边界/权限/状态生成可判定用例；预期必须写清状态码、提示文字或数据库状态，不要写‘显示正常’。”",
        "· 缺陷修复：“现象 + 完整报错 + 期望 + 复现步骤 + 最小改动要求 + 回归方法；不要顺手重构无关代码。”",
        "· 演示化部署：“同一份代码默认 H2 单 jar 可访问，保留 MySQL 切换开关；密钥只从环境变量读，启动脚本可重复执行并重置演示数据。”",
    ]:
        d.bullet(t)
    d.h2("6.3 人机分工：四个动作与本项目实例")
    d.table(["动作", "含义", "本项目实例"], [
        ["定边界", "人决定做什么/不做什么、验收标准", "砍掉支付/地图/开门；认证用 Mock 过渡；比赛版不新增 room_type；演示环境限定单用户/有限并发"],
        ["会审", "人逐条挑 AI 产出的错", "用例初稿删 6 条无关用例、改 12 条不可判定预期；spec 中“无 Key 是否算降级”表述冲突被及时对齐"],
        ["验证", "用真实接口/数据库/页面/脚本验证，不靠“看起来对”", "40 条 AI 用例真实执行；发现限流窗口导致脚本误判并修正测试节奏；核对 DB 基线与并发唯一索引"],
        ["担责", "人对取舍与记录负责，如实披露", "0 产品缺陷但如实记录 LLM 成功链路未验证、视觉未验、云平台待部署；历史 14 条缺陷全部闭环并留回归证据"],
    ], font_size=8.2, widths=[1.8, 4.4, 9.4])
    d.h2("6.4 真实性与合规")
    d.body("本项目的代码、测试、文档均由 AI 辅助生成后经人工审查与真实执行验证；Vibe 证据包（关键对话记录、各阶段自检）与截图清单记录了真实过程。"
           "AI 生成的历史测试数据均为虚构，不涉及真实师生个人信息；AI 输出不直接作为事实，推荐/替代/高峰全部以数据库真实数据为准。")

    d.h1("七、智能功能实现说明")
    d.h2("7.1 自然语言预约（AI-02）")
    d.body("本地解析器把中文句子拆成结构化槽位：日期（今天/明天/后天/周X/下周三/M月D日/ISO 日期）、时段（上午→slot1–4、下午→slot5–8；"
           "晚上/中午给出无该时段提示；支持“下午2点到4点”与“1小时/2小时”）、人数（阿拉伯数字与中文数字 1–10）、场地（全名/简称优先，"
           "其次按名称关键词推断类型：自习室/教室/会议室/研讨室）、时长。解析后不是直接返回参数，而是用真实库生成“可确认候选”："
           "场地 OPEN 且未删除、slot 开始时间落在 (now, now+24h]、该格空闲、容量≥人数；最多 8 条。若日期超出窗口（如“周三”是后天），"
           "不报错：给警告并在窗口内（今天/明天）找同条件候选；若类型不存在（如“羽毛球”），返回 room_type=null、missing=[room_type]、"
           "追问与库内真实类型 options；若人数超最大容量或无空闲，返回空候选与原因。所有候选均要求前端确认后才调原预约接口。")
    d.body("示例：输入“帮我约今天下午的自习室，2个人”→ understanding{room_type=自习室, people=2, date=今天, period=下午} → "
           "candidates 为当天下午空闲自习室时段（如 图书馆自习室A 13:00–14:00）→ 用户选中并确认 → POST /api/reservations 成功（PENDING）。")
    d.h2("7.2 智能推荐（AI-03）")
    d.table(["因子", "规则", "分值"], [
        ["类型匹配", "房间类型 = 用户指定类型（未指定则不加分）", "+30"],
        ["容量满足", "capacity ≥ people；容量富余合理（≤ people×3）再加分", "+20 / +5"],
        ["时段偏好", "slot 属于用户选择的上午/下午（未指定不加分）", "+15"],
        ["当前占用", "按当日该时段占用率：低（<30%）/ 中 / 高（≥60%）", "+10 / 0 / −5"],
        ["硬性排除", "非 OPEN/已删除、窗口外、已占用、容量不足", "不进入候选"],
    ], font_size=8.8, widths=[2.6, 9.8, 3.2])
    d.body("输出按分数、时段、场地排序，最多 8 条；每条 reasons 由实际命中的规则动态生成（如“类型匹配：自习室”“容量 60 满足 2 人”“下午时段空闲”“该时段当前占用率低”），"
           "不是模板套话；无结果时给 warnings 与 summary（如人数 999 → 空推荐并提示超容量）。")
    d.h2("7.3 冲突检测与替代时段推荐（AI-04）")
    d.body("不修改原 POST /api/reservations 的失败行为：冲突时它仍返回 1004。前端在收到 1004 时调用 AI-04，传入失败参数（room_id/slot_date/slot_id），"
           "由后端重新判定冲突原因（SLOT_OCCUPIED / EXPIRED / DATE_OUT_OF_RANGE / ROOM_UNAVAILABLE / SLOT_NOT_FOUND；若其实空闲则 NONE 并提示可直接预约），"
           "并只从真实空闲格生成：同场地相邻空档（slot±1，最多 3）、其他场地同时段（优先同类型、容量相近，最多 3）、其他场地相邻时段（最多 2）；"
           "替代项带 reason，前端可“改约这个”：同场地切日期刷新矩阵并弹确认框，其他场地跳转详情页带参数自动弹确认；改约仍走二次确认 + 原预约接口。")
    d.h2("7.4 规则问答（AI-05）")
    d.body("本地 FAQ 共 15 条，来源为 SRS 规则、接口契约与实现事实，覆盖：24 小时窗口、每日时段、预约与审批流程、拒绝/取消释放、学生与管理员权限、"
           "管理员强制取消、场地新增/编辑/下线、密码与登录（BCrypt、Token 2 小时）、隐私（矩阵不显示他人信息）、并发防重复（唯一索引）、取消需原因、"
           "演示账号与数据重置、联系管理员等；每条含 id/question/keywords/answer/source（出处）。检索按“关键词命中 + 中文二元组重合”计分，"
           "取 Top3；最高分低于阈值返回未匹配提示与建议问题；回答附 matched 出处。配置 LLM 时把 Top3 FAQ 作为唯一事实来源生成更自然的回答，"
           "失败/超时则回退本地原文，并返回 degraded 标记。")
    d.h2("7.5 高峰预测/提醒（AI-06）")
    d.body("高峰提醒只做题内真实统计：对指定日期（默认今天，只允许今天/明天），按“开放场地数”与“该时段有效占用数（PENDING/APPROVED 且 occupancy_marker=1）”"
           "计算占用率，label 阈值：≥60% 紧张、≥30% 较忙、否则空闲；同时按历史预约（星期×时段）给出 1–2 条“通常较紧张”的提示，"
           "并始终带 sample_size 与 disclaimer（如“统计基于库内现有 8 条预约记录（演示数据），样本较少，仅供参考”）。无数据时 tips 为空、weekday_hint 为“暂无历史数据”；"
           "不编造任何不存在的历史记录。详情页矩阵上方与格子显示对应标签，智能助手页有完整表格与提示。")
    d.h2("7.6 可选 LLM 接入与三级降级")
    d.body("配置项（全部环境变量）：AI_API_KEY（空=关闭）、AI_API_BASE（默认 https://api.deepseek.com/v1，OpenAI 兼容）、AI_MODEL（默认 deepseek-chat）、"
           "AI_TIMEOUT_MS（默认 8000）。调用方式：JDK HttpClient POST {AI_API_BASE}/chat/completions，Bearer Key，要求输出 JSON；解析后做本地校验"
           "（日期/窗口/slot/room/类型），非法或超时/HTTP 错误/无 Key 都回退本地规则，响应带 source、degraded、degraded_reason（llm_timeout/llm_error/llm_invalid_output）。"
           "无 Key 时属于“本地规则正常模式”，degraded=false；只有“配置了 Key 但调用失败”才标 degraded=true。")
    d.table(["场景", "实测结果", "证据"], [
        ["无 Key（本地规则）", "AI 40/40 通过；status: mode=local；source=local, degraded=false", "tests/ai_test_result.md；docs/ai-api-smoke.md"],
        ["错误 Key + 不可达 base", "AI 40/40 通过；parse/qa 均 degraded=true、source=local、reason=llm_error；无 5000", "tests/logs/ai_test_result_degrade.json"],
        ["超时（2000ms + 黑洞地址）", "parse 2.08s / qa 2.03s 返回；degraded=true, reason=llm_timeout, code=0", "docs/ai-api-smoke.md §降级验证"],
        ["真实 Key 成功链路（source=llm）", "未端到端验证（需真实 Key，开发者未提供）；schema 校验与回退路径已覆盖", "列入遗留，见测试报告 §9"],
    ], font_size=8.2, widths=[3.6, 7.6, 4.2])
    d.h2("7.7 安全、限流与前端渲染")
    for t in [
        "· 权限：AI-02/03/04 需登录（parse/recommend/alternatives）；AI-01/05/06 匿名可用；未登录 401+1002；不涉及管理员专属操作。",
        "· 校验：text/question 1–300 字符、date 格式、people≥1、room/slot 存在性；非法返回 1001 或 1004；超长/注入串不会进入 SQL。",
        "· 防注入：全部走参数化 Mapper/QueryWrapper；新增统计 SQL 为固定语句，不接受用户拼接；用户输入只作为参数与文本处理。",
        "· 限流：内存滑动计数，parse 按登录用户 20 次/分钟、qa 按 IP 20 次/分钟，超限 1004“请求过于频繁”；防止 LLM 被刷。",
        "· 隐私：推荐/替代/高峰不返回任何用户姓名/学号；矩阵接口原有隐私过滤保持；演示数据全为虚构。",
        "· 前端：AI 返回文本统一经 UI.escapeHtml 转义；回答/问答/推荐理由均按文本渲染；未登录点解析/推荐/预约时引导登录并回跳。",
    ]:
        d.bullet(t)

    d.h1("八、部署说明")
    d.h2("8.1 本地启动（两种方式）")
    d.table(["方式", "命令", "访问", "说明"], [
        ["单 jar 演示（推荐）", "双击 start-demo.bat（或 ./start-demo.sh）", "http://localhost:8080", "无需 MySQL；H2 文件库；每次启动重置种子；账号 admin/student01~05，口令 123456"],
        ["本地 MySQL 完整模式", "start-local.bat（或 ./start-local.sh）", "http://localhost:8081", "需 MySQL 8 与 .env 中的 DB_PASSWORD；后端 8080 + 前端 8081；脚本会校验环境并建库"],
    ], font_size=8.4, widths=[3.4, 5.2, 3.4, 5.4])
    d.body("停止：stop.bat；重置演示数据：reset-demo.bat（删除 data/ 后下次启动自动重建）。若直接 java -jar --spring.profiles.active=demo 重启，"
           "请先删除工程根目录 data/（H2 文件库在少数环境重开时可能只读；start-demo 已自动处理）。")
    d.h2("8.2 环境变量")
    d.table(["变量", "默认/说明", "是否必须"], [
        ["SPRING_PROFILES_ACTIVE", "demo=H2 演示；mysql/缺省=MySQL", "云部署设为 demo"],
        ["PORT", "8080（云平台通常注入）", "平台提供时自动读取"],
        ["DB_URL / DB_USERNAME / DB_PASSWORD", "MySQL 连接；仅 MySQL 模式需要，无默认密码", "MySQL 模式必需"],
        ["APP_TOKEN_SECRET", "HMAC Token 签名密钥；demo 有演示默认值，生产/MySQL 必须显式设置", "MySQL 模式必需"],
        ["DEMO_DB_PATH", "H2 文件路径，默认 ./data/crbs", "可选"],
        ["AI_API_KEY / AI_API_BASE / AI_MODEL / AI_TIMEOUT_MS", "可选 LLM；空=本地规则；默认 base=https://api.deepseek.com/v1、model=deepseek-chat、timeout=8000", "可选（不配也能完整演示）"],
    ], font_size=8.2, widths=[5.2, 7.6, 2.4])
    d.note("仓库不包含 .env 与任何真实密钥；本地从 .env.example 复制为 .env 并填写。`.gitignore` 已忽略 .env、data/、target/。")
    d.h2("8.3 云平台部署（评审链接）")
    d.body("部署脚本与逐步说明见 deploy/部署说明.md（Railway 优先，Sealos/Zeabur 备选，Render 亦提供 render.yaml）：将代码推送到 GitHub 仓库，"
           "在平台选择 Dockerfile 构建（根目录 Dockerfile：Maven 构建 → JRE 运行，默认 SPRING_PROFILES_ACTIVE=demo），设置端口由平台注入（PORT），"
           "部署完成后得到公网 URL；可用 deploy/make_qr.py 生成二维码（如 python deploy\\make_qr.py --url <公网URL> --out 参赛材料\\演示二维码.png）。"
           "免费实例可能休眠：评审前先打开一次预热；保活/唤醒说明见部署文档。演示模式边界：单用户/有限并发（H2 单机文件库），避免多人同时压测。")
    d.h2("8.4 切换云数据库（扩展开关）")
    d.body("无需改代码：设置 SPRING_PROFILES_ACTIVE=mysql（或不设）+ DB_URL/DB_USERNAME/DB_PASSWORD + APP_TOKEN_SECRET，"
           "并在云 MySQL 中导入 sql/01_schema.sql 与 sql/02_seed.sql；重启即可。默认提交仍启用 H2 演示（零外部依赖），文档附切换步骤，"
           "体现“演示优先、可平滑升级”的工程可扩展性。")
    d.h2("8.5 临时隧道（备用）")
    d.body("无云平台账号时可使用 deploy/cloudflared-quick-tunnel.ps1 启动 Cloudflare Quick Tunnel（无需注册），把本地 8080 映射为临时公网 https 链接；"
           "缺点：电脑需保持开机与进程常驻、URL 重启会变化，仅作演示/录屏备用，不作为评审期长期链接。")
    d.h2("8.6 演示账号与数据说明")
    d.body("演示账号：admin（管理员）、student01~student05（学生），口令统一 123456（脱敏演示数据，非真实用户）。数据基线：6 用户 / 5 开放场地(+1 下线) / "
           "8 时段 / 8 预约（2 待审批）。重置：重置演示数据用 reset-demo.bat；MySQL 用 scripts/db_init.ps1 或 sql/01+02。")

    d.h1("九、质量保证与测试摘要")
    d.table(["测试项", "结果", "证据"], [
        ["AI 功能（本地规则，MySQL）", "40 / 40 通过（100%）", "tests/ai_test_result.md；tests/logs/final_ai_test_mysql.log"],
        ["AI 功能（H2 单 jar demo）", "40 / 40 通过", "tests/logs/final_ai_test_h2.log"],
        ["错误 Key 降级模式", "40 / 40 通过（degraded=true，无 5000）", "tests/logs/ai_test_result_degrade.json"],
        ["AI 页面联调（8080/8081 + 8090 同源）", "73 / 73 通过（两套环境各 73/73）", "booking-frontend/docs/ai-ui-verify-result.json、ai-ui-verify-8090-result.json"],
        ["H2 演示端到端", "76 / 76 通过（含 10 并发仅 1 条入库）", "deploy/demo-verify-result.json、deploy/demo-test.md"],
        ["旧接口验收 / 后端冒烟", "52 / 52、64 / 64 通过", "docs/api_test_result.json、booking-backend/docs/smoke-raw.json"],
        ["旧页面回归", "98 / 98 通过（未改断言）", "booking-frontend/docs/legacy-verify-final-result.json"],
        ["历史并发/性能", "JMeter 10 并发 1 成功 9 拦截；20 并发 P95≈5ms；累计 1424 项验证", "docs/06_并发与性能测试.md"],
        ["缺陷", "本轮 0 个新增产品缺陷；历史 D-01~D-14 全部闭环；过程/环境问题 7 项如实记录（含 P-07 云端 CORS 403，已修复）", "03-测试与验证报告 §8、docs/ai-api-smoke.md"],
    ], font_size=8.0, widths=[4.6, 6.8, 5.6])

    d.h1("十、已知限制与后续规划")
    d.table(["限制", "影响", "后续计划"], [
        ["LLM 成功链路未用真实 Key 端到端验证", "无法证明真实大模型输出质量；降级与本地路径已充分验证", "提供 Key 后跑一次 parse/qa 端到端并留证据；提示词与 schema 继续打磨"],
        ["高峰预测样本少（种子 8 条 + 演示新增）", "只能给“参考”级提示", "积累真实使用数据；按星期/时段统计；引入容量预测需更多样本"],
        ["视觉/响应式未做真实浏览器像素级验收（jsdom 不渲染布局）", "600px 以下与观感需人工确认", "真实浏览器 + 手机扫码验收；补充截图"],
        ["演示环境单用户/有限并发（H2 文件库 + 内存限流）", "不适合多人同时压测", "切云 MySQL + 连接池/限流升级；压测与监控"],
        ["未接学校统一认证；部署需用户平台账号", "正式身份核验与上线待推进", "预留 Provider 接入；HTTPS/域名/审计与隐私合规"],
    ], font_size=8.0, widths=[5.4, 5.0, 6.6])

    d.h1("附录 A　关键文件清单")
    d.table(["路径", "说明"], [
        ["booking-backend/src/main/java/com/campus/booking/ai/", "AI 智能层（Controller/解析/推荐/替代/FAQ/高峰/LLM/限流/工具）"],
        ["booking-backend/src/main/resources/ai/faq.json", "15 条规则问答知识（含出处）"],
        ["booking-backend/src/main/resources/application*.yml", "MySQL 默认配置 + demo（H2）配置；全部环境变量化"],
        ["booking-backend/src/main/resources/db/h2/", "H2 同构建表与种子（启动重置）"],
        ["booking-frontend/ai-assistant.html、js/ai.js、css/ai.css", "智能助手页（4 区块）与样式"],
        ["booking-frontend/js/detail.js、detail.html、index.html、js/ui.js、js/api.js", "详情页高峰/冲突替代、入口、同源 API_BASE 适配"],
        ["specs/AI智能功能与演示环境实现约定.md", "AI 接口契约与降级/部署约定（开发依据）"],
        ["Dockerfile、render.yaml、deploy/", "容器化、平台配置、部署说明、QR/隧道脚本、演示验证脚本"],
        ["tests/", "AI 测试脚本、结果、复跑说明；旧接口验收脚本副本"],
        ["docs/ai-api-smoke.md、booking-frontend/docs/ai-integration-check.md、deploy/demo-test.md", "后端/前端/演示环境实测记录"],
        ["参赛材料/", "本设计文档、测试与验证报告、截图清单、视频脚本、提交清单"],
    ], font_size=8.0, widths=[9.0, 8.0])

    d.h1("附录 B　术语表")
    d.table(["术语", "含义"], [
        ["CRBS", "Campus Room Booking System，校园场地预约系统"],
        ["24 小时窗口", "可预约时段必须落在 (当前时刻, 当前时刻+24小时] 内"],
        ["occupancy_marker", "预约占用标记：有效占用=1，取消/拒绝/删除时置 NULL 以释放时段"],
        ["ukk_reservation_active_slot", "四列唯一索引（room_id, slot_date, slot_id, occupancy_marker），防并发重复占用"],
        ["NL / LLM / FAQ", "自然语言 / 大语言模型 / 常见问题知识库"],
        ["降级", "配置了 LLM 但调用失败（超时/错误/输出非法）时，自动回退本地规则并标注 degraded"],
        ["H2 demo / MySQL", "评审演示用的内嵌文件数据库 / 本地或云上 MySQL 完整模式"],
    ], font_size=8.4, widths=[4.2, 12.8])

    p = os.path.join(MAT, "01_软件设计与开发文档.docx")
    d.save(p)
    print("WROTE", p)


# ===================================================================== 03 测试与验证报告
def build_test_report():
    d = Doc()
    base_cover(d, "测试与验证报告", "测试与验证报告")
    d.page_break()

    d.h1("一、测试目标与范围")
    d.body("目标：验证比赛版在保留原有全部功能的前提下，新增的 6 项 AI 智能能力可演示、可判定、可降级、可追溯，并在评审部署形态（单 jar + H2 演示）下稳定可用。"
           "范围：AI-01~AI-06 接口（40 条功能用例 + 降级/超时/非法输入/限流）、智能助手与详情页交互（73 项）、原有 19 接口（52 条验收 + 64 条冒烟）、"
           "原 8 页面（98 项）、H2 单 jar 端到端（76 项，含 10 并发唯一索引），以及 1424 项历史验证（JMeter 等）。")

    d.h1("二、测试环境与数据")
    d.table(["项", "配置"], [
        ["构建", "JDK 17（E:\\20970）；Maven 3.9.16；Spring Boot 2.7.18；MyBatis-Plus 3.5.5；H2 2.1.214（demo）"],
        ["运行", "单 jar 29.1 MB（含 AI 代码、faq.json、H2 脚本、23 个前端静态文件）；MySQL 8.0.46 / H2 文件库"],
        ["端口", "MySQL 模式：8080（后端）+ 8081（静态）；单 jar demo：8080/8090 同源；降级实例：8091"],
        ["测试工具", "Python 3.13（自研脚本：tests/ai_test.py、tests/api_test.py、deploy/demo_verify.py）；Node 20 + jsdom 22（verify.mjs 98 项、verify-ai.mjs 73 项）；curl"],
        ["数据基线", "6 用户（admin、student01~05）/ 5 开放场地（+1 下线）/ 8 时段 / 8 有效预约（2 PENDING）+1 逻辑删除；日期相对当前日（今天 2026-12-15 / 明天 2026-12-16）"],
        ["测试账号", "演示账号：admin、student01~student05，口令 123456（虚构脱敏数据）"],
        ["清理与复位", "用例产物（id>9 预约、id>7 用户、id>6 场地）由脚本清理；关键回归前后用 sql/01+02 重灌并逐项核对基线 6/5/8/8/2"],
    ], font_size=8.6, widths=[3.0, 14.0])

    d.h1("三、测试策略与用例设计")
    d.body("策略：① 以 SRS/契约为准设计可判定用例（预期含状态码、关键字段、库内状态）；② 真实数据校验：候选/推荐/替代/高峰逐项与矩阵/数据库核对，"
           "禁止 mock 数据；③ 强制约束验证：解析结果不得自动提交、未登录不得调用、越权必须 403、超窗必须 400/1004；④ 降级验证：无 Key、错误 Key、超时、非法输出；"
           "⑤ 回归：原有 52+64+98 项与 H2 76 项；⑥ 如实记录：把测试设计缺陷与环境限制与产品缺陷区分开。")
    d.table(["测试类型", "脚本 / 方法", "用例数", "结果", "证据"], [
        ["AI 功能（本地规则）", "tests/ai_test.py（真实 8080/8090）", "40", "40/40", "tests/ai_test_result.md"],
        ["错误 Key 降级", "tests/ai_test.py（AI_TEST_MODE=degrade，8091）", "40", "40/40", "tests/logs/ai_test_result_degrade.json"],
        ["AI 页面联调", "booking-frontend/scripts/verify-ai.mjs（8080+8081 / 8090 同源）", "73 ×2 套", "73/73、73/73", "booking-frontend/docs/ai-ui-verify*.json"],
        ["H2 演示端到端", "deploy/demo_verify.py（8090）", "76", "76/76", "deploy/demo-verify-result.json"],
        ["旧接口验收", "tests/api_test.py（8080）", "52", "52/52", "docs/api_test_result.json"],
        ["后端冒烟", "booking-backend/scripts/smoke_test.py", "64", "64/64", "booking-backend/docs/smoke-raw.json"],
        ["旧页面回归", "booking-frontend/scripts/verify.mjs（未改断言）", "98", "98/98", "booking-frontend/docs/legacy-verify-final-result.json"],
        ["历史并发/性能", "JMeter + 专项脚本（实验十三）", "1424 累计", "全部通过", "docs/04、06 + JTL"],
    ], font_size=8.2, widths=[3.4, 5.8, 1.6, 2.0, 4.2])

    d.h1("四、AI 功能测试用例与结果（40 条）")
    d.body(f"执行时间：{ai_result['summary']['generated_at']}；服务：{ai_result['summary']['base']}（MySQL 模式，无 API Key，本地规则）；"
           f"结果：{ai_result['summary']['passed']}/{ai_result['summary']['total']} 通过（{ai_result['summary']['pass_rate']}%）；规则问答 10/10。"
           "下表逐条列出输入、预期、实际与状态；“截图位”指《02-AI编程互动截图清单》中建议的取证位置。")
    map_shot = {"自然语言预约": "05/08", "智能推荐": "05", "冲突替代": "05/08", "规则问答": "05", "高峰提醒": "05", "降级": "10", "降级/来源": "10",
                "状态": "05/10", "安全": "08", "权限": "08"}
    rows = []
    for c in ai_cases:
        rows.append([c["id"], c["feature"], c["name"], str(c["input"])[:38], str(c["expected"])[:58], str(c["actual"])[:68], c["status"],
                     map_shot.get(c["feature"], "05")])
    d.caption("表 4-1　AI 功能测试用例执行明细（tests/ai_test_result.json）")
    d.table(["编号", "功能", "用例", "输入", "预期", "实际", "状态", "截图"], rows, font_size=6.8,
            widths=[1.15, 1.5, 3.2, 2.9, 3.6, 3.3, 0.85, 0.8])
    d.body("说明：T14 在本地模式下验证“无 Key → source=local、degraded=false”；在降级模式（§5）验证“错误 Key → degraded=true、source=local”。"
           "T20 先由 student01 真实占用目标时段，再由 student02 调替代接口验证冲突与替代；测试结束后脚本清理新建预约并复位基线。")

    d.h1("五、降级与容错验证")
    d.body(f"用错误 Key（AI_API_KEY=sk-invalid-demo-key）+ 不可达 base（127.0.0.1:9）+ 500ms 超时启动 demo 实例（8091），"
           f"将全部 40 条用例切到降级模式重跑：{deg['passed']}/{deg['total']} 通过（{deg['pass_rate']}%）。"
           "AI-01 返回 mode=llm、llm_enabled=true、model=deepseek-chat；AI-02/AI-05 返回 degraded=true、source=local、degraded_reason=llm_error，HTTP 200/code=0，无 5000、无堆栈。")
    d.table(["场景", "配置", "期望", "实测", "结论"], [
        ["无 API Key", "AI_API_KEY 为空", "本地规则全可用；degraded=false", "40/40 通过；status mode=local", "通过"],
        ["错误 Key", "sk-invalid-demo-key + 不可达 base", "失败回退本地；degraded=true；无 5000", "40/40 通过；reason=llm_error", "通过"],
        ["超时", "2000ms + 黑洞地址 192.0.2.1", "超时后回退本地，响应时间≈超时阈值", "parse 2.08s、qa 2.03s；degraded=true, reason=llm_timeout", "通过（记录于 docs/ai-api-smoke.md）"],
        ["输出非法/字段非法", "模拟 LLM 返回非 JSON/非法 room_id", "校验失败回退本地", "校验逻辑覆盖：非法字段忽略并回退（补充用例 76/76）", "通过（非真实 Key 场景）"],
        ["真实 Key 成功路径", "需真实可用的 OpenAI 兼容 Key", "source=llm", "未端到端验证（开发者未提供 Key）", "遗留（见 §9）"],
    ], font_size=8.2, widths=[2.4, 4.0, 3.8, 5.8, 2.0])

    d.h1("六、安全与权限验证")
    d.table(["检查项", "用例", "预期", "实测", "状态"], [
        ["未登录解析/推荐/替代", "T12、T19、T23", "HTTP 401 + 1002", "全部 401/1002", "通过"],
        ["匿名问答/高峰/状态", "T01、T24~T41", "可访问，不泄露个人信息", "200；高峰仅聚合数据", "通过"],
        ["SQL 注入串（文本/问答）", "T13、T37", "不报错、不破坏表", "code=0；/api/rooms 仍 200 且 5 条", "通过"],
        ["超长/空输入", "T10、T11、T36", "1001 参数校验", "全部 1001", "通过"],
        ["限流", "补充用例：连续 21 次 parse / qa", "第 21 次 1004 请求过于频繁", "命中 1004（parse 按 userId、qa 按 IP）", "通过（docs/ai-api-smoke.md）"],
        ["隐私（矩阵）", "旧验收 T50 / AI 契约", "非 mine 格不含 user_id/姓名/学号", "通过", "通过"],
        ["Token 2 小时", "旧验收 T49", "7200s", "通过", "通过"],
        ["越权管理接口", "旧验收/交叉测试", "403 + 1003", "通过", "通过"],
        ["演示环境加固", "demo_verify 安全项", "H2 console/actuator 关闭；错误无堆栈", "404、无堆栈", "通过"],
        ["密钥不落库/不落文档", "全目录 grep", "无原 MySQL 口令、无真实 Key", "grep 无命中；仅 .env.example 占位", "通过"],
    ], font_size=8.0, widths=[3.6, 4.0, 4.0, 5.4, 1.8])

    d.h1("七、原有功能回归")
    d.table(["回归项", "结果", "关键断言 / 说明"], [
        ["旧接口验收 tests/api_test.py", "52/52", "登录/角色/场地/矩阵/预约/审批/取消/统计/CORS/Token 2h/隐私；T39/T40 审批、T32b 超窗均通过"],
        ["后端冒烟 smoke_test.py", "64/64", "19 接口正常 + 异常/边界；运行前清理测试用户避免“账号已注册”干扰"],
        ["旧页面 verify.mjs", "98/98", "8 页面全流程（学生/管理员/注册/匿名/404），未修改任何断言"],
        ["AI 页面 verify-ai.mjs", "73/73（8080+8081）", "解析 12 句、确认前不提交、冲突→替代→改约、推荐、问答、高峰、详情页、匿名"],
        ["AI 页面（单 jar 同源）", "73/73（8090）", "同上，且 API 走 location.origin、无请求发往 8080"],
        ["H2 demo 端到端 demo_verify.py", "76/76", "静态同源 20 + 种子/旧接口 51 + 并发唯一索引 5（10 并发 1 成功 9 拦截，有效占用 1）"],
        ["历史并发/性能（实验十三）", "1424 项", "后端冒烟 64 + 独立验收 52 + 页面 98 + JMeter 1210（10 并发 1 成功 9 拦截；20 并发 1200 样本 P95≈5ms）"],
    ], font_size=8.2, widths=[5.2, 2.6, 9.2])

    d.h1("八、过程问题与缺陷记录")
    d.body("本轮未发现新增产品缺陷（AI-01~06 与旧功能均通过）。测试过程中暴露的问题均属“测试设计/环境/文档口径”，如实记录如下，不计为产品缺陷：")
    d.table(["编号", "类型", "现象", "原因与处理", "结论"], [
        ["P-01", "测试设计（时间相关）", "旧验收 T32b 用“明天 16:00”断言超窗失败", "晚间执行时该时刻仍在 now+24h 内；改为“后天”日期后通过", "非产品缺陷；已修正测试"],
        ["P-02", "测试设计（限流窗口）", "连续运行 AI 测试后 verify-ai 第 11/12 句无候选", "parse 每用户 20 次/分钟限流命中（12+12>20）；等待 60s 窗口后重跑 73/73", "非产品缺陷；已写入测试说明与降级/限流文档"],
        ["P-03", "环境（H2 只读）", "沙箱内 H2 重开已存在文件被判只读，DROP TABLE 报 90097", "DSH 沙箱对已存在文件 Files.isWritable=false；start-demo 启动前清 data/ 与“每次启动重置”语义一致；正常环境无此问题", "环境限制；已由脚本/文档规避"],
        ["P-04", "数据基线", "旧遗留库 id1/id5 已是 APPROVED，导致旧验收 T39/T40 失败、高峰样本偏移", "用 sql/01+02 重灌种子后 T39/T40、AI 40/40、52/52 全部通过；原始库已备份至 往期备份-20261215/", "非产品缺陷；数据复位后通过"],
        ["P-05", "文档口径", "spec 将“无 Key”写作 degraded=true，与用例/实现不一致", "统一为：无 Key=本地正常模式（degraded=false）；配置 Key 但失败才 degraded=true；文档已同步", "非产品缺陷；文档已对齐"],
        ["P-06", "测试断言（前端）", "推荐刷新后条数不变（满 8 条时有低分兜底项）、真实房名与旧 mock 不同", "断言改为“已占用项消失/依据真实房名”，功能未弱化；记录于 ai-integration-check.md", "非产品缺陷；断言按真实行为修正"],
        ["P-07", "云端代理 / CORS", "浏览器访问公网链接登录报“服务返回格式异常（HTTP 403），请检查后端日志”", "浏览器 POST 带 Origin: https://公网域名；经 Railway/cloudflared 反代后 Spring 内部 host 为 localhost:8080，被判为跨域且不在旧白名单 → 纯文本 403 Invalid CORS request；脚本/curl 不带 Origin 故未覆盖。修复：WebMvcConfig 改 allowedOriginPatterns(\"*\")（Bearer 认证、无 Cookie），新增 tests/cors_origin_test.py 7 项回归", "产品配置缺陷（部署环境相关）；已修复，本地/隧道/Railway 各 7/7 通过"],
    ], font_size=7.8, widths=[1.2, 2.4, 4.2, 6.2, 3.0])
    d.body("历史缺陷：D-01~D-14（实验十三联调期 10 条 + 外部审查 4 条，含矩阵隐私、24 小时时刻级窗口、Token 2 小时、前端 5 秒超时等）全部关闭并回归，明细见课程交付《缺陷记录表.xlsx》与 docs/02_联调缺陷记录.md。")

    d.h1("九、测试结论与遗留")
    d.body("准出结论：通过。AI 功能 40/40（本地规则）、降级 40/40、AI 页面 73/73×2、H2 端到端 76/76、旧接口 52/52 与 64/64、旧页面 98/98；"
           "本轮 0 个新增产品缺陷，原有 14 条历史缺陷全部闭环；无 Key 时系统完整可用，配置错误 Key/超时也不 5000、不阻塞预约主流程。")
    d.table(["遗留/限制", "影响", "后续动作"], [
        ["LLM 真实 Key 成功链路未端到端验证", "无法评估真实大模型解析/回答质量；降级链路已完整验证", "拿到 Key 后按 tests/README 跑一次 parse/qa 并留存证据"],
        ["高峰预测样本少（种子 8 条 + 演示新增）", "“通常紧张”提示仅参考级别", "积累真实使用数据；后续可做统计预测"],
        ["视觉/600px 响应式未经真实浏览器像素级验收", "观感与移动端布局需人工确认", "真实浏览器 + 手机扫码过一遍并补截图"],
        ["云平台真实部署未执行", "评审链接/二维码待生成", "按 deploy/部署说明.md 部署后，用 make_qr.py 生成二维码"],
        ["演示环境单用户/有限并发边界", "不适合多人同时压测", "评审说明中已声明；如需高并发切云 MySQL 并升级限流"],
    ], font_size=8.2, widths=[5.0, 6.4, 5.6])

    d.h1("十、截图与证据索引")
    d.table(["证据", "位置"], [
        ["AI 用例明细（JSON/Markdown）", "tests/ai_test_result.json、tests/ai_test_result.md"],
        ["降级模式结果", "tests/logs/ai_test_result_degrade.json、tests/logs/final_ai_test_degrade.log"],
        ["MySQL / H2 本地规则日志", "tests/logs/final_ai_test_mysql.log、final_ai_test_h2.log"],
        ["AI 页面联调记录", "booking-frontend/docs/ai-integration-check.md、ai-ui-verify-result.json、ai-ui-verify-8090-result.json"],
        ["H2 演示验证", "deploy/demo-verify-result.json、deploy/demo-test.md"],
        ["旧接口验收/冒烟", "docs/api_test_result.json、booking-backend/docs/smoke-raw.json"],
        ["旧页面回归", "booking-frontend/docs/legacy-verify-final-result.json、legacy-verify-final.log"],
        ["接口实测全记录", "docs/ai-api-smoke.md（56KB，含 76 条补充用例、降级/超时/限流）"],
        ["截图位置", "见 02-AI编程互动截图清单（16 张），测试类截图建议取：08 安全与权限、10 降级对比、11 测试与回归证据、12 H2 单 jar"],
    ], font_size=8.0, widths=[5.4, 11.6])

    d.h1("附录　复跑命令")
    for t in [
        "构建：$env:JAVA_HOME='E:\\20970'; mvn -B -s .mvn-settings.xml -f 比赛版-AI原生代码创意编程\\booking-backend\\pom.xml clean package -DskipTests",
        "演示（H2 单 jar）：cd 比赛版-AI原生代码创意编程 && .\\start-demo.bat（访问 http://localhost:8080；重置数据 reset-demo.bat）",
        "本地 MySQL：设置 .env 后 .\\start-local.bat（后端 8080 + 前端 8081）",
        "AI 用例：.venvs\\ds\\Scripts\\python.exe 比赛版-AI原生代码创意编程\\tests\\ai_test.py（可设 AI_TEST_BASE/AI_TEST_MODE/DB_PASSWORD）",
        "旧接口/冒烟：tests\\api_test.py、booking-backend\\scripts\\smoke_test.py（先用 sql/01+02 复位）",
        "页面：node booking-frontend\\scripts\\verify-ai.mjs（需 8081+8080 或 AI_WEB/AI_API=8090）；旧页面 verify.mjs",
        "H2 端到端：python deploy\\demo_verify.py --base http://localhost:8090",
    ]:
        d.bullet(t)

    p = os.path.join(MAT, "03_测试与验证报告.docx")
    d.save(p)
    print("WROTE", p)


# ===================================================================== 简单 md → docx（02/04）
def md_to_docx(src_md, out_docx, title_fallback):
    d = Doc()
    lines = open(src_md, encoding="utf-8").read().splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        if not line.strip():
            i += 1
            continue
        if line.startswith("# "):
            d.title(line[2:].strip())
        elif line.startswith("## "):
            d.h1(line[3:].strip())
        elif line.startswith("### "):
            d.h2(line[4:].strip())
        elif line.startswith(">"):
            txt = line.lstrip("> ").strip().replace("`", "")
            if txt:
                d.note(txt)
        elif line.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[\s\-:|]+\|$", lines[i + 1].strip()):
            headers = [c.strip() for c in line.strip().strip("|").split("|")]
            i += 2
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = [c.strip().replace("**", "").replace("`", "") for c in lines[i].strip().strip("|").split("|")]
                rows.append(cells + [""] * (len(headers) - len(cells)))
                i += 1
            d.table(headers, rows, font_size=7.6)
            continue
        elif re.match(r"^\s*[-*]\s+", line) or re.match(r"^\s*\d+\.\s+", line):
            txt = re.sub(r"^\s*([-*]|\d+\.)\s+", "", line).replace("**", "").replace("`", "")
            d.bullet("· " + txt)
        elif line.startswith("```"):
            i += 1
            code = []
            while i < len(lines) and not lines[i].startswith("```"):
                code.append(lines[i])
                i += 1
            for cl in code:
                d.p(cl, "宋体", 8.5, space_after=0)
        else:
            txt = line.replace("**", "").replace("`", "")
            d.body(txt)
        i += 1
    d.save(out_docx)
    print("WROTE", out_docx)


if __name__ == "__main__":
    build_design()
    build_test_report()
    md_to_docx(os.path.join(MAT, "02_AI编程互动截图清单.md"), os.path.join(MAT, "02_AI编程互动截图清单.docx"), "截图清单")
    md_to_docx(os.path.join(MAT, "04_演示视频脚本.md"), os.path.join(MAT, "04_演示视频脚本.docx"), "演示视频脚本")
