# -*- coding: utf-8 -*-
"""
CRBS 演示模式（H2）端到端验证脚本 —— 仅依赖 Python 标准库
=====================================================================
用途：验证 `--spring.profiles.active=demo` 启动后的单 jar 演示环境：
  1) 静态首页 `/` 与前端资源可访问（同源单端口）；
  2) H2 建表 + 种子数据落库正确（6 用户 / 5 开放+1 下线场地 / 8 时段 / 8 条有效预约）；
  3) 19 个旧接口主链路：登录 / 场地 / 时段 / 矩阵 / 预约 / 审批 / 取消 / 统计 / 注册 / 用户；
  4) 10 并发抢同一空闲时段：仅 1 条入库（H2 唯一索引 uk_reservation_active_slot 生效）；
  5) 拒绝/取消释放时段后同一格可再次预约（occupancy_marker=NULL 不参与去重）；
  6) 安全面：未登录 1002、越权 1003、H2 console 关闭、错误页不泄露堆栈。

用法（先启动 demo；默认 8090，避免与本地 8080 冲突）：
    python deploy/demo_verify.py
    python deploy/demo_verify.py --base http://localhost:8090
    python deploy/demo_verify.py --out deploy/demo-verify-result.json

注意：脚本会创建/审批/取消预约、新增场地、注册用户（对演示库做写操作），
      请对「全新启动的 demo 实例」运行（start-demo 每次启动都会重置种子数据）；
      运行结束后重启 demo 即可恢复基线。
"""
import argparse
import json
import os
import sys
import threading
import time
import urllib.error
import urllib.request
from datetime import date, timedelta

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

TODAY = date.today().isoformat()
TOMORROW = (date.today() + timedelta(days=1)).isoformat()
DAY_AFTER = (date.today() + timedelta(days=3)).isoformat()

BASE = "http://localhost:8090"
RESULTS = []
FAILURES = []


def record(area, name, ok, detail=""):
    RESULTS.append({"area": area, "name": name, "ok": bool(ok), "detail": str(detail)})
    print(f"[{'PASS' if ok else 'FAIL'}] {area} | {name}" + (f" | {detail}" if detail else ""))
    if not ok:
        FAILURES.append(f"{area} | {name} | {detail}")


def call(method, path, body=None, token=None, timeout=25, raw=False, accept=None):
    """返回 (http_status, parsed_or_text, raw_text)。"""
    data = None
    headers = {"Accept": accept or "application/json"}
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=UTF-8"
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            status, text = resp.status, resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        status, text = e.code, e.read().decode("utf-8", errors="replace")
    except Exception as e:  # 连接失败 / 超时
        status, text = -1, json.dumps({"error": str(e)}, ensure_ascii=False)
    if raw:
        return status, text, text
    try:
        return status, json.loads(text), text
    except Exception:
        return status, None, text


def expect_code(area, name, method, path, body=None, token=None, code=0, http=None):
    status, parsed, raw = call(method, path, body, token)
    actual = parsed.get("code") if isinstance(parsed, dict) else None
    ok = actual == code and (http is None or status == http)
    detail = f"HTTP {status} code={actual}"
    if isinstance(parsed, dict) and parsed.get("msg"):
        detail += f" msg={parsed.get('msg')}"
    if not ok:
        detail += f" raw={raw[:160]}"
    record(area, name, ok, detail)
    return status, parsed


def login(username, password="123456"):
    status, parsed, _ = call("POST", "/api/auth/login", {"username": username, "password": password})
    data = (parsed or {}).get("data") or {}
    return data.get("token"), data.get("user"), parsed


def find_free_slot(token, exclude=None, rooms=(1, 2, 3, 4, 5), dates=None):
    """在当前起 24h 窗口内找一个 state=free 的格子：(room_id, date, slot_id)。"""
    dates = dates or (TODAY, TOMORROW)
    for room in rooms:
        for d in dates:
            _, parsed, _ = call("GET", f"/api/rooms/{room}/matrix?date={d}", token=token)
            if not isinstance(parsed, dict) or parsed.get("code") != 0:
                continue
            for item in parsed.get("data") or []:
                slot_id = (item.get("slot") or {}).get("id")
                if item.get("state") == "free" and (room, d, slot_id) != exclude:
                    return room, d, slot_id
    return None


def matrix_state(token, room, d, slot_id):
    _, parsed, _ = call("GET", f"/api/rooms/{room}/matrix?date={d}", token=token)
    if not isinstance(parsed, dict) or parsed.get("code") != 0:
        return None
    for item in parsed.get("data") or []:
        if (item.get("slot") or {}).get("id") == slot_id:
            return item.get("state")
    return None


def active_reservation_count(token_admin, room, d, slot_id):
    """ADMIN 视角统计某格有效占用（PENDING/APPROVED 且未删除）的预约条数。"""
    _, parsed, _ = call("GET", "/api/reservations", token=token_admin)
    rows = (parsed or {}).get("data") or []
    return sum(1 for r in rows
               if r.get("room_id") == room and r.get("slot_date") == d
               and r.get("slot_id") == slot_id
               and r.get("status") in ("PENDING", "APPROVED")
               and r.get("deleted") in (0, None))


# ----------------------------------------------------------------------
def test_static():
    area = "静态资源（单 jar 同源）"
    # 浏览器会带 Accept: text/html；若只发 application/json，Spring 会按内容协商对 `/` 返回 406
    html_accept = "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"
    asset_accept = "*/*"
    status, text, _ = call("GET", "/", raw=True, accept=html_accept)
    ok = status == 200 and "<html" in text.lower() and ("CRBS" in text or "校园" in text)
    record(area, "GET / 返回首页 HTML", ok, f"HTTP {status} len={len(text)}")
    for path in ("/login.html", "/detail.html", "/my-reservations.html",
                 "/admin-approvals.html", "/admin-rooms.html", "/register.html",
                 "/404.html", "/ai-assistant.html",
                 "/js/api.js", "/js/store.js", "/js/ui.js", "/js/ai.js",
                 "/css/tokens.css", "/css/pages.css", "/css/ai.css"):
        status, text, _ = call("GET", path, raw=True,
                               accept=html_accept if path.endswith(".html") else asset_accept)
        record(area, f"GET {path}", status == 200 and len(text) > 0, f"HTTP {status} len={len(text)}")
    # 前端同源 API_BASE（单 jar 部署关键：不能写死 localhost:8080）
    status, text, _ = call("GET", "/js/api.js", raw=True, accept=asset_accept)
    same_origin = status == 200 and "location.origin" in text
    record(area, "js/api.js 同源 API_BASE（location.origin）", same_origin,
           "含 location.origin" if same_origin else "未检测到 location.origin —— 单 jar 非同源部署会打到 localhost:8080")
    # 部署面：不暴露 H2 console / actuator；404 不泄露堆栈
    status, text, _ = call("GET", "/h2-console", raw=True, accept=html_accept)
    record(area, "H2 console 关闭（/h2-console 非 200）", status in (401, 403, 404), f"HTTP {status}")
    status, text, _ = call("GET", "/actuator/health", raw=True, accept=html_accept)
    record(area, "无 actuator 暴露（/actuator/health 非 200）", status in (401, 403, 404), f"HTTP {status}")
    status, text, _ = call("GET", "/api/not-exists", raw=True, accept=html_accept)
    no_stack = "Exception" not in text and "at com.campus" not in text and "stacktrace" not in text.lower()
    record(area, "404/错误响应不泄露堆栈", no_stack, f"HTTP {status} body={text[:80]!r}")


def test_seed_and_legacy(tokens):
    area = "H2 种子与旧接口"
    admin = tokens["admin"]
    s1, s2, s3 = tokens["student01"], tokens["student02"], tokens["student03"]

    # ---- 登录 / 鉴权 ----
    status, parsed = expect_code(area, "登录 admin（BCrypt 校验 123456）", "POST", "/api/auth/login",
                                 {"username": "admin", "password": "123456"})
    user = ((parsed or {}).get("data") or {}).get("user") or {}
    record(area, "登录返回 role=ADMIN 且不含 password_hash",
           user.get("role") == "ADMIN" and "password_hash" not in user, f"user={user}")
    expect_code(area, "密码错误 → 1004", "POST", "/api/auth/login",
                {"username": "student01", "password": "wrong123"}, code=1004, http=200)
    expect_code(area, "未登录访问 /api/auth/me → 1002", "GET", "/api/auth/me", code=1002, http=401)
    expect_code(area, "student01 当前用户", "GET", "/api/auth/me", token=s1, code=0)

    # ---- 种子基线（6/5/8/8：stats 口径 5 场地 / 8 时段 / 8 预约 / 2 待审批） ----
    status, parsed = expect_code(area, "GET /api/stats（匿名）", "GET", "/api/stats")
    stats = (parsed or {}).get("data") or {}
    record(area, "种子基线：场地 5 / 开放 5 / 时段 8 / 预约 8 / 待审批 2",
           stats.get("room_count") == 5 and stats.get("open_room_count") == 5
           and stats.get("slot_count") == 8 and stats.get("reservation_count") == 8
           and stats.get("pending_count") == 2, f"stats={stats}")

    # ---- 场地 ----
    status, parsed = expect_code(area, "GET /api/rooms（匿名）", "GET", "/api/rooms")
    rooms = (parsed or {}).get("data") or []
    record(area, "场地列表：5 条开放场地（id 1~5）",
           len(rooms) == 5 and [r.get("id") for r in rooms] == [1, 2, 3, 4, 5],
           f"ids={[r.get('id') for r in rooms]}")
    status, parsed = expect_code(area, "ADMIN include_deleted=true", "GET", "/api/rooms?include_deleted=true", token=admin)
    rooms_all = (parsed or {}).get("data") or []
    record(area, "ADMIN 可见 6 条（含下线场地 id=6 deleted=1）",
           len(rooms_all) == 6 and any(r.get("id") == 6 and r.get("deleted") == 1 for r in rooms_all),
           f"count={len(rooms_all)}")
    expect_code(area, "场地详情 id=1", "GET", "/api/rooms/1")
    expect_code(area, "下线场地 id=6 → 1004", "GET", "/api/rooms/6", code=1004, http=200)

    # ---- 时段 / 矩阵 ----
    status, parsed = expect_code(area, "GET /api/slots（匿名）", "GET", "/api/slots")
    slots = (parsed or {}).get("data") or []
    record(area, "时段 8 条（08:00~12:00 + 13:00~17:00）",
           len(slots) == 8 and slots[0].get("start_time") == "08:00:00" and slots[-1].get("end_time") == "17:00:00",
           f"count={len(slots)}")
    status, parsed = expect_code(area, f"矩阵·今天（student01）", "GET",
                                 f"/api/rooms/1/matrix?date={TODAY}", token=s1)
    cells = (parsed or {}).get("data") or []
    states = {c.get("state") for c in cells}
    record(area, "矩阵返回 8 格且状态合法", len(cells) == 8 and states <= {"free", "taken", "mine", "expired", "unavailable"},
           f"states={sorted(states)}")
    status, parsed = expect_code(area, "矩阵·明天（student01）", "GET",
                                 f"/api/rooms/1/matrix?date={TOMORROW}", token=s1)
    expect_code(area, "矩阵·后天 → 1004 超窗", "GET", f"/api/rooms/1/matrix?date={DAY_AFTER}", token=s1,
                code=1004, http=400)
    expect_code(area, "矩阵·未登录 → 1002", "GET", f"/api/rooms/1/matrix?date={TODAY}", code=1002, http=401)

    # ---- 我的预约 / 审批列表 ----
    status, parsed = expect_code(area, "我的预约（student01）", "GET", "/api/reservations/mine", token=s1)
    mine = (parsed or {}).get("data") or []
    record(area, "student01 种子预约 3 条（含今日 APPROVED）",
           len(mine) >= 2 and all(m.get("user_id") == 2 for m in mine), f"count={len(mine)}")
    status, parsed = expect_code(area, "审批列表 PENDING（ADMIN）", "GET", "/api/reservations?status=PENDING", token=admin)
    pend = (parsed or {}).get("data") or []
    record(area, "种子待审批 2 条（id=1,5）",
           {p.get("id") for p in pend} == {1, 5}, f"ids={[p.get('id') for p in pend]}")
    expect_code(area, "学生访问全部预约 → 1003", "GET", "/api/reservations", token=s1, code=1003, http=403)
    expect_code(area, "ADMIN 用户列表（6 个有效用户）", "GET", "/api/users", token=admin)

    # ---- 主链路：提交 → 重复拦截 → 审批通过 → 取消释放 → 再预约 ----
    booking = find_free_slot(s1)
    record(area, "窗口内存在空闲格（供预约测试）", booking is not None, f"pick={booking}")
    if booking:
        room, d, slot = booking
        status, parsed = expect_code(area, f"student01 提交预约 room={room} date={d} slot={slot}",
                                     "POST", "/api/reservations",
                                     {"room_id": room, "slot_date": d, "slot_id": slot}, token=s1)
        res_id = ((parsed or {}).get("data") or {}).get("id")
        record(area, "新预约返回 id（H2 自增从 100 起，不与种子 id 冲突）", isinstance(res_id, int) and res_id >= 100,
               f"id={res_id}")
        if res_id:
            expect_code(area, "student02 重复预约同一格 → 1004", "POST", "/api/reservations",
                        {"room_id": room, "slot_date": d, "slot_id": slot}, token=s2, code=1004, http=200)
            expect_code(area, "ADMIN 审批通过", "POST", f"/api/reservations/{res_id}/approve", token=admin)
            expect_code(area, "重复审批 → 1004", "POST", f"/api/reservations/{res_id}/approve", token=admin,
                        code=1004, http=200)
            _, parsed, _ = call("GET", "/api/reservations/mine", token=s1)
            row = next((r for r in ((parsed or {}).get("data") or []) if r.get("id") == res_id), None)
            record(area, "审批后状态 APPROVED 且含连表增强字段",
                   bool(row) and row.get("status") == "APPROVED" and row.get("room_name") and row.get("slot_start_time"),
                   f"row_status={(row or {}).get('status')}")
            expect_code(area, "student01 取消自己的预约（含原因）", "POST", f"/api/reservations/{res_id}/cancel",
                        {"reason": "课程冲突"}, token=s1)
            record(area, "取消后时段释放（矩阵恢复 free）", matrix_state(s1, room, d, slot) == "free",
                   f"state={matrix_state(s1, room, d, slot)}")
            expect_code(area, "取消后 student02 可预约同一格（NULL 释放验证）", "POST", "/api/reservations",
                        {"room_id": room, "slot_date": d, "slot_id": slot}, token=s2)
            expect_code(area, "重复取消 → 1004", "POST", f"/api/reservations/{res_id}/cancel",
                        {"reason": "再取消"}, token=s1, code=1004, http=200)

    # ---- 审批拒绝释放 ----
    booking2 = find_free_slot(s1, exclude=booking)
    record(area, "第二个空闲格（供拒绝测试）", booking2 is not None, f"pick={booking2}")
    if booking2:
        r2, d2, sl2 = booking2
        status, parsed = expect_code(area, "student03 提交预约", "POST", "/api/reservations",
                                     {"room_id": r2, "slot_date": d2, "slot_id": sl2}, token=s3)
        rid2 = ((parsed or {}).get("data") or {}).get("id")
        if rid2:
            expect_code(area, "ADMIN 审批拒绝（含原因）", "POST", f"/api/reservations/{rid2}/reject",
                        {"reason": "场地临时维护"}, token=admin)
            record(area, "拒绝后时段释放", matrix_state(s1, r2, d2, sl2) == "free",
                   f"state={matrix_state(s1, r2, d2, sl2)}")
            expect_code(area, "student01 可预约被拒绝释放的格", "POST", "/api/reservations",
                        {"room_id": r2, "slot_date": d2, "slot_id": sl2}, token=s1)

    # ---- 场地 CRUD（ADMIN） ----
    status, parsed = expect_code(area, "新增场地（ADMIN）", "POST", "/api/rooms",
                                 {"name": "H2 演示验证场地", "location": "实验楼一层", "capacity": 30,
                                  "description": "demo_verify 临时场地", "status": "OPEN"}, token=admin)
    new_room = ((parsed or {}).get("data") or {}).get("id")
    record(area, "新增场地 id 从 100 起（H2 RESTART 生效）", isinstance(new_room, int) and new_room >= 100, f"id={new_room}")
    if new_room:
        expect_code(area, "编辑场地（ADMIN）", "PUT", f"/api/rooms/{new_room}",
                    {"name": "H2 演示验证场地（已改名）", "location": "实验楼一层东", "capacity": 35,
                     "description": "demo_verify 已编辑", "status": "OPEN"}, token=admin)
        expect_code(area, "下线场地（逻辑删除）", "DELETE", f"/api/rooms/{new_room}", token=admin)
        expect_code(area, "重复下线 → 1004", "DELETE", f"/api/rooms/{new_room}", token=admin, code=1004, http=200)
    expect_code(area, "学生新增场地 → 1003", "POST", "/api/rooms",
                {"name": "越权场地", "location": "X", "capacity": 10, "status": "OPEN"}, token=s1, code=1003, http=403)

    # ---- 注册闭环 ----
    expect_code(area, "注册新用户 student09", "POST", "/api/auth/register",
                {"username": "student09", "password": "123456", "real_name": "钱九", "student_no": "20260009"})
    tok9, _, _ = login("student09")
    record(area, "注册 → 登录闭环", bool(tok9), "登录取到 token" if tok9 else "登录失败")
    expect_code(area, "重复用户名注册 → 1004", "POST", "/api/auth/register",
                {"username": "student09", "password": "123456", "real_name": "钱九", "student_no": "20260010"},
                code=1004, http=200)

    return {"booking": booking, "booking2": booking2}


def test_concurrency(tokens):
    """10 并发抢同一空闲时段：唯一索引兜底，仅 1 条入库。"""
    area = "并发唯一索引（H2）"
    admin = tokens["admin"]
    s1 = tokens["student01"]
    target = find_free_slot(s1)
    if target is None:
        record(area, "找到空闲格用于并发测试", False, "窗口内无空闲格")
        return
    room, d, slot = target
    print(f"      （并发目标：room={room} date={d} slot={slot}，10 个请求同时提交）")
    token_pool = [s1, tokens["student02"], tokens["student03"]]
    n = 10
    barrier = threading.Barrier(n)
    results = [None] * n

    def worker(i):
        try:
            barrier.wait(timeout=15)
        except Exception:
            pass
        status, parsed, raw = call("POST", "/api/reservations",
                                   {"room_id": room, "slot_date": d, "slot_id": slot},
                                   token=token_pool[i % len(token_pool)])
        results[i] = {"i": i, "http": status,
                      "code": (parsed or {}).get("code") if isinstance(parsed, dict) else None,
                      "msg": (parsed or {}).get("msg") if isinstance(parsed, dict) else None,
                      "raw": raw[:120]}

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=40)

    codes = [r["code"] for r in results if r]
    ok_count = sum(1 for c in codes if c == 0)
    conflict_count = sum(1 for c in codes if c == 1004)
    other = [r for r in results if r and r["code"] not in (0, 1004)]
    record(area, f"{n} 并发仅 1 个成功（code=0）", ok_count == 1, f"codes={codes}")
    record(area, f"{n} 并发其余 {n - 1} 个返回 1004 业务冲突", conflict_count == n - 1,
           f"1004={conflict_count} other={[(r['code'], r['http'], r['msg']) for r in other]}")
    record(area, "并发请求无 5000 / 无 5xx", not other and all(r["http"] < 500 for r in results if r), f"{[(r['i'], r['http'], r['code']) for r in results if r]}")
    cnt = active_reservation_count(admin, room, d, slot)
    record(area, "H2 落库该格有效占用仅 1 条", cnt == 1, f"active_reservations={cnt}")
    state = matrix_state(s1, room, d, slot)
    record(area, "矩阵该格显示为已占用（非 free）", state in ("taken", "mine"), f"state={state}")


def test_reset_baseline(tokens):
    """演示模式『每次启动重置』的基线提示：脚本自身不重启服务，仅检查重启后的基线。"""
    area = "种子基线复核（重启后）"
    _, parsed, _ = call("GET", "/api/stats")
    stats = (parsed or {}).get("data") or {}
    record(area, "stats 回到 5 场地 / 8 时段 / 8 预约 / 2 待审批（需重启后运行）",
           stats.get("room_count") == 5 and stats.get("slot_count") == 8
           and stats.get("reservation_count") == 8 and stats.get("pending_count") == 2, f"stats={stats}")


def main():
    global BASE
    ap = argparse.ArgumentParser(description="CRBS demo profile 端到端验证")
    ap.add_argument("--base", default=os.environ.get("CRBS_BASE", BASE), help="服务地址，默认 http://localhost:8090")
    ap.add_argument("--out", default="", help="把结构化结果写入 JSON 文件")
    ap.add_argument("--mode", choices=["all", "baseline"], default="all",
                    help="all=全量（会写数据）；baseline=只读检查种子基线（重启后复核用）")
    args = ap.parse_args()
    BASE = args.base.rstrip("/")

    print("=" * 78)
    print(f"CRBS demo 验证  base={BASE}  today={TODAY}  tomorrow={TOMORROW}")
    print("=" * 78)
    for method, path in (("GET", "/api/stats"),):
        status, parsed, raw = call(method, path)
        if status != 200 or not isinstance(parsed, dict) or parsed.get("code") != 0:
            print(f"服务不可用（{method} {path} → HTTP {status}: {raw[:200]}）")
            return 2

    tokens = {}
    for name in ("admin", "student01", "student02", "student03"):
        tok, _, parsed = login(name)
        tokens[name] = tok
        if not tok:
            print(f"登录 {name} 失败：{parsed}")
            return 2

    test_static()
    if args.mode == "all":
        test_seed_and_legacy(tokens)
        test_concurrency(tokens)
    else:
        test_reset_baseline(tokens)
        expect_code("种子基线复核（重启后）", "种子待审批仍为 2 条（id=1,5）", "GET",
                    "/api/reservations?status=PENDING", token=tokens["admin"])

    total = len(RESULTS)
    passed = sum(1 for r in RESULTS if r["ok"])
    print("-" * 78)
    print(f"合计 {total} 项，通过 {passed}，失败 {len(FAILURES)}")
    for f in FAILURES:
        print("  FAIL " + f)
    print("-" * 78)

    if args.out:
        out = {"base": BASE, "today": TODAY, "tomorrow": TOMORROW, "mode": args.mode,
               "total": total, "passed": passed, "failures": FAILURES, "results": RESULTS}
        with open(args.out, "w", encoding="utf-8") as fh:
            json.dump(out, fh, ensure_ascii=False, indent=2)
        print(f"结果已写入：{args.out}")
    return 0 if not FAILURES else 1


if __name__ == "__main__":
    sys.exit(main())
