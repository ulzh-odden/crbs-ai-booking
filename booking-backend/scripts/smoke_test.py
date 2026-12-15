# -*- coding: utf-8 -*-
"""
实验十三 · CRBS 后端接口冒烟测试（19 个接口 + 业务失败用例）

用法（后端需已在 8080 启动）：
    .venvs\\ds\\Scripts\\python.exe booking-backend\\scripts\\smoke_test.py

脚本只依赖 Python 标准库，输出：
  1) 控制台逐条记录（请求 / HTTP 状态 / code / msg / data 摘要）；
  2) booking-backend/docs/smoke-raw.json —— 全部原始响应，作为实测证据。

注意：脚本会创建若干测试数据（预约、场地、注册用户），运行结束后请按
docs/api-smoke.md 的"数据清理"一节用 SQL 清理。
"""
import json
import os
import sys
import urllib.error
import urllib.request
from datetime import date, timedelta

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = "http://localhost:8080"
# 输出写到 booking-backend/docs/smoke-raw.json（相对脚本位置，工程可整体搬移）
_BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_FILE = os.path.join(_BACKEND_DIR, "docs", "smoke-raw.json")

TODAY = date.today().isoformat()
TOMORROW = (date.today() + timedelta(days=1)).isoformat()
DAY_AFTER = (date.today() + timedelta(days=3)).isoformat()

results = []
failures = []
seq = [0]


def call(method, path, body=None, token=None):
    data = None
    headers = {"Accept": "application/json"}
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=UTF-8"
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            status, raw = resp.status, resp.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        status, raw = e.code, e.read().decode("utf-8")
    except Exception as e:  # 连接失败等
        status, raw = -1, json.dumps({"error": str(e)}, ensure_ascii=False)
    try:
        parsed = json.loads(raw)
    except Exception:
        parsed = None
    return status, raw, parsed


def brief(value, limit=520):
    text = json.dumps(value, ensure_ascii=False) if not isinstance(value, str) else value
    return text if len(text) <= limit else text[:limit] + "…(截断)"


def case(name, method, path, body=None, token=None, expect_code=0, expect_http=None,
         expect_msg=None, data_hint=None):
    """执行一条用例并校验 code（以及可选的 msg / http 状态）。"""
    seq[0] += 1
    status, raw, parsed = call(method, path, body, token)
    code = parsed.get("code") if isinstance(parsed, dict) else None
    msg = parsed.get("msg") if isinstance(parsed, dict) else None
    data = parsed.get("data") if isinstance(parsed, dict) else None

    ok = code == expect_code
    if expect_http is not None and status != expect_http:
        ok = False
    if expect_msg is not None and msg != expect_msg:
        ok = False

    results.append({
        "no": seq[0], "name": name, "request": method + " " + path,
        "body": body, "http_status": status, "code": code, "msg": msg,
        "data": data, "raw": raw if len(raw) <= 4000 else raw[:4000] + "…",
        "expect_code": expect_code, "ok": ok,
    })

    flag = "PASS" if ok else "FAIL"
    print(f"[{seq[0]:02d}] {flag} {name}")
    print(f"     {method} {path}" + (f"  body={brief(body, 160)}" if body is not None else ""))
    print(f"     -> HTTP {status} | code={code} | msg={msg}")
    if data is not None:
        print(f"     data={brief(data)}")
    if data_hint is not None:
        print(f"     摘要：{data_hint}")
    print()
    if not ok:
        failures.append(f"#{seq[0]} {name}（期望 code={expect_code}"
                        + (f"/http={expect_http}" if expect_http else "")
                        + (f"/msg={expect_msg}" if expect_msg else "")
                        + f"，实际 code={code}/http={status}/msg={msg}）")
    return status, parsed


def main():
    print("=" * 78)
    print(f"CRBS 后端接口冒烟测试  server={BASE}")
    print(f"今天={TODAY}  明天={TOMORROW}")
    print("=" * 78)
    print()

    # ================= 认证（API-01 ~ API-04） =================
    s, admin_login = case("API-01 登录（管理员）", "POST", "/api/auth/login",
                          {"username": "admin", "password": "123456"},
                          data_hint="成功返回 token + user（role=ADMIN，无 password_hash）")
    token_admin = (admin_login or {}).get("data", {}).get("token")

    s, s1_login = case("API-01 登录（学生 student01）", "POST", "/api/auth/login",
                       {"username": "student01", "password": "123456"},
                       data_hint="成功返回 token + user（role=STUDENT）")
    token_s1 = (s1_login or {}).get("data", {}).get("token")

    _, _, s2_login = call("POST", "/api/auth/login", {"username": "student02", "password": "123456"})
    token_s2 = ((s2_login or {}).get("data") or {}).get("token")
    _, _, s3_login = call("POST", "/api/auth/login", {"username": "student03", "password": "123456"})
    token_s3 = ((s3_login or {}).get("data") or {}).get("token")

    # SRS「未来一天」= 当前起 24 小时：动态扫描 今天/明天 × 各场地，找窗口内 free 的格子
    def find_free_slot(token, exclude=None):
        for room in (2, 3, 4, 5, 1):
            for d in (TOMORROW, TODAY):
                st, raw, parsed = call("GET", f"/api/rooms/{room}/matrix?date={d}", token=token)
                if not parsed or parsed.get("code") != 0:
                    continue
                for item in (parsed.get("data") or []):
                    key = (room, d, item["slot"]["id"])
                    if item.get("state") == "free" and key != exclude:
                        return key
        return None

    print(f"      （辅助登录：student01/02/03 token 已获取）\n")

    case("API-01 失败·密码错误", "POST", "/api/auth/login",
         {"username": "student01", "password": "wrong123"},
         expect_code=1004, expect_http=200,
         expect_msg="密码错误，演示环境统一口令为 123456")

    case("API-01 失败·账号不存在", "POST", "/api/auth/login",
         {"username": "nobody", "password": "123456"},
         expect_code=1004, expect_http=200, expect_msg="账号不存在，请检查学号/工号")

    case("API-01 失败·参数为空", "POST", "/api/auth/login",
         {"username": "", "password": ""},
         expect_code=1001, expect_http=200)

    case("API-03 当前用户（带 token）", "GET", "/api/auth/me", token=token_s1,
         data_hint="返回 student01 的 User（create_time/update_time 为 yyyy-MM-dd HH:mm:ss）")

    case("API-03 失败·未带 token", "GET", "/api/auth/me",
         expect_code=1002, expect_http=401)

    case("API-03 失败·token 伪造", "GET", "/api/auth/me",
         token="1.9999999999999.deadbeef",
         expect_code=1002, expect_http=401)

    case("API-04 退出登录（语义占位）", "POST", "/api/auth/logout", token=token_s1,
         data_hint="data=null，token 由前端丢弃")

    # ================= 场地（API-05 ~ API-09） =================
    case("API-05 场地列表（匿名）", "GET", "/api/rooms",
         data_hint="data 为 Room[]，按 id 升序；deleted=0 共 5 条")

    case("API-05 场地列表 include_deleted（ADMIN）", "GET", "/api/rooms?include_deleted=true",
         token=token_admin, data_hint="ADMIN 可见历史下线场地：共 6 条（含 id=6 deleted=1）")

    case("API-05 include_deleted（STUDENT 仍只返回未删除）", "GET", "/api/rooms?include_deleted=true",
         token=token_s1, data_hint="非管理员传 true 也只返回 deleted=0 的 5 条")

    case("API-06 场地详情 id=1", "GET", "/api/rooms/1",
         data_hint="返回图书馆自习室A 完整 Room")

    case("API-06 失败·场地已下线", "GET", "/api/rooms/6",
         expect_code=1004, expect_http=200, expect_msg="场地不存在或已下线")

    case("API-06 失败·场地不存在", "GET", "/api/rooms/99999",
         expect_code=1004, expect_http=200, expect_msg="场地不存在或已下线")

    case("API-07 新增场地（ADMIN）", "POST", "/api/rooms",
         {"name": "联调测试场地", "location": "实验楼一层", "capacity": 30,
          "description": "smoke-test 临时场地，测试后清理", "status": "OPEN"},
         token=token_admin)
    _, _, rooms_after_create = call("GET", "/api/rooms", token=token_admin)
    created_rooms = [r for r in (rooms_after_create or {}).get("data") or []
                     if r.get("name") == "联调测试场地"]
    room_flow_id = created_rooms[-1]["id"] if created_rooms else None
    print(f"      （测试场地 id={room_flow_id}）\n")

    case("API-07 新增场地·CLOSED（用于未开放校验）", "POST", "/api/rooms",
         {"name": "联调-关闭场地", "location": "实验楼二层", "capacity": 10,
          "description": "smoke-test 关闭场地，测试后清理", "status": "CLOSED"},
         token=token_admin)
    _, _, rooms_after_closed = call("GET", "/api/rooms", token=token_admin)
    closed_rooms = [r for r in (rooms_after_closed or {}).get("data") or []
                    if r.get("name") == "联调-关闭场地"]
    room_closed_id = closed_rooms[-1]["id"] if closed_rooms else None
    print(f"      （关闭状态测试场地 id={room_closed_id}）\n")

    case("API-07 失败·非管理员", "POST", "/api/rooms",
         {"name": "越权场地", "location": "X", "capacity": 10, "status": "OPEN"},
         token=token_s1, expect_code=1003, expect_http=403)

    case("API-07 失败·未登录", "POST", "/api/rooms",
         {"name": "匿名场地", "location": "X", "capacity": 10, "status": "OPEN"},
         expect_code=1002, expect_http=401)

    case("API-07 失败·capacity=0", "POST", "/api/rooms",
         {"name": "非法容量", "location": "X", "capacity": 0, "status": "OPEN"},
         token=token_admin, expect_code=1001, expect_http=200)

    case("API-07 失败·status=BAD", "POST", "/api/rooms",
         {"name": "非法状态", "location": "X", "capacity": 10, "status": "BAD"},
         token=token_admin, expect_code=1001, expect_http=200)

    case("API-08 编辑场地（ADMIN）", "PUT", f"/api/rooms/{room_flow_id}",
         {"name": "联调测试场地（已改名）", "location": "实验楼一层东", "capacity": 35,
          "description": "smoke-test 已编辑", "status": "OPEN"},
         token=token_admin, data_hint="返回更新后的 Room，update_time 已刷新")

    case("API-09 下线场地（逻辑删除）", "DELETE", f"/api/rooms/{room_flow_id}",
         token=token_admin, data_hint="data=null；数据库 deleted 置 1，历史预约仍可追溯")

    case("API-09 失败·重复下线", "DELETE", f"/api/rooms/{room_flow_id}",
         token=token_admin, expect_code=1004, expect_http=200,
         expect_msg="场地不存在或已下线")

    # ================= 时段（API-10）与矩阵（API-11） =================
    case("API-10 时段字典（匿名）", "GET", "/api/slots",
         data_hint="8 条时段，按 sort_order 升序，start_time/end_time 为 HH:mm:ss，含 enabled")

    case("API-11 时段矩阵·今天（student01）", "GET",
         f"/api/rooms/1/matrix?date={TODAY}", token=token_s1,
         data_hint="每格 {slot,state,reservation}；今天的已过时段 expired，已占用为 mine/taken")

    case("API-11 时段矩阵·明天（student01）", "GET",
         f"/api/rooms/1/matrix?date={TOMORROW}", token=token_s1,
         data_hint="明天：窗口内有效占用显示 mine/taken，超出当前+24h 的显示 unavailable；taken 格 reservation=null（不返回他人姓名学号）")

    case("API-11 失败·日期超出 24 小时窗口（后天）", "GET",
         f"/api/rooms/1/matrix?date={DAY_AFTER}", token=token_s1,
         expect_code=1004, expect_http=400, expect_msg="只能预约当前起 24 小时内的时段")

    case("API-11 失败·未登录", "GET", f"/api/rooms/1/matrix?date={TODAY}",
         expect_code=1002, expect_http=401)

    case("API-11 失败·缺少 date 参数", "GET", "/api/rooms/1/matrix",
         token=token_s1, expect_code=1001, expect_http=200)

    # ================= 预约（API-12 ~ API-17） =================
    # SRS「未来一天」= 当前起 24 小时：动态选窗口内空闲格，保证脚本任意时刻可复跑
    booking = find_free_slot(token_s1)
    if booking is None:
        booking = (2, TOMORROW, 8)
    b_room, b_date, b_slot = booking
    print(f"      （预约主链路目标：room={b_room} date={b_date} slot={b_slot}，位于当前起 24 小时窗口内）\n")

    _, created1 = case("API-12 提交预约（student01 预约窗口内空闲时段）", "POST", "/api/reservations",
                       {"room_id": b_room, "slot_date": b_date, "slot_id": b_slot}, token=token_s1,
                       data_hint="返回 Reservation：status=PENDING、occupancy_marker=1 + 增强字段")
    res1 = ((created1 or {}).get("data") or {}).get("id")

    case("API-12 失败·同一时段重复预约", "POST", "/api/reservations",
         {"room_id": b_room, "slot_date": b_date, "slot_id": b_slot}, token=token_s2,
         expect_code=1004, expect_http=200, expect_msg="该时段已被预约，请换一个时段")

    case("API-12 失败·管理员预约", "POST", "/api/reservations",
         {"room_id": b_room, "slot_date": b_date, "slot_id": b_slot}, token=token_admin,
         expect_code=1004, expect_http=200, expect_msg="管理员账号不参与预约，请使用学生账号")

    case("API-12 失败·超出 24 小时窗口（后天）", "POST", "/api/reservations",
         {"room_id": 2, "slot_date": DAY_AFTER, "slot_id": 8}, token=token_s2,
         expect_code=1004, expect_http=400, expect_msg="只能预约当前起 24 小时内的时段")

    case("API-12 失败·场地不存在", "POST", "/api/reservations",
         {"room_id": 99999, "slot_date": b_date, "slot_id": b_slot}, token=token_s2,
         expect_code=1004, expect_http=200, expect_msg="场地不存在或已下线")

    case("API-12 失败·场地未开放", "POST", "/api/reservations",
         {"room_id": room_closed_id, "slot_date": b_date, "slot_id": b_slot}, token=token_s2,
         expect_code=1004, expect_http=200, expect_msg="该场地当前未开放")

    case("API-12 失败·时段不存在", "POST", "/api/reservations",
         {"room_id": 2, "slot_date": b_date, "slot_id": 999}, token=token_s2,
         expect_code=1004, expect_http=200, expect_msg="时段不存在")

    case("API-12 失败·今天的过期时段", "POST", "/api/reservations",
         {"room_id": 4, "slot_date": TODAY, "slot_id": 1}, token=token_s2,
         expect_code=1004, expect_http=200, expect_msg="该时段已过期，请选择后面的时段")

    case("API-12 失败·缺少 room_id", "POST", "/api/reservations",
         {"slot_date": b_date, "slot_id": b_slot}, token=token_s2,
         expect_code=1001, expect_http=200)

    case("API-12 失败·未登录", "POST", "/api/reservations",
         {"room_id": b_room, "slot_date": b_date, "slot_id": b_slot},
         expect_code=1002, expect_http=401)

    # 审批用数据：再找两个窗口内空闲格（不占用主链路目标）
    b2 = find_free_slot(token_s2, exclude=booking)
    b3 = find_free_slot(token_s3, exclude=booking if b2 is None else b2)
    res2 = res3 = None
    if b2:
        _, _, created2 = call("POST", "/api/reservations",
                              {"room_id": b2[0], "slot_date": b2[1], "slot_id": b2[2]}, token=token_s2)
        res2 = ((created2 or {}).get("data") or {}).get("id")
    if b3:
        _, _, created3 = call("POST", "/api/reservations",
                              {"room_id": b3[0], "slot_date": b3[1], "slot_id": b3[2]}, token=token_s3)
        res3 = ((created3 or {}).get("data") or {}).get("id")
    print(f"      （审批用预约：r2={res2}（student02）、r3={res3}（student03））\n")

    case("API-14 全部预约·status=PENDING（ADMIN）", "GET", "/api/reservations?status=PENDING",
         token=token_admin, expect_code=0,
         data_hint="含 user_real_name / user_student_no 等增强字段，按 create_time 倒序")

    case("API-14 全部预约·不带过滤（ADMIN）", "GET", "/api/reservations",
         token=token_admin, data_hint="全部未删除预约")

    case("API-14 失败·学生访问", "GET", "/api/reservations",
         token=token_s1, expect_code=1003, expect_http=403)

    case("API-13 我的预约（student01）", "GET", "/api/reservations/mine",
         token=token_s1, data_hint="当前用户 deleted=0 预约，按 slot_date 倒序、slot_id 升序")

    case("API-13 失败·未登录", "GET", "/api/reservations/mine",
         expect_code=1002, expect_http=401)

    case("API-16 审批通过（ADMIN → r2）", "POST", f"/api/reservations/{res2}/approve",
         token=token_admin, data_hint="data=null；r2 变 APPROVED，reviewer_id/review_time 落库")

    case("API-16 失败·重复审批", "POST", f"/api/reservations/{res2}/approve",
         token=token_admin, expect_code=1004, expect_http=200,
         expect_msg="只有待审批的预约可以审批")

    case("API-16 失败·学生审批", "POST", f"/api/reservations/{res3}/approve",
         token=token_s1, expect_code=1003, expect_http=403)

    case("API-17 审批拒绝（ADMIN → r3）", "POST", f"/api/reservations/{res3}/reject",
         {"reason": "场地临时维护"}, token=token_admin,
         data_hint="data=null；r3 变 REJECTED，occupancy_marker 置 NULL（释放时段）")

    case("API-17 失败·重复拒绝", "POST", f"/api/reservations/{res3}/reject",
         {"reason": "再次拒绝"}, token=token_admin,
         expect_code=1004, expect_http=200, expect_msg="只有待审批的预约可以审批")

    case("API-15 取消预约（student01 取消自己的 r1）", "POST", f"/api/reservations/{res1}/cancel",
         {"reason": "课程冲突"}, token=token_s1,
         data_hint="data=null；r1 变 CANCELLED，occupancy_marker 置 NULL，时段释放")

    case("API-15 失败·重复取消", "POST", f"/api/reservations/{res1}/cancel",
         {"reason": "再取消一次"}, token=token_s1,
         expect_code=1004, expect_http=200, expect_msg="该预约已结束，无需重复取消")

    case("API-15 失败·取消他人预约（越权）", "POST", f"/api/reservations/{res2}/cancel",
         {}, token=token_s3, expect_code=1003, expect_http=403,
         expect_msg="只能取消自己的预约")

    case("API-15 管理员强制取消（r2）", "POST", f"/api/reservations/{res2}/cancel",
         {}, token=token_admin,
         data_hint="ADMIN 取消即强制取消，reason 为空时服务端补「管理员强制取消」")

    case("API-15 失败·预约不存在", "POST", "/api/reservations/99999/cancel",
         {}, token=token_s1, expect_code=1004, expect_http=200,
         expect_msg="预约记录不存在或已删除")

    # ================= 用户（API-18）与统计（API-19） =================
    case("API-18 用户列表（ADMIN）", "GET", "/api/users", token=token_admin,
         data_hint="User[]，deleted=0，不含 password_hash")

    case("API-18 失败·非管理员", "GET", "/api/users", token=token_s1,
         expect_code=1003, expect_http=403)

    # ================= 注册（API-02） =================
    registered = {"username": "student09", "password": "123456",
                  "real_name": "钱九", "student_no": "20260009"}
    case("API-02 注册新用户", "POST", "/api/auth/register", registered,
         data_hint="返回 User（role 固定 STUDENT，deleted=0）")

    case("API-02 失败·用户名重复", "POST", "/api/auth/register",
         {"username": "student01", "password": "123456", "real_name": "张三", "student_no": "20260999"},
         expect_code=1004, expect_http=200, expect_msg="该账号已被注册，请换一个")

    case("API-02 失败·学号重复", "POST", "/api/auth/register",
         {"username": "student10", "password": "123456", "real_name": "张三", "student_no": "20260001"},
         expect_code=1004, expect_http=200, expect_msg="该学号已注册，请直接登录")

    case("API-02 失败·密码过短", "POST", "/api/auth/register",
         {"username": "student11", "password": "123", "real_name": "测试", "student_no": "20260011"},
         expect_code=1001, expect_http=200)

    case("API-02 失败·用户名不合规", "POST", "/api/auth/register",
         {"username": "9abc", "password": "123456", "real_name": "测试", "student_no": "20260012"},
         expect_code=1001, expect_http=200)

    case("API-02 注册后登录（闭环验证）", "POST", "/api/auth/login",
         {"username": "student09", "password": "123456"},
         data_hint="注册 → 登录 主流程闭环，token 可继续访问 /api/auth/me")

    # ================= 统计（API-19） =================
    case("API-19 首屏统计（匿名）", "GET", "/api/stats",
         data_hint="room_count/open_room_count/slot_count/reservation_count/pending_count")

    # ================= 结果汇总 =================
    print("=" * 78)
    print(f"用例总数 {seq[0]}，失败 {len(failures)} 条")
    for f in failures:
        print("  FAIL " + f)
    print("=" * 78)

    out = {
        "server": BASE, "today": TODAY, "tomorrow": TOMORROW,
        "total": seq[0], "failures": failures,
        "test_data": {
            "room_flow_id": room_flow_id,
            "room_closed_id": room_closed_id,
            "reservation_r1": res1,
            "reservation_r2": res2,
            "reservation_r3": res3,
            "registered_username": registered["username"],
        },
        "cases": results,
    }
    with open(OUT_FILE, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    print(f"原始响应已写入：{OUT_FILE}")
    return 0 if not failures else 1


if __name__ == "__main__":
    sys.exit(main())
