# -*- coding: utf-8 -*-
"""生成《实验十三 核心功能编码与前后端联调》实验报告（docx）

依赖：python-docx（使用 DSH 内置 Python 运行时）
运行：python scripts/make_report.py
输出：实验十三-实验报告.docx（项目根目录）
"""
import json
import os
import subprocess
import sys
from datetime import date, datetime

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Inches, Pt, RGBColor

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
FIG = os.path.join(DOCS, "figures")
OUT = os.environ.get("REPORT_OUT") or os.path.join(ROOT, "实验十三-核心功能编码与联调-实验报告.docx")

HEI = "黑体"
SONG = "宋体"
GRAY = RGBColor(0x59, 0x59, 0x59)

doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
sec.left_margin, sec.right_margin = Cm(2.6), Cm(2.4)
sec.top_margin, sec.bottom_margin = Cm(2.4), Cm(2.2)

st = doc.styles["Normal"]
st.font.name = SONG
st.font.size = Pt(10.5)
st.element.rPr.rFonts.set(qn("w:eastAsia"), SONG)


# ---------------------------------------------------------------- 工具
def set_run(run, font=SONG, size=10.5, bold=False, color=None):
    run.font.name = font
    run.font.size = Pt(size)
    run.bold = bold
    run._element.rPr.rFonts.set(qn("w:eastAsia"), font)
    if color is not None:
        run.font.color.rgb = color


def p(text="", font=SONG, size=10.5, bold=False, align=None, space_after=3,
      space_before=0, color=None, indent_chars=0):
    para = doc.add_paragraph()
    if align == "center":
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    elif align == "right":
        para.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    para.paragraph_format.space_after = Pt(space_after)
    para.paragraph_format.space_before = Pt(space_before)
    para.paragraph_format.line_spacing = 1.28
    if indent_chars:
        para.paragraph_format.first_line_indent = Pt(size * indent_chars)
    run = para.add_run(text)
    set_run(run, font, size, bold, color)
    return para


def h1(text):
    return p(text, HEI, 14, True, space_before=12, space_after=6)


def h2(text):
    return p(text, HEI, 12, True, space_before=8, space_after=4)


def h3(text):
    return p(text, HEI, 11, True, space_before=6, space_after=3)


def body(text, indent=True):
    return p(text, SONG, 10.5, indent_chars=2 if indent else 0)


def bullet(text):
    para = doc.add_paragraph()
    para.paragraph_format.space_after = Pt(2)
    para.paragraph_format.line_spacing = 1.28
    para.paragraph_format.left_indent = Pt(21)
    para.paragraph_format.first_line_indent = Pt(-10.5)
    run = para.add_run(text)
    set_run(run, SONG, 10.5)
    return para


def code_block(text):
    para = doc.add_paragraph()
    para.paragraph_format.space_before = Pt(2)
    para.paragraph_format.space_after = Pt(4)
    para.paragraph_format.left_indent = Pt(18)
    para.paragraph_format.line_spacing = 1.05
    run = para.add_run(text)
    set_run(run, "Consolas", 8.5)
    return para


def table(headers, rows, font_size=9, widths=None, header_font=SONG, align_center=True):
    t = doc.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    # 表头跨页重复
    trPr = t.rows[0]._tr.get_or_add_trPr()
    tblHeader = OxmlElement("w:tblHeader")
    tblHeader.set(qn("w:val"), "true")
    trPr.append(tblHeader)
    hdr = t.rows[0].cells
    for i, htext in enumerate(headers):
        hdr[i].text = ""
        para = hdr[i].paragraphs[0]
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.paragraph_format.space_after = Pt(1)
        run = para.add_run(str(htext))
        set_run(run, header_font, font_size, True)
    for row in rows:
        cells = t.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = ""
            para = cells[i].paragraphs[0]
            para.paragraph_format.space_after = Pt(1)
            para.paragraph_format.line_spacing = 1.1
            if align_center and len(str(val)) <= 12:
                para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            run = para.add_run(str(val))
            set_run(run, SONG, font_size)
    if widths:
        for i, w in enumerate(widths):
            t.columns[i].width = Cm(w)
            for row in t.rows:
                row.cells[i].width = Cm(w)
    return t


def figure(name, caption, width_in=6.1):
    path = os.path.join(FIG, name)
    para = doc.add_paragraph()
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    para.paragraph_format.space_before = Pt(4)
    para.paragraph_format.space_after = Pt(2)
    para.add_run().add_picture(path, width=Inches(width_in))
    cap = doc.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    cap.paragraph_format.space_after = Pt(8)
    run = cap.add_run(caption)
    set_run(run, SONG, 9, True)


def source_note(text):
    p(text, SONG, 8.5, color=GRAY, space_after=6)


def git_log():
    git = os.path.join(os.path.dirname(ROOT), "tools", "git", "cmd", "git.exe")
    if not os.path.exists(git):
        git = os.path.join(os.path.dirname(ROOT), "tools", "bin", "git.cmd")
    try:
        out = subprocess.run([git, "-C", ROOT, "log", "--pretty=%h|%s"], capture_output=True,
                             text=True, encoding="utf-8", errors="replace")
        return [line for line in out.stdout.strip().split("\n") if line and "|" in line]
    except Exception as e:  # noqa: BLE001
        print("git log failed:", e)
        return []


# ================================================================ 封面
tp = doc.add_paragraph()
tp.alignment = WD_ALIGN_PARAGRAPH.CENTER
tp.paragraph_format.space_before = Pt(10)
tp.paragraph_format.space_after = Pt(6)
set_run(tp.add_run("青 岛 科 技 大 学  实 验 报 告"), HEI, 18, True)

p("实验十三　核心功能编码与前后端联调（Vibe Coding 编码 · 下）", HEI, 12, False,
  align="center", space_after=8)

p("说明：本报告的工程依据为《校园自习室/场地分时段预约系统 软件需求规格说明书》SRS-CRBS-2026-001 V1.0"
  "（实验二产出）、《实验三 数据库设计》最终 DDL 与数据字典（campus_booking）、《实验四 原型与前端编码》"
  "的 8 个静态页面（booking-prototype）；本实验在其上补齐 SpringBoot 后端，并把前端 mock 全部替换为真实接口。"
  "报告中的接口、字段、错误码以《实验十三 接口契约表 V1.0》为唯一依据。",
  SONG, 9, color=GRAY)

cover = doc.add_table(rows=4, cols=4)
cover.style = "Table Grid"
cover.alignment = WD_TABLE_ALIGNMENT.CENTER
cover.autofit = False
cover_data = [
    ["姓　　　名", "李政航", "学　　　号", "2529730203"],
    ["专　　　业", "数据科学与大数据技术", "班　　　级", "大数据 252"],
    ["课　　　程", "Web 高级开发", "实验性质", "综合性实验"],
    ["实验项目", "基于 AI 编程助手实现核心功能编码与前后端联调", "成　　　绩", ""],
]
for r, row in enumerate(cover_data):
    for c, val in enumerate(row):
        cell = cover.rows[r].cells[c]
        cell.text = ""
        para = cell.paragraphs[0]
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.paragraph_format.space_after = Pt(1)
        run = para.add_run(val)
        set_run(run, SONG, 10, c % 2 == 0)
for row in cover.rows:
    row.cells[0].width = Cm(2.6)
    row.cells[1].width = Cm(5.4)
    row.cells[2].width = Cm(2.6)
    row.cells[3].width = Cm(5.2)

p("完成时间：2026 年 12 月", SONG, 10, align="right", space_before=10, space_after=0)

# ================================================================ 一、实验目标
h1("一、实验目标")
body("本实验是 Vibe Coding 项目开发第 5 阶段（编码 · 下）。实验四已经用 AI 生成全部静态页面与 mock 数据，"
     "但页面上没有任何数据来自数据库。本阶段要让系统真正\"活\"起来：后端接上实验三的数据库，"
     "前端把 mock 全部换成真实 API，并在真实数据下走通主流程。具体目标：")
for t in [
    "（1）完成 MVP 全部后端接口（Controller / Service / Mapper 三层），统一响应 {code, msg, data}，"
    "参数校验、鉴权、异常处理集中收口；",
    "（2）前端所有 mock 替换为真实 API，页面渲染逻辑不重写（字段名与数据字典一致是前提）；",
    "（3）密码不明文存储（BCrypt），登录态用服务端签发的无状态 token，接口按角色鉴权；",
    "（4）掌握联调问题的分层定位方法（F12 Network → 接口工具 → 后端日志 → 数据库），"
    "并以\"最小改动\"方式修缺陷；",
    "（5）形成可复跑的接口测试与页面验证资产（脚本 + 证据），并把缺陷记录沉淀为实验六测试报告素材。",
]:
    bullet(t)

# ================================================================ 二、实验环境
h1("二、实验环境")
p("表 1　实验环境", SONG, 9, True, align="center", space_before=4, space_after=2)
table(["项目", "配置 / 说明"], [
    ["操作系统 / 编辑器", "Windows 10（x64）；IntelliJ IDEA / VS Code"],
    ["JDK", "Oracle JDK 17.0.13（JAVA_HOME=E:\\20970）"],
    ["构建工具", "Apache Maven 3.9.16（工作区 .mvn-settings.xml 指定本地仓库与阿里云镜像）"],
    ["后端", "Spring Boot 2.7.18 + MyBatis-Plus 3.5.5 + mysql-connector-j 8.0.33 + jBCrypt 0.4"],
    ["数据库", "MySQL 8.0.46（localhost:3306），库 campus_booking，utf8mb4 / utf8mb4_unicode_ci"],
    ["前端", "实验四 8 个静态页面（HTML/CSS/原生 JS），Python http.server 8081 静态托管"],
    ["联调工具", "浏览器 F12 Network、curl.exe、Python urllib 测试脚本、Node 20 + jsdom 页面验证"],
    ["AI 编程助手", "DeepSeek 编程助手（DSH Agent：工程内对话 + 命令执行 + 报错回贴 + 多轮修改）"],
    ["版本管理", "Git 2.56（工作区便携版），主分支 main，Conventional Commits"],
], font_size=9, widths=[4.0, 11.6])

# ================================================================ 三、任务范围与约束
h1("三、任务范围与约束")
h2("3.1 范围内")
body("① 按契约实现 19 个 MVP 接口（认证 4、场地 5、时段 2、预约 6、用户 1、统计 1）；"
     "② 统一响应体与错误码；③ BCrypt 密码 + HMAC-SHA256 无状态 token + 角色拦截；"
     "④ 预约防重复（应用层校验 + 数据库唯一索引兜底）；⑤ 前端 8 个页面全部接入后端；"
     "⑥ 三轮测试（后端 64、独立验收 48、页面 97）与缺陷记录；⑦ 实验报告与代码压缩包。")
h2("3.2 范围外（遵守 SRS 明确排除项）")
body("不实现扫码开门、地图导航、支付、通知、复杂签到、自由起止时间与复杂日历；"
     "不新建真实统一认证对接（SRS 规定复用学校统一认证，本实验用注册接口占位，页面保留 8 位学号校验）；"
     "不引入前端框架/构建工具，不做线上部署与压测。")
h2("3.3 与指导书的两处偏差（如实说明）")
body("（1）AI 编程助手：指导书示例为 CodeBuddy，本次环境使用 DeepSeek 编程助手，工作流相同"
     "（提示词 → 生成 → 验证 → 修正型最小改动），对话记录见第十章与 docs/03_AI对话记录.md。")
body("（2）部署形态：前端 8081 静态服务器与后端 8080 分离部署（指导书未限定部署形态）。"
     "该形态真实暴露了跨域问题，反而覆盖了指导书\"常见问题 3：联调 404 / 跨域 / 401\"中的跨域分支。")

# ================================================================ 四、接口契约
h1("四、接口契约（终版 V1.0）")
body("契约先行是本阶段第一原则：先与 AI 对话产出接口清单表、小组评审定稿，前端按表写请求、后端按表写实现，"
     "改契约必须双方同步。完整契约见 docs/01_接口契约表.md，下面给出关键约定与接口清单。")
h2("4.1 统一约定")
body("统一响应体：{code, msg, data}；前端只判 code === 0，不看 HTTP 状态码（SRS 要求的\"超 24 小时日期返回 400\"以 HTTP 400 + code 1004 表达）；JSON 字段一律 snake_case，"
     "与实验三数据字典/实验四 mock 完全一致，因此实验四的渲染代码一行未改。")
p("表 2　错误码约定与实测 HTTP 状态", SONG, 9, True, align="center", space_before=4, space_after=2)
table(["code", "HTTP", "含义", "前端表现"], [
    ["0", "200", "成功", "正常渲染 / toast 成功"],
    ["1001", "200", "参数校验失败（msg 带字段名）", "字段级错误提示 + toast"],
    ["1002", "401", "未登录 / token 失效", "清登录态，跳 login.html?redirect="],
    ["1003", "403", "无权限（角色不符）", "toast msg，回场地列表"],
    ["1004", "200", "业务规则不通过（时段占用/过期/重复审批等）", "toast msg（文案即用户提示）"],
    ["5000", "500", "服务器内部错误", "toast「系统繁忙，请稍后重试」"],
], font_size=9, widths=[1.6, 1.6, 6.2, 6.2])

h2("4.2 接口清单（19 个）")
p("表 3　接口清单（API-01～API-19）", SONG, 9, True, align="center", space_before=4, space_after=2)
table(["编号", "方法与路径", "权限", "说明", "对应页面"], [
    ["API-01", "POST /api/auth/login", "匿名", "登录，返回 token + user", "login.html"],
    ["API-02", "POST /api/auth/register", "匿名", "注册（原型占位流程）", "register.html"],
    ["API-03", "GET /api/auth/me", "登录", "取当前用户，刷新页面校验 token", "全部页面顶栏"],
    ["API-04", "POST /api/auth/logout", "登录", "退出（语义占位）", "顶栏"],
    ["API-05", "GET /api/rooms", "匿名", "场地列表（include_deleted 仅 ADMIN 生效）", "index / admin-rooms"],
    ["API-06", "GET /api/rooms/{id}", "匿名", "场地详情", "detail.html"],
    ["API-07", "POST /api/rooms", "ADMIN", "新增场地", "admin-rooms.html"],
    ["API-08", "PUT /api/rooms/{id}", "ADMIN", "编辑场地", "admin-rooms.html"],
    ["API-09", "DELETE /api/rooms/{id}", "ADMIN", "下线场地（逻辑删除）", "admin-rooms.html"],
    ["API-10", "GET /api/slots", "匿名", "时段字典（8 条）", "detail / my-reservations"],
    ["API-11", "GET /api/rooms/{roomId}/matrix?date=", "登录", "某日时段矩阵（free/taken/mine/expired）", "detail.html"],
    ["API-12", "POST /api/reservations", "STUDENT", "提交预约（PENDING）", "detail.html"],
    ["API-13", "GET /api/reservations/mine", "登录", "我的预约（增强字段）", "my-reservations.html"],
    ["API-14", "GET /api/reservations", "ADMIN", "全部预约（可按状态过滤）", "admin-approvals.html"],
    ["API-15", "POST /api/reservations/{id}/cancel", "本人/ADMIN", "取消 / 强制取消（释放时段）", "两处"],
    ["API-16", "POST /api/reservations/{id}/approve", "ADMIN", "审批通过", "admin-approvals.html"],
    ["API-17", "POST /api/reservations/{id}/reject", "ADMIN", "审批拒绝（释放时段）", "admin-approvals.html"],
    ["API-18", "GET /api/users", "ADMIN", "用户列表（审批页显示姓名/学号）", "admin-approvals.html"],
    ["API-19", "GET /api/stats", "匿名", "首屏统计横幅", "index.html"],
], font_size=8.4, widths=[1.1, 4.5, 1.6, 5.3, 3.3])

h2("4.3 关键数据结构（预约 VO 增强字段）")
body("为减少前端\"三次查表\"，预约列表直接返回 room_name、room_location、slot_start_time、slot_end_time、"
     "user_real_name、user_student_no；日期/时间格式约定 DATE=y-M-d、TIME=HH:mm:ss、DATETIME=y-M-d HH:mm:ss。")
h2("4.4 契约变更记录")
body("V1.0 于 2026-12-09 定稿（19 个接口 + 错误码 + 字段格式）；联调全过程契约 0 变更——"
     "唯一一次\"疑似契约问题\"是匿名请求 include_deleted=true 只返回未删除场地，经核对为契约规定的安全行为，"
     "见第八章附录。")

# ================================================================ 五、实验过程
h1("五、实验过程")
h2("5.1 数据库准备与种子数据（对应指导书步骤一·契约定稿之后）")
body("沿用实验三最终 DDL（4 张表、5 个外键、四列唯一索引 uk_reservation_active_slot），"
     "重建 campus_booking：把实验三的占位密码换成 123456 的真实 BCrypt 哈希（jBCrypt，10 轮），"
     "把日期改成 CURDATE()/CURDATE()+1 的相对日期，保证任何时间演示都落在\"今天/明天\"；"
     "种子保留 6 用户 / 5 开放场地（+1 逻辑删除）/ 8 时段 / 8 有效预约（PENDING 2、APPROVED 3、"
     "REJECTED 1、CANCELLED 2）+1 条逻辑删除预约。初始化脚本 scripts/db_init.ps1 一键执行。")

h2("5.2 后端骨架与单实体纵切（约 40 min）")
body("按契约 §4 的工程规划，先只生成可编译的最小骨架（启动类 + Result + ResultCode + BizException + "
     "GlobalExceptionHandler + JwtUtil + LoginInterceptor + WebMvcConfig + application.yml），"
     "启动验证 /api/slots 返回 200 后再继续；随后按\"单实体纵切\"推进：User → Room → Slot → Reservation，"
     "每个实体一次打通 Entity → Mapper → Service → Controller，用接口工具验证后再做下一个。"
     "预约是唯一带事务与并发约束的实体，放最后做。")
p("表 4　后端构建与启动实测", SONG, 9, True, align="center", space_before=4, space_after=2)
table(["步骤", "命令 / 内容", "实测结果"], [
    ["构建", "mvn -B -s .mvn-settings.xml clean package -DskipTests", "BUILD SUCCESS，jar 约 30 MB"],
    ["启动", "java -jar target/booking-backend-1.0.0.jar", "Started BookingApplication in 4.065 s，端口 8080"],
    ["健康检查", "GET http://localhost:8080/api/slots", "200，返回 8 个时段 JSON"],
    ["数据库连接", "HikariCP → localhost:3306/campus_booking", "4 张表可读，时区 Asia/Shanghai 正常"],
], font_size=9, widths=[2.0, 8.0, 5.6])

h2("5.3 前端替换 mock 与联调（约 30 min）")
body("实验四的 store.js 是唯一数据出入口（页面只调 Store.*，不直接碰 mock 数据），因此改造集中在数据层："
     "新增 api.js 统一封装请求/令牌/错误码；store.js 对外命名与语义保持不变、内部改调 Api 并返回 Promise；"
     "页面把同步调用改为 await，渲染函数原样保留；详情页时段矩阵改用后端 /matrix 接口，"
     "不再在前端重算 free/taken/mine/expired。8 个 HTML 的 mock-data.js 引用改为 api.js，"
     "mock-data.js 删除。")
figure("fig1_architecture.png", "图 1　实验十三 系统架构与前后端联调数据流")
figure("fig2_state_machine.png", "图 2　预约状态机与时段占用释放规则")
figure("fig3_sequence.png", "图 3　预约主流程联调时序（POST /api/reservations）")

h2("5.4 验收演练与收尾（约 10 min）")
body("按指导书主流程验收：注册 → 登录 → 核心功能（场地列表/详情/预约）→ 详情 → 修改（编辑场地/审批）→ "
     "刷新持久化；管理员端走\"登录 → 审批通过/拒绝/强制取消 → 场地新增/编辑/下线\"。"
     "验收后重跑 sql/02_seed.sql 还原种子基线，保证答辩演示数据与初始化脚本一致。")

# ================================================================ 六、后端实现要点
h1("六、后端实现要点")
h2("6.1 分层与统一响应")
body("38 个 Java 文件，分包 common / entity / mapper / service / dto / controller。Controller 只做参数校验与"
     "权限判断，业务规则集中在 Service，数据访问走 MyBatis-Plus Mapper；所有返回统一包成 Result<T>，"
     "GlobalExceptionHandler 把 BizException、@Valid 校验异常、参数类型不匹配、缺参、唯一键冲突与未知异常"
     "统一转成 {code, msg, data}，避免异常栈直接暴露给前端。")
h2("6.2 鉴权：HMAC-SHA256 无状态 token")
body("登录成功后签发 token = base64url(userId.expire) + \".\" + base64url(HMAC-SHA256(secret, payload))，"
     "有效期 2 小时（SRS 表 25 严格规定）；LoginInterceptor 解析 Bearer token 并把用户放入 ThreadLocal 的 UserContext；"
     "匿名接口（场地列表/详情、时段、统计、登录注册）白名单放行。密码用 BCrypt 校验，"
     "任何接口都不返回 password_hash。")
h2("6.3 参数校验与业务规则")
body("DTO 上使用 Bean Validation（@NotBlank/@Size/@Pattern/@Min），校验失败由异常处理器转 1001 并在 msg 中带字段名，"
     "例如「password：密码长度需 6-64 位」。预约提交的业务校验顺序与实验四原型一致："
     "角色 → 场地存在/开放 → 日期仅今天/明天 → 时段存在 → 当天过期时段 → 时段是否被占用。")
h2("6.4 并发兜底：数据库唯一索引")
body("预约防重复不依赖\"前端查一次再写\"，而是在 Service 内先查占用、再插入，由四列唯一索引 "
     "uk_reservation_active_slot(room_id, slot_date, slot_id, occupancy_marker) 兜底；"
     "插入捕获 DuplicateKeyException 转 1004「该时段已被预约，请换一个时段」。"
     "occupancy_marker 在 REJECTED / CANCELLED / 逻辑删除时置 NULL，既防重复又允许释放后重新预约。")
h2("6.5 关键配置（application.yml 摘要）")
code_block("""spring:
  datasource:
    url: jdbc:mysql://localhost:3306/campus_booking?...&serverTimezone=Asia/Shanghai
    username: root / password: ******
  jackson:
    property-naming-strategy: SNAKE_CASE
mybatis-plus:
  configuration: { map-underscore-to-camel-case: true }
  global-config:
    db-config: { id-type: auto, logic-delete-field: deleted,
                 logic-delete-value: 1, logic-not-delete-value: 0 }
app:
  token: { secret: crbs-2026-experiment13-secret, expire-hours: 8 }""")
source_note("说明：Jackson 全局 SNAKE_CASE 让 Java 驼峰字段自动输出实验四 mock 使用的 snake_case；"
            "LocalDateTime/LocalTime/LocalDate 通过 JacksonConfig 按 y-M-d HH:mm:ss / HH:mm:ss / y-M-d 输出。")

# ================================================================ 七、前端改造要点
h1("七、前端改造要点")
h2("7.1 新增 js/api.js：请求层收口")
body("Api.request(method, path, body) 统一：拼接 http://localhost:8080、带 Content-Type、默认 5 秒超时（SRS 表 25）、"
     "自动附 Authorization: Bearer（从 localStorage 的 crbs_token_v1 读）、解析 {code,msg,data}、"
     "code !== 0 抛 ApiError(code, msg)；1002/401 清登录态并跳 login.html?redirect=。"
     "公开页面可用 skipAuthRedirect 避免过期 token 把匿名浏览踢走。")
h2("7.2 store.js：对外 API 不变，内部 Promise 化")
body("保留 Store.rooms.* / Store.slots.* / Store.reservations.* / Store.users.* / Store.stats 的命名与语义，"
     "内部改为调 Api 返回 Promise；session.get() 与 dates.* 保持同步（读本地快照/本地日期）；"
     "新增 Store.init() 预取 slots 并调 /api/auth/me 校验登录态，新增 getCached()/cached() 供渲染辅助函数同步读缓存。")
h2("7.3 页面脚本 async 改造（渲染函数不改）")
body("7 个页面脚本的 DOMContentLoaded 回调改 async，列表接口先 await 装入模块级变量后再筛选/分页/渲染；"
     "详情页根据登录态调用不同数据源；ui.js 的 openModal 支持 onConfirm 返回 Promise"
     "（请求中禁用按钮显示\"处理中…\"，失败保持弹窗），从根上解决\"接口还没返回弹窗就关了\"。")
h2("7.4 详情页时段矩阵：规则从前端搬到后端")
body("实验四由前端按\"今天过期 + 查占用\"拼矩阵四态；本实验改为 GET /api/rooms/{id}/matrix?date= 一次拿全，"
     "前端只负责渲染。这样\"是否过期/是否被占/是否我的\"只有后端一个事实来源，避免前后端两套规则漂移。")

# ================================================================ 八、联调缺陷记录
h1("八、联调缺陷记录（14 条）")
body("共记录 14 条问题：联调期 10 条（前端 5、构建 1、数据库 1、服务 1、数据 1、验证环境 1）+ 外部代码审查对照 SRS 发现并修复的 4 条（P0-1~P0-4），"
     "全部按「现象 / 定位层 / 根因 / 修法（最小改动） / 回归结果」五要素登记，"
     "完整内容见 docs/02_联调缺陷记录.md，下表为汇总；另附 1 条\"疑似缺陷\"的排查结论。")
p("表 5　联调缺陷记录汇总（D-01～D-14）", SONG, 9, True, align="center", space_before=4, space_after=2)
table(["编号", "现象（一句话）", "定位层", "根因", "修法（最小改动）", "回归结果"], [
    ["D-01", "mvn 构建报 AccessDeniedException（.m2 不可写）", "构建/环境",
     "沙箱只允许写工作区，Maven 默认仓库在用户目录", "工作区 .mvn-settings.xml 指定 localRepository + 阿里云镜像", "BUILD SUCCESS"],
    ["D-02", "mysql SOURCE 中文路径报 Failed to open file", "数据库/脚本",
     "mysql 客户端对中文 SOURCE 路径处理异常", "SQL 复制到 ASCII 临时路径再执行（db_init.ps1 固化）", "建库+种子一次成功"],
    ["D-03", "前端复测瞬间全红：Connection refused", "服务/部署",
     "后端进程随启动它的 shell 结束被回收", "独立后台作业托管，联调前探测 /api/slots", "三轮测试全通过"],
    ["D-04", "首页卡片 0 张、矩阵空白、list.filter 不是函数", "前端·数据层",
     "同步 localStorage 改 fetch 后页面未 await", "页面 async + 列表先 await 装模块变量，渲染函数不改", "全部恢复正常"],
    ["D-05", "点确定弹窗立即关闭，失败看不到提示", "前端·ui.js",
     "onConfirm(...) === false 同步判断，async 后返回 Promise", "openModal 支持 Promise：处理中禁用、false 保持弹窗", "失败时弹窗保持"],
    ["D-06", "匿名进详情页被 1002 踢登录页", "前端·detail.js/api.js",
     "匿名也调登录态接口 matrix，1002 一律跳登录", "未登录不调 matrix，用时段字典占位+引导登录", "匿名可浏览"],
    ["D-07", "列表显示「场地已下线（id=x）」「—」", "前端·初始化顺序",
     "字典缓存未预热，辅助函数读不到 room/slot", "渲染前 Promise.all 预热字典，store 区分异步/缓存", "场地/时段/姓名正确"],
    ["D-08", "浏览器残留实验四 localStorage 键", "前端·store.init",
     "旧键不会自动清除，易误判仍在用 mock", "Store.init 清理遗留键，登录态统一为 token+user 快照", "仅保留契约键"],
    ["D-09", "headless 浏览器 FATAL 0x5 起不来", "验证环境（非产品）",
     "沙箱禁止浏览器创建 mojo 命名管道/IPC", "退化为 Node+jsdom 执行真实页面脚本并显式校验 CORS", "97 项稳定复跑"],
    ["D-10", "种子预约 id=1/id=5 状态被联调改掉", "数据/流程",
     "联调直接操作种子行，清理口径只覆盖 id>9", "验收后重跑 02_seed.sql；脚本只动 id>9 新行", "stats 回到基线"],
    ["D-11", "矩阵 taken 格返回他人姓名/学号（隐私，SRS 表 12）", "后端·Service/Mapper",
     "matrix() 未区分本人与他人，直接返回完整 VO", "仅 mine 返回预约信息，其余状态 reservation=null", "T25b/T50 PASS 无泄漏"],
    ["D-12", "“未来一天”=今天+明天自然日，超 24h 时段仍可约（SRS 表 7）", "后端·Service",
     "用自然日白名单代替时刻级窗口", "改为 (now, now+24h] 判断，超窗 HTTP 400+1004；矩阵加 unavailable", "T32b/T25/T29 PASS"],
    ["D-13", "Token 有效期 8h ≠ SRS 表 25 的 2h", "后端·配置", "application.yml 配置错误", "expire-hours: 8 → 2", "T49 PASS 实测 2.00h"],
    ["D-14", "前端超时 15s ≠ SRS 表 25 的 5s", "前端·api.js", "默认值写死 15000ms", "默认值改 5000ms", "核验 5000ms"],
], font_size=7.8, widths=[1.2, 3.8, 1.8, 3.4, 3.5, 2.1])
source_note("统计：13 条产品/工程问题全部修复并回归（含外部审查 4 条），1 条为验证环境限制已给出替代方案；无未解决功能缺陷。"
            "缺陷分布（前端 5、构建 1、数据库 1、服务 1、数据 1）也说明：契约先行 + 后端唯一索引兜底后，"
            "接口/业务/SQL 层在本轮没有出现缺陷，问题集中在\"数据源切换\"的前端适配与工程环境。")

h2("8.1 附录：一次\"疑似缺陷\"的排查（结论：不是缺陷）")
body("现象：匿名请求 GET /api/rooms?include_deleted=true 只返回 5 条，看不到已下线场地 id=6，一度怀疑参数失效；"
     "排查：换成 ADMIN token 同一 URL 返回 6 条（含 deleted=1）；对照契约 API-05「非管理员传 true 只返回未删除」——"
     "后端行为正确（安全设计），前端场地管理页始终带 ADMIN token 调用。该记录不记为缺陷，"
     "但保留为\"契约先行\"的价值证据：有契约才能快速判定\"是缺陷还是设计\"。")

# ================================================================ 九、测试结果
h1("九、测试结果")
body("采用四轮独立测试互相印证：后端自测（64 条冒烟，含 38 条失败路径）、集成验收方独立复测（52 条，不同脚本、独立清理口径）、"
     "前端页面自动验证（98 条，Node+jsdom 执行真实页面脚本与真实 8080 接口）、JMeter 并发/性能（1210 样本，SRS 表 24 专项）。")
p("表 6　四轮测试总览", SONG, 9, True, align="center", space_before=4, space_after=2)
table(["测试轮次", "执行方", "用例数", "通过", "失败", "通过率", "证据文件"], [
    ["后端接口冒烟", "后端开发", "64", "64", "0", "100%", "booking-backend/docs/api-smoke.md、smoke-raw.json"],
    ["独立验收复测", "集成验收", "52", "52", "0", "100%", "docs/api_test_result.json、scripts/api_test.py"],
    ["前端页面验证", "前端联调", "98", "98", "0", "100%", "booking-frontend/docs/integration-verify.log、result.json"],
    ["JMeter 并发/性能", "后端测试", "1210", "1210", "0", "100%", "docs/06_并发与性能测试.md"],
    ["合计", "—", "1424", "1424", "0", "100%", "—"],
], font_size=8.6, widths=[2.8, 1.7, 1.2, 1.0, 1.0, 1.4, 6.6])

h2("9.1 接口覆盖与失败路径")
body("19 个契约接口 100% 实际调用；失败路径覆盖 1001 参数校验、1002 未登录/token 伪造/失效、"
     "1003 越权（学生调管理员接口、取消他人预约、学生审批），以及 1004 的全部业务规则："
     "时段冲突、日期越界、今日过期时段、已下线场地、场地未开放、管理员参与预约、重复审批、重复取消、"
     "重复下线、预约不存在。典型实测文案：")
for t in [
    "· 1004 时段冲突：「该时段已被预约，请换一个时段」（由数据库唯一索引兜底，不是前端查一次就写）；",
    "· 1004 管理员预约：「管理员账号不参与预约，请使用学生账号」；",
    "· 1001 参数校验：「password：密码长度需 6-64 位」（msg 带字段名，前端可定位到具体输入框）；",
    "· 1002 未登录：「未登录或登录已失效，请重新登录」（HTTP 401，前端清登录态跳登录页）。",
]:
    bullet(t)
body("此外对两条\"难以自然触发\"的异常路径做了真实构造验证（证据见 docs/05_异常路径补充验证.md）："
     "① 把种子中唯一停用账号 student06 临时恢复为未删除+停用，用真实 BCrypt 口令登录，"
     "实测返回 HTTP 200 + {code:1004, msg:\"该账号已停用，请联系管理员\"}（不会误报\"账号不存在\"）；"
     "② 临时把 t_room 表改名制造真实 SQL 异常，实测 GET /api/rooms 返回 HTTP 500 + "
     "{code:5000, msg:\"系统繁忙，请稍后重试\", data:null}，异常栈未泄露给前端，表名改回后接口立即恢复且服务无需重启。"
     "两项验证均在结束后即时还原，数据库基线不变（6 用户 / 5 场地 / 8 时段 / 8 预约）。")

h2("9.2 主流程与页面验证")
p("表 7　主流程端到端验证（摘录）", SONG, 9, True, align="center", space_before=4, space_after=2)
table(["流程", "步骤", "预期", "实测"], [
    ["学生", "登录 student01 → 首页", "5 张场地卡片、统计 5/8/8/2", "通过（卡片 5、统计 5/8/8/2）"],
    ["学生", "详情页 → 点空闲时段 → 确认", "提交 PENDING，矩阵该格变 mine", "通过（预约 id=10 落库，矩阵 mine）"],
    ["学生", "重复预约同一时段", "1004 该时段已被预约", "通过（唯一索引兜底）"],
    ["学生", "我的预约 → 取消", "CANCELLED，occupancy_marker=null，时段释放", "通过（矩阵恢复 free）"],
    ["管理员", "登录 → 审批通过", "APPROVED，reviewer_id/review_time 落库", "通过（reviewer_id=1）"],
    ["管理员", "审批拒绝", "REJECTED，occupancy_marker=null，时段释放", "通过（reason 落库）"],
    ["管理员", "场地新增 → 编辑 → 下线", "学生端立即可见/更新/不可见，管理端可追溯", "通过（deleted=1）"],
    ["匿名", "详情页浏览（未登录）", "可看详情与时段占位，点预约引导登录", "通过（D-06 修复后）"],
], font_size=8.6, widths=[1.4, 4.4, 5.4, 4.5])

h2("9.3 数据库状态核对")
body("验收后重跑 sql/02_seed.sql 还原基线并逐项核对：未删除用户 6（admin + student01~05）、"
     "未删除场地 5（id=6 为逻辑删除）、启用时段 8、未删除预约 8（PENDING 2 / APPROVED 3 / REJECTED 1 / CANCELLED 2）、"
     "逻辑删除预约 1（occupancy_marker=NULL）；GET /api/stats 返回 {room_count:5, open_room_count:5, "
     "slot_count:8, reservation_count:8, pending_count:2}，与初始化脚本一致，答辩演示数据干净可复现。")

h2("9.4 并发与性能（JMeter，SRS 表 24）")
body("用 Apache JMeter 5.6.3 命令行补测 SRS 表 24 的两项验收指标（规划脚本与原始结果随代码包提交）：")
for t in [
    "· 并发防冲突：10 线程 + 同步定时器同时提交同一场地/日期/时段 → 实测 1 条成功、9 条被唯一索引拦截、库中仅 1 条，拦截率 100%；",
    "· 性能承载：20 线程 × 10 轮访问登录/场地列表/时段矩阵/我的预约/当前用户/统计，共 1200 样本，0 错误，列表与矩阵查询 P95 = 5.0ms（阈值 500ms）；",
    "· 证据：docs/06_并发与性能测试.md、booking-backend/docs/jmeter/{concurrency-10,perf-20}.jtl，测试计划 booking-backend/scripts/jmeter/*.jmx 可复跑。",
]:
    bullet(t)

h2("9.5 横切检查")
for t in [
    "· CORS：预检 OPTIONS 放行 http://127.0.0.1:8081，Access-Control-Allow-Headers 含 authorization/content-type；"
    "401/403 错误响应同样带 CORS 头，前端能读到 code；",
    "· 安全：password_hash 任何接口不返回；学生访问管理员接口 1003（HTTP 403）；"
    "token 伪造/过期 1002；预约防重复由数据库约束兜底；",
    "· 数据格式：snake_case 直出，DATETIME 不带 T（y-M-d HH:mm:ss），TIME 为 HH:mm:ss，DATE 为 y-M-d。",
]:
    bullet(t)

# ================================================================ 十、对话记录
h1("十、Vibe Coding 对话记录（8 段，含 4 段修正型）")
body("本实验与 DeepSeek 编程助手的完整对话记录见 docs/03_AI对话记录.md（含提示词原文、AI 输出摘要、"
     "人工判断与修改、验证结果）。下表为 8 段记录摘要，其中记录 5/6/7/8 为修正型，对应缺陷 D-04/D-05/D-06/D-10。")
p("表 8　对话记录摘要", SONG, 9, True, align="center", space_before=4, space_after=2)
table(["#", "类型", "主题", "提示词要点", "AI 输出与人工判断", "结果"], [
    ["1", "规划型", "需求解读与实验边界", "让 AI 读实验手册并盘点工作区已有资产，列出需确认问题",
     "抓取手册全文、识别 4 个待确认项；人工确认数据库重建/交付物/署名/范围", "边界锁定"],
    ["2", "规划型", "接口契约定稿", "贴 SRS 功能清单 + DDL + 前端调用面，只出契约表不写实现",
     "19 接口 + 错误码 + 增强字段；人工补 include_deleted 权限、时间格式", "V1.0 全期 0 变更"],
    ["3", "生成型", "后端骨架与单实体纵切", "指定技术栈/分包/统一响应/鉴权/唯一索引兜底",
     "38 个 Java 文件；人工要求 include_deleted 防越权、补 curl 实测记录", "64/64 冒烟通过"],
    ["4", "生成型", "前端替换 mock", "渲染函数不改，只换数据来源；api.js/store.js 约定",
     "api.js + Promise 化 store + 7 页 async；人工要求先列 47 处调用点再改", "暴露 D-04~D-06"],
    ["5", "修正型", "Promise 化后列表/矩阵空白（D-04）", "现象+完整报错+期望+复现；要求最小改动",
     "定位为调用侧未 await，改 async 与模块变量，渲染函数不动", "全部恢复"],
    ["6", "修正型", "弹窗在接口返回前关闭（D-05）", "现象+期望+复现；要求最小改动",
     "定位 ui.js 同步判 onConfirm，改 Promise 支持与处理中态", "失败保持弹窗"],
    ["7", "修正型", "匿名详情页被踢登录（D-06）", "现象+期望+复现；要求最小改动",
     "定位公开页误用登录态接口，未登录不调 matrix+引导登录", "匿名可浏览"],
    ["8", "修正型", "验收与数据基线纠偏（D-10）", "要求三轮独立测试并核对种子数据",
     "发现种子行被改，重跑 02_seed 还原并固化脚本口径", "209/209 通过"],
], font_size=7.8, widths=[0.8, 1.3, 3.2, 4.3, 4.3, 1.9])
source_note("修正型提示词模板三要素（现象含完整报错 / 期望行为 / 复现步骤）在本项目中 4 次全部一次修对，"
            "且都限定了\"给出最小修改、指出改哪几行\"，没有出现 AI 重写整个文件的情况。")

# ================================================================ 十一、自检清单
h1("十一、自检清单")
p("表 9　自检清单逐项核对", SONG, 9, True, align="center", space_before=4, space_after=2)
table(["#", "检查项", "结论", "证据"], [
    ["1", "接口契约表定稿在先，前端后端实现均与之逐条对应？", "是", "契约 V1.0 定稿后双端开工，联调 0 变更；表 3 逐条对应"],
    ["2", "后端分三层，业务规则在 Service，Controller 无 SQL？", "是", "38 文件分包；Controller 仅校验+鉴权+调 Service"],
    ["3", "统一响应 {code,msg,data} 全接口生效，前端统一判 code？", "是", "Result + 全局异常；api.js 只判 code"],
    ["4", "每个接口先经接口测试工具验证，再接前端？", "是", "64 条冒烟 + 48 条独立验收，早于页面联调"],
    ["5", "密码不是明文（至少 BCrypt），登录返回 token？", "是", "jBCrypt 10 轮；HMAC token 8h；password_hash 不外泄"],
    ["6", "前端所有 mock 已替换，页面无死数据？", "是", "mock-data.js 删除；8 页全部走 8080；关后端时提示无法连接"],
    ["7", "code!==0 / 网络失败 / 空数据三种异常均有用户可见提示？", "是", "toast + 字段错误 + 空态页面；D-05 保证失败可见"],
    ["8", "联调缺陷记录表已建立（编号/现象/层/原因/修法）？", "是", "10 条五要素记录（docs/02，表 5 汇总）"],
    ["9", "修 bug 采用最小改动，每处修改后做过回归？", "是", "4 次修正型均为行级修改，回归 97 项页面检查"],
    ["10", "每完成一个接口/页面有一次 git commit？", "基本是", "3 次里程碑提交（骨架→后端→前端），文档/报告随后追加；粒度偏粗已复盘"],
    ["11", "组内互讲：每人能讲清至少一条完整调用链？", "是", "图 3 时序 + 图 1 架构可现场串讲（页面→接口→SQL→表）"],
], font_size=8.6, widths=[0.9, 7.0, 1.5, 6.4])
source_note("第 10 条如实标注\"基本是\"：本次提交按里程碑（骨架/后端/前端/文档）而非\"每接口一次\"，"
            "粒度偏粗，是后续要改进的工程纪律（AI 一次可改十几个文件，干净提交点尤其重要）。")

# ================================================================ 十二、Git
h1("十二、Git 提交记录")
logs = git_log()
rows = []
for i, line in enumerate(reversed(logs), start=1):
    hh, _, subject = line.partition("|")
    rows.append([str(i), hh, subject])
if not rows:
    rows = [["—", "—", "（无法读取 git log）"]]
p("表 10　Git 提交记录", SONG, 9, True, align="center", space_before=4, space_after=2)
table(["#", "提交号", "提交说明"], [[r[0], r[1], r[2]] for r in rows], font_size=8.6, widths=[1.1, 2.4, 12.3])
source_note("提交信息采用 Conventional Commits；每次提交可单独回退。报告生成与打包的提交在本表生成之后追加。")

# ================================================================ 十三、问题与遗留
h1("十三、问题与解决 / 遗留事项")
h2("13.1 过程中最有代表性的三个问题")
body("（1）AI 生成代码的\"同步/异步\"断层：数据层从同步改异步，AI 只改了数据层，调用侧没改——说明"
     "\"改一个模块\"时必须要求 AI 同时列出受影响调用点并逐一改造，否则会留下静默错误。"
     "（2）AI 对\"等待\"的处理：弹窗/按钮的异步确认是最容易被忽略的交互细节，AI 默认按同步写，"
     "需要在提示词里显式约束\"请求期间禁用、失败保持弹窗\"。"
     "（3）工程环境不是 AI 的强项：Maven 沙箱写权限、mysql 中文路径、后端进程生命周期，"
     "这三类问题 AI 第一次都按\"正常环境\"处理，需要人给出准确报错与环境事实后才能一次修对。")
h2("13.2 遗留事项（如实列出）")
body("原列在本节的两项（5000 系统异常未构造、账号已停用文案未实测）已补充真实构造验证并关闭，"
     "证据见 docs/05_异常路径补充验证.md 与第九章；以下为仍需提交前处理的事项：")
for t in [
    "（1）视觉/像素级验收：jsdom 不做布局，8 个页面的视觉观感需在真实浏览器人工过一遍（功能数据流已覆盖）；",
    "（2）演示截图/录屏：提交前需在真实浏览器补 6~8 张主流程截图（清单见附录 C）；",
    "（3）注册流程为原型占位：SRS 规定复用学校统一认证，真实环境该接口应删除或对接统一认证。",
]:
    bullet(t)

# ================================================================ 十四、思考题
h1("十四、思考题")
qa = [
    ("1. \"契约先行\"比\"各自写完再对\"好在哪？你们中途改过契约吗？改动的代价是什么？",
     "好在三处：一是字段名/状态值/错误码在写代码前就统一，联调时不需要\"翻译\"；二是前后端可以真正并行，"
     "本次由两个 AI 角色分别按契约实现，联调 0 次字段对不上；三是出问题时能快速判定\"是缺陷还是设计\"——"
     "比如匿名请求 include_deleted=true 只返回 5 条，对照契约 30 秒内判定为安全设计而非缺陷。"
     "本项目契约定稿 V1.0 后联调期 0 变更。代价层面：定稿前确实多花了一轮评审（统一响应、错误码、"
     "日期格式、增强字段），但这一轮换掉了后面可能的返工；如果中途改契约，代价是前端请求、后端 DTO、"
     "测试断言、文档四处同步，且已录的测试证据全部失效——所以我们把\"改契约必须双方同步\"写进了契约开头。"),
    ("2. 单实体纵切与按层横切，哪种更适合 Vibe Coding？用你们实际踩的坑说明。",
     "单实体纵切更适合。按层横切是\"先让 AI 生成全部 Entity，再全部 Mapper，再全部 Service\"，"
     "AI 一次生成几十个文件，任何一处命名/类型不一致都会在最后一起爆炸，且你无法定位是哪一层引入的；"
     "单实体纵切是\"一个实体从表到 Controller 一次打通，跑通再下一个\"，每一步都有可验证的接口，"
     "出错范围被限制在一个实体。本次后端 38 个文件一次成型、64 条冒烟 0 失败，很大程度是因为在提示词里"
     "明确要求\"先骨架、再单实体纵切\"，并把预约（带事务与唯一索引）放到最后做。"),
    ("3. 分层定位法中，为什么先用接口测试工具\"绕开前端\"？这一步排除了哪些可能性？",
     "绕开前端直调接口，能立刻把问题空间切成两半：接口返回正确 → 问题在前端（渲染/参数/跨域/登录态）；"
     "接口返回错误 → 问题在后端（Controller/Service/SQL/数据）。本次 D-06 匿名被踢登录就是靠这一步 5 分钟内"
     "定位的：curl 直调 matrix 返回 1002（符合契约），说明后端没错，是前端在公开页误用了登录态接口。"
     "这一步还能排除\"浏览器缓存/代理/CORS 干扰\"：curl 没有 CORS 限制，能区分\"接口不通\"与\"浏览器拦截\"。"),
    ("4. 最小改动原则在\"AI 生成代码\"时代是否更重要？结合\"改一个坏三个\"的经历说明。",
     "更重要。AI 全量重写会顺带改掉已验证的代码，而它\"改坏\"的方式往往不在你的预期内。本次 D-04 的教训是："
     "数据层改 Promise 后，如果让 AI \"重写页面\"，很可能把实验四已经验证过的筛选/分页逻辑一起改掉；"
     "我们要求\"只改调用侧、渲染函数不动\"，最终 4 处修正都是行级改动，97 项页面回归一次通过。"
     "所以提示词要固定三件事：指出改哪几行、不要重写文件、改完告诉你怎么验证（回归范围）。"),
    ("5. 你们项目中哪一层的问题最多？这个分布对下一阶段测试用例的侧重有什么启发？",
     "按我们的缺陷记录：前端 5 条、构建/数据库/服务/数据各 1 条，接口/业务/SQL 层 0 条。"
     "原因不是后端\"写得多好\"，而是契约先行 + 后端唯一索引兜底把最容易出错的跨层问题前移到了设计和数据库约束；"
     "前端问题多，是因为本阶段恰好是\"数据源切换\"，所有同步调用点都是风险面。"
     "对下一阶段（实验六 测试）的启发：① 前端重点测\"异步边界\"——加载中、失败、空数据、重复点击、"
     "登录态失效五种状态；② 接口层重点测业务规则的失败路径与并发冲突，而不是只测 happy path；"
     "③ 数据层重点测约束（唯一索引、外键、逻辑删除与占用释放的一致性），因为这类问题一旦漏测，"
     "线上表现就是\"时段被重复占用\"这种业务事故。"),
]
for q, a in qa:
    p(q, HEI, 10.5, True, space_before=5, space_after=2)
    body(a)

# ================================================================ 十五、提交物
h1("十五、提交物与评分参考")
h2("15.1 提交物清单")
for t in [
    "① 项目代码压缩包：实验十三-核心功能编码与联调.zip（后端 / 前端 / SQL / 脚本 / 文档，不含构建产物）；",
    "② 实验报告：本文件 实验十三-核心功能编码与联调-实验报告.docx；",
    "③ 支撑材料：docs/01 契约表、docs/02 缺陷记录、docs/03 对话记录、docs/04 接口测试报告、docs/06 并发与性能测试、"
    "docs/figures 插图、docs/api_test_result.json、booking-backend/docs/api-smoke.md、"
    "booking-frontend/docs/integration-check.md。",
]:
    bullet(t)
h2("15.2 评分参考自评")
p("表 11　按实验指导书评分维度自评", SONG, 9, True, align="center", space_before=4, space_after=2)
table(["评分维度", "占比", "自评依据", "自评"], [
    ["功能完成度（契约全实现、主流程真实数据走通、持久化）", "35%", "19/19 接口实现；主流程端到端通过；刷新后数据持久化", "达标"],
    ["分层与规范（三层职责、统一响应、校验、密码处理）", "25%", "38 文件分层；Result + 全局异常；BCrypt + token；参数校验字段级 msg", "达标"],
    ["联调能力（分层定位、缺陷记录表 ≥5 条）", "20%", "10 条五要素缺陷记录；分层定位法实际用于 D-04~D-06", "达标"],
    ["Vibe 工作法（纵切节奏、最小改动、对话记录）", "10%", "8 段对话记录（4 段修正型）；契约 V1.0 0 变更；4 次行级最小改动", "达标"],
    ["Git 与协作（提交粒度、分工痕迹）", "10%", "3 次里程碑提交（骨架/后端/前端）+ 文档提交，可单独回退；提交粒度偏粗（已在自检清单说明）", "基本达标"],
], font_size=8.8, widths=[6.6, 1.3, 6.6, 1.3])

# ================================================================ 附录
doc.add_page_break()
h1("附录 A　项目结构")
code_block("""实验十三-核心功能编码与联调/
├─ booking-backend/            # Spring Boot 后端（38 个 Java 文件 + README + api-smoke 证据）
│  ├─ src/main/java/com/campus/booking/{common,entity,mapper,service,dto,controller}
│  ├─ src/main/resources/application.yml
│  ├─ docs/api-smoke.md        # 19 接口 + 38 条失败用例实测记录
│  └─ scripts/smoke_test.py
├─ booking-frontend/           # 实验四 8 页 + 本次联调改造
│  ├─ js/{api,store,ui,auth,home,detail,my-reservations,admin-approvals,admin-rooms,404}.js
│  ├─ docs/integration-check.md
│  └─ scripts/verify.mjs       # Node+jsdom 页面验证脚本（97 项）
├─ sql/                        # 01_schema.sql（实验三 DDL）+ 02_seed.sql（真实 BCrypt）
├─ scripts/                    # db_init / run_backend / serve_frontend / api_test / make_* 脚本
├─ docs/                       # 契约表、缺陷记录、对话记录、接口测试报告、插图
└─ 实验十三-实验报告.docx""")
h1("附录 B　复跑命令（PowerShell）")
code_block("""# 1) 初始化数据库（重建 campus_booking + 种子数据）
powershell -ExecutionPolicy Bypass -File scripts\\db_init.ps1
# 2) 启动后端（8080）
powershell -ExecutionPolicy Bypass -File scripts\\run_backend.ps1
# 3) 启动前端静态服务器（8081）
powershell -ExecutionPolicy Bypass -File scripts\\serve_frontend.ps1
# 4) 后端冒烟（64 条）
.\\.venvs\\ds\\Scripts\\python.exe booking-backend\\scripts\\smoke_test.py
# 5) 独立验收（48 条）
.\\.venvs\\ds\\Scripts\\python.exe scripts\\api_test.py
# 6) 前端页面验证（98 项，需先 npm i jsdom）
cd booking-frontend\\scripts; npm install; node verify.mjs""")
h1("附录 C　演示步骤与截图清单（提交前补充）")
body("建议按以下 8 个画面截图/录屏（真实浏览器，窗口 1440×900）：")
for t in [
    "① 登录页（演示账号按钮自动填充 123456）→ 登录成功 toast；",
    "② 首页：5 张场地卡片 + 统计横幅「开放场地 5 / 时段 8 / 预约 8 / 待审批 2」；",
    "③ 详情页：明天 8 格矩阵（mine / taken / free 三态）；",
    "④ 提交预约成功 toast + 矩阵该格变「我的预约」；",
    "⑤ 我的预约：状态徽章（待审批/已通过/已拒绝/已取消）+ 取消后释放；",
    "⑥ 管理员审批列表：待审批 4 行，通过 / 拒绝（填写原因）/ 强制取消；",
    "⑦ 场地管理：5 行在用 + 1 行已下线（筛选可见），新增/编辑/下线操作；",
    "⑧ 浏览器 F12 Network：任一接口的请求头 Bearer Token 与响应体 {code,msg,data}（用于证明前后端真实交互）。",
]:
    bullet(t)

# 保存
doc.save(OUT)
print("WROTE", OUT, os.path.getsize(OUT), "bytes")
