# -*- coding: utf-8 -*-
"""
实验十三 · 接口验收测试脚本（独立于后端自测，Lead 侧验收用）

覆盖：
  A. 认证 10 项（登录成功/失败、注册成功/重复/校验、me、无 token）
  B. 权限 4 项（学生调管理员接口、管理员预约、学生取消他人预约、未登录访问）
  C. 场地 6 项（列表、含已删除、详情、不存在、新增/编辑/下线）
  D. 时段 2 项（字典、矩阵 free/taken/expired/invalid date）
  E. 预约 10 项（创建、冲突、我的预约、全部预约、审批、重复审批、拒绝、取消、取消后释放、统计）
  F. CORS 预检 1 项 + SRS 专项 2 项（token 2h、矩阵隐私）
  G. 响应格式 3 项（统一 {code,msg,data}、snake_case 字段、DATETIME 格式）

用法：
  python scripts/api_test.py            # 需后端已在 8080 运行
  python scripts/api_test.py --no-reset # 不在开跑前清理测试产生的数据
输出：
  控制台 PASS/FAIL 明细 + docs/api_test_result.json
"""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = os.environ.get("API_BASE", "http://localhost:8080")
MYSQL = r"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULT_FILE = os.path.join(ROOT, "docs", "api_test_result.json")


def _load_db_password():
    """从环境变量或工程根目录 .env 读取 MySQL 口令（比赛版：不硬编码口令）。"""
    if os.environ.get("DB_PASSWORD"):
        return os.environ["DB_PASSWORD"]
    env_file = os.path.join(ROOT, ".env")
    if os.path.exists(env_file):
        with open(env_file, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if line.startswith("DB_PASSWORD=") and not line.startswith("#"):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


MYSQL_PWD = _load_db_password()
if not MYSQL_PWD:
    sys.stderr.write("[提示] 未设置 DB_PASSWORD（请配置 .env 或环境变量，参考 .env.example）；MySQL 清理/校验步骤将失败。\n")

results = []


def record(case_id, name, ok, detail=""):
    results.append({"case": case_id, "name": name, "ok": bool(ok), "detail": str(detail)[:600]})
    flag = "PASS" if ok else "FAIL"
    print(f"[{flag}] {case_id:<6} {name}")
    if not ok:
        print(f"        detail: {str(detail)[:600]}")


def call(method, path, body=None, token=None, raw=False):
    url = BASE + path
    data = None
    headers = {"Accept": "application/json"}
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json; charset=UTF-8"
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            text = r.read().decode("utf-8", "replace")
            return r.status, (text if raw else json.loads(text))
    except urllib.error.HTTPError as e:
        text = e.read().decode("utf-8", "replace")
        try:
            return e.code, json.loads(text)
        except Exception:
            return e.code, {"raw": text}


def expect(case_id, name, method, path, body=None, token=None,
           code=0, http=None, check=None):
    status, resp = call(method, path, body, token)
    ok = True
    detail = f"HTTP {status} resp={json.dumps(resp, ensure_ascii=False)[:400]}"
    if not isinstance(resp, dict) or "code" not in resp:
        ok = False
    elif resp.get("code") != code:
        ok = False
    if ok and http is not None and status != http:
        ok = False
        detail += f" (期望 HTTP {http})"
    if ok and check is not None:
        try:
            ok = bool(check(resp.get("data")))
        except Exception as e:  # noqa: BLE001
            ok = False
            detail += f" check() 异常: {e}"
    record(case_id, name, ok, detail)
    return resp


def mysql_exec(sql):
    env = dict(os.environ, MYSQL_PWD=MYSQL_PWD)
    subprocess.run([MYSQL, "-u", "root", "-h", "127.0.0.1", "--default-character-set=utf8mb4",
                    "-D", "campus_booking", "-e", sql],
                   env=env, check=True, capture_output=True)


def reset_artifacts():
    """清掉上一次测试产生的数据，保留实验三初始的 9 条预约 / 6 场地 / 7 用户"""
    mysql_exec("DELETE FROM t_reservation WHERE id > 9; "
               "DELETE FROM t_room WHERE id > 6; "
               "DELETE FROM t_user WHERE id > 7;")


def main():
    reset = "--no-reset" not in sys.argv
    if reset:
        try:
            reset_artifacts()
            print("== 已清理上次测试产生的数据 ==")
        except Exception as e:  # noqa: BLE001
            print("!! 清理失败（继续测试）：", e)

    today = date.today().isoformat()
    tomorrow = (date.today() + timedelta(days=1)).isoformat()

    # ---------------- A. 认证 ----------------
    r = expect("T01", "学生登录成功（student01/123456）", "POST", "/api/auth/login",
               {"username": "student01", "password": "123456"},
               check=lambda d: d and d.get("token") and d["user"]["role"] == "STUDENT")
    stu_token = (r.get("data") or {}).get("token") if isinstance(r, dict) else None

    r = expect("T02", "管理员登录成功（admin/123456）", "POST", "/api/auth/login",
               {"username": "admin", "password": "123456"},
               check=lambda d: d and d.get("token") and d["user"]["role"] == "ADMIN")
    admin_token = (r.get("data") or {}).get("token") if isinstance(r, dict) else None

    expect("T03", "密码错误 → 1004", "POST", "/api/auth/login",
           {"username": "student01", "password": "000000"}, code=1004)
    expect("T04", "账号不存在 → 1004", "POST", "/api/auth/login",
           {"username": "nobody", "password": "123456"}, code=1004)
    expect("T05", "GET me 带 token → 0", "GET", "/api/auth/me", token=stu_token,
           check=lambda d: d and d.get("username") == "student01" and "password_hash" not in d)
    expect("T06", "GET me 无 token → 401/1002", "GET", "/api/auth/me", code=1002, http=401)
    expect("T07", "注册成功 → 0", "POST", "/api/auth/register",
           {"username": "student09", "password": "123456", "real_name": "钱九", "student_no": "20260009"},
           check=lambda d: d and d.get("role") == "STUDENT" and d.get("username") == "student09")
    expect("T08", "用户名重复 → 1004", "POST", "/api/auth/register",
           {"username": "student09", "password": "123456", "real_name": "钱九", "student_no": "20260010"}, code=1004)
    expect("T09", "学号重复 → 1004", "POST", "/api/auth/register",
           {"username": "student10", "password": "123456", "real_name": "吴十", "student_no": "20260001"}, code=1004)
    expect("T10", "注册参数非法（密码 3 位）→ 1001", "POST", "/api/auth/register",
           {"username": "student11", "password": "123", "real_name": "郑十一", "student_no": "20260011"}, code=1001)

    # ---------------- B. 权限 ----------------
    expect("T11", "学生调 /api/users → 1003", "GET", "/api/users", token=stu_token, code=1003)
    expect("T12", "未登录调 /api/reservations → 1002", "GET", "/api/reservations", code=1002, http=401)
    expect("T13", "学生调场地新增 → 1003", "POST", "/api/rooms",
           {"name": "x", "location": "y", "capacity": 10, "description": "", "status": "OPEN"},
           token=stu_token, code=1003)
    expect("T14", "管理员提交预约 → 1004（不参与预约）", "POST", "/api/reservations",
           {"room_id": 1, "slot_date": tomorrow, "slot_id": 8}, token=admin_token, code=1004)

    # ---------------- C. 场地 ----------------
    r = expect("T15", "场地列表 → 5 条开放场地", "GET", "/api/rooms",
               check=lambda d: isinstance(d, list) and len(d) >= 5)
    room = (r.get("data") or [{}])[0] if isinstance(r, dict) else {}
    expect("T16", "列表字段 snake_case + DATETIME 格式", "GET", "/api/rooms",
           check=lambda d: d and all(k in d[0] for k in
                                     ("id", "name", "location", "capacity", "status", "create_time", "deleted"))
           and len(str(d[0]["create_time"])) == 19 and "T" not in str(d[0]["create_time"]))
    expect("T17", "场地管理含已删除（admin）→ 6 条", "GET", "/api/rooms?include_deleted=true",
           token=admin_token, check=lambda d: isinstance(d, list) and len(d) == 6)
    expect("T18", "场地详情 → 0", "GET", "/api/rooms/1",
           check=lambda d: d and d.get("id") == 1 and d.get("status") == "OPEN")
    expect("T19", "场地不存在 → 1004", "GET", "/api/rooms/99999", code=1004)

    r = expect("T20", "管理员新增场地 → 0", "POST", "/api/rooms",
               {"name": "测试场地", "location": "测试楼一层", "capacity": 30,
                "description": "接口测试用", "status": "OPEN"},
               token=admin_token, check=lambda d: d and d.get("id") and d.get("name") == "测试场地")
    new_room_id = (r.get("data") or {}).get("id") if isinstance(r, dict) else None
    if new_room_id:
        expect("T21", "管理员编辑场地 → 0", "PUT", f"/api/rooms/{new_room_id}",
               {"name": "测试场地(改)", "location": "测试楼二层", "capacity": 35,
                "description": "接口测试用-改", "status": "OPEN"},
               token=admin_token, check=lambda d: d and d.get("name") == "测试场地(改)" and d.get("capacity") == 35)
        expect("T22", "管理员下线场地（逻辑删除）→ 0", "DELETE", f"/api/rooms/{new_room_id}", token=admin_token)
        expect("T23", "下线后详情 → 1004", "GET", f"/api/rooms/{new_room_id}", code=1004)

    # ---------------- D. 时段与矩阵 ----------------
    r = expect("T24", "时段字典 → 8 条", "GET", "/api/slots",
               check=lambda d: isinstance(d, list) and len(d) == 8
               and all(k in d[0] for k in ("id", "start_time", "end_time", "sort_order", "enabled")))
    slots = (r.get("data") or []) if isinstance(r, dict) else []

    expect("T25", "矩阵明天 → state 均为契约枚举值（含 unavailable）", "GET",
           f"/api/rooms/1/matrix?date={tomorrow}", token=stu_token,
           check=lambda d: isinstance(d, list) and len(d) == 8
           and all(x.get("state") in ("free", "taken", "mine", "expired", "unavailable") for x in d))
    expect("T25b", "矩阵 taken 格不返回他人姓名/学号（隐私，P0-1）", "GET",
           f"/api/rooms/1/matrix?date={tomorrow}", token=stu_token,
           check=lambda d: all(x.get("reservation") is None
                               for x in (d or []) if x.get("state") != "mine"))
    expect("T26", "矩阵非法日期（后天）→ HTTP 400 / code 1004", "GET",
           f"/api/rooms/1/matrix?date={(date.today() + timedelta(days=2)).isoformat()}",
           token=stu_token, code=1004, http=400)
    # 今天已过期时段（若当前时间已过 08:00）
    if datetime.now().hour >= 9:
        expect("T27", "矩阵今天已过期时段 → expired", "GET",
               f"/api/rooms/1/matrix?date={today}", token=stu_token,
               check=lambda d: any(x.get("state") == "expired" for x in d))
    else:
        record("T27", "矩阵今天已过期时段 → expired", True, "当前时间早于 09:00，跳过")

    # ---------------- E. 预约主链路 ----------------
    # SRS「未来一天」= 当前起 24 小时：动态扫描 今天/明天 × 各场地，找窗口内 free 的格子
    def find_free_slot(token, exclude=None):
        for room in (2, 3, 4, 5, 1):
            for d in (tomorrow, today):
                st, resp = call("GET", f"/api/rooms/{room}/matrix?date={d}", token=token)
                if resp.get("code") != 0:
                    continue
                for item in resp.get("data") or []:
                    key = (room, d, item["slot"]["id"])
                    if item.get("state") == "free" and key != exclude:
                        return room, d, item["slot"]["id"]
        return None

    target = find_free_slot(stu_token)
    record("T28", "找到 24 小时窗口内空闲时段", target is not None, f"target={target}")
    t_room, t_date, t_slot = target if target else (2, tomorrow, 2)

    expect("T29", "学生提交预约 → 0（PENDING，occupancy_marker=1）", "POST", "/api/reservations",
           {"room_id": t_room, "slot_date": t_date, "slot_id": t_slot},
           token=stu_token,
           check=lambda d: d and d.get("status") == "PENDING" and d.get("occupancy_marker") == 1
           and d.get("slot_date") == t_date)
    # 同一时段用另一学生再预约 → 冲突
    r = call("POST", "/api/auth/login", {"username": "student03", "password": "123456"})
    stu3_token = (r[1].get("data") or {}).get("token") if r[1].get("code") == 0 else None
    expect("T30", "同时段重复预约 → 1004（唯一索引兜底）", "POST", "/api/reservations",
           {"room_id": t_room, "slot_date": t_date, "slot_id": t_slot},
           token=stu3_token, code=1004)
    expect("T31", "预约已过期时段 → 1004", "POST", "/api/reservations",
           {"room_id": 2, "slot_date": today, "slot_id": 1}, token=stu3_token, code=1004)
    expect("T32", "预约已下线场地 → 1004", "POST", "/api/reservations",
           {"room_id": 6, "slot_date": tomorrow, "slot_id": 1}, token=stu3_token, code=1004)
    expect("T32b", "预约超出 24 小时窗口的时段 → HTTP 400 / code 1004（P0-2）", "POST", "/api/reservations",
           {"room_id": 2, "slot_date": tomorrow, "slot_id": 8}, token=stu3_token, code=1004, http=400)

    r = expect("T33", "我的预约 → 含刚创建的记录", "GET", "/api/reservations/mine", token=stu_token,
               check=lambda d: isinstance(d, list) and any(x.get("room_name") and x.get("slot_start_time")
                                                          and x.get("slot_date") == t_date for x in d))
    mine = (r.get("data") or []) if isinstance(r, dict) else []
    my_new_id = next((x["id"] for x in mine if x.get("room_id") == t_room and x.get("slot_date") == t_date
                      and x.get("status") == "PENDING"), None)

    expect("T34", "管理员全部预约 → 含 user_real_name/学号", "GET", "/api/reservations", token=admin_token,
           check=lambda d: isinstance(d, list) and len(d) >= 5
           and all("user_real_name" in x for x in d))
    expect("T35", "学生查看全部预约 → 1003", "GET", "/api/reservations", token=stu_token, code=1003)

    if my_new_id:
        expect("T36", "管理员审批通过 → 0", "POST", f"/api/reservations/{my_new_id}/approve", token=admin_token)
        expect("T37", "重复审批 → 1004", "POST", f"/api/reservations/{my_new_id}/approve",
               token=admin_token, code=1004)
        expect("T38", "学生试图审批 → 1003", "POST", f"/api/reservations/{my_new_id}/approve",
               token=stu_token, code=1003)

    # 拒绝：取一条 PENDING（种子 id=5；审批不受 24 小时窗口限制）
    expect("T39", "管理员拒绝（带原因，释放时段）→ 0", "POST", "/api/reservations/5/reject",
           {"reason": "接口验收测试-场地维护"}, token=admin_token)
    expect("T40", "拒绝后记录 REJECTED 且 occupancy_marker=null", "GET",
           "/api/reservations?status=REJECTED", token=admin_token,
           check=lambda d: isinstance(d, list) and any(
               x.get("id") == 5 and x.get("occupancy_marker") is None for x in d))

    # 取消：学生取消自己的新预约（APPROVED 状态也允许取消）
    if my_new_id:
        expect("T41", "学生取消自己的预约 → 0（释放时段）", "POST",
               f"/api/reservations/{my_new_id}/cancel", {"reason": "接口验收测试-取消"}, token=stu_token)
        r = expect("T42", "取消后矩阵该时段释放为 free", "GET",
                   f"/api/rooms/{t_room}/matrix?date={t_date}", token=stu_token,
                   check=lambda d: any(x["slot"]["id"] == t_slot
                                       and x.get("state") == "free" for x in d))
        expect("T43", "重复取消 → 1004", "POST", f"/api/reservations/{my_new_id}/cancel",
               {"reason": "再取消一次"}, token=stu_token, code=1004)
    expect("T44", "学生取消他人预约 → 1003", "POST", "/api/reservations/2/cancel",
           {"reason": "越权测试"}, token=stu_token, code=1003)

    # ---------------- F. 统计 / 用户 / CORS ----------------
    expect("T45", "统计接口 → 字段齐全", "GET", "/api/stats",
           check=lambda d: d and all(k in d for k in
                                     ("room_count", "open_room_count", "slot_count",
                                      "reservation_count", "pending_count")))
    expect("T46", "管理员用户列表 → 无 password_hash", "GET", "/api/users", token=admin_token,
           check=lambda d: isinstance(d, list) and len(d) >= 6
           and all("password_hash" not in u for u in d))
    expect("T47", "退出登录 → 0", "POST", "/api/auth/logout", token=stu_token)

    # CORS 预检
    req = urllib.request.Request(BASE + "/api/rooms", method="OPTIONS", headers={
        "Origin": "http://localhost:8081",
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "authorization,content-type",
    })
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            allow_origin = r.headers.get("Access-Control-Allow-Origin")
            allow_headers = (r.headers.get("Access-Control-Allow-Headers") or "").lower()
            ok = allow_origin in ("http://localhost:8081", "*") and "authorization" in allow_headers
            record("T48", "CORS 预检放行 8081 + Authorization 头", ok,
                   f"HTTP {r.status} ACAO={allow_origin} ACAH={allow_headers}")
    except Exception as e:  # noqa: BLE001
        record("T48", "CORS 预检放行 8081 + Authorization 头", False, e)

    # ---------------- F2. SRS 安全/时间窗专项 ----------------
    # token 有效期 2 小时（SRS 表 25）：token 载荷格式 userId.expireMillis.signature
    try:
        expire_ms = int(stu_token.split(".")[1])
        hours = (expire_ms / 1000 - time.time()) / 3600
        record("T49", "Token 有效期为 2 小时（SRS 表 25，P0-3）", 1.9 <= hours <= 2.05,
               f"剩余 {hours:.2f} 小时")
    except Exception as e:  # noqa: BLE001
        record("T49", "Token 有效期为 2 小时（SRS 表 25，P0-3）", False, f"token 解析失败: {e}")

    # 矩阵只返回 8 格且不泄漏他人信息（taken + unavailable 的 reservation 均为 null）
    st, resp = call("GET", f"/api/rooms/2/matrix?date={tomorrow}", token=stu_token)
    leak_fields = ("user_id", "user_real_name", "user_student_no")
    leaked = []
    for item in resp.get("data") or []:
        if item.get("state") != "mine" and item.get("reservation"):
            leaked.append({k: item["reservation"].get(k) for k in leak_fields})
    record("T50", "矩阵非 mine 格不泄漏他人 user_id/姓名/学号（SRS 表 12）", not leaked,
           f"泄漏 {len(leaked)} 格" if leaked else "无泄漏")

    # ---------------- 汇总 ----------------
    total = len(results)
    passed = sum(1 for x in results if x["ok"])
    failed = [x for x in results if not x["ok"]]
    summary = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "base": BASE,
        "total": total,
        "passed": passed,
        "failed": len(failed),
        "rate": round(passed / total * 100, 1) if total else 0,
        "failures": failed,
        "cases": results,
    }
    os.makedirs(os.path.dirname(RESULT_FILE), exist_ok=True)
    with open(RESULT_FILE, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print("\n" + "=" * 70)
    print(f"总计 {total} 项，通过 {passed} 项，失败 {len(failed)} 项，通过率 {summary['rate']}%")
    if failed:
        print("失败用例：")
        for x in failed:
            print(f"  - {x['case']} {x['name']}")
            print(f"    {x['detail'][:300]}")
    print(f"结果已写入 {RESULT_FILE}")
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
