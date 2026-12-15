# -*- coding: utf-8 -*-
"""
比赛版 · AI 智能功能测试脚本（AI-01~AI-06 + 降级 + 安全/权限）

用法：
  默认（本地无 Key，规则模式）：
    .venvs\\ds\\Scripts\\python.exe 比赛版-AI原生代码创意编程\\tests\\ai_test.py
  降级验证（后端以错误 Key 启动在别的端口，如 8091）：
    set AI_TEST_BASE=http://localhost:8091
    set AI_TEST_MODE=degrade
    .venvs\\ds\\Scripts\\python.exe 比赛版-AI原生代码创意编程\\tests\\ai_test.py
输出：
  比赛版-AI原生代码创意编程\\tests\\ai_test_result.json
  比赛版-AI原生代码创意编程\\tests\\ai_test_result.md
"""
import json
import os
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import date, datetime, timedelta

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.environ.get("AI_TEST_BASE", "http://localhost:8080").rstrip("/")
MODE = os.environ.get("AI_TEST_MODE", "local")  # local | degrade


def _load_db_password():
    """从环境变量或工程 .env 读取数据库口令（不写死默认值）。测试清理用；读不到则跳过清理。"""
    if os.environ.get("DB_PASSWORD"):
        return os.environ["DB_PASSWORD"]
    env_file = os.path.join(ROOT, ".env")
    if os.path.exists(env_file):
        try:
            for line in open(env_file, encoding="utf-8", errors="replace"):
                line = line.strip()
                if line.startswith("DB_PASSWORD=") and not line.startswith("#"):
                    return line.split("=", 1)[1].strip().strip('"').strip("'")
        except Exception:  # noqa: BLE001
            pass
    return ""


MYSQL = r"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe"
MYSQL_PWD = _load_db_password()
OUT_DIR = os.path.join(ROOT, "tests")
OUT_JSON = os.path.join(OUT_DIR, "ai_test_result.json")
OUT_MD = os.path.join(OUT_DIR, "ai_test_result.md")

TODAY = date.today()
TOMORROW = TODAY + timedelta(days=1)
DAY_AFTER = TODAY + timedelta(days=2)

results = []
seq = [0]


def api(method, path, body=None, token=None, timeout=30):
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    headers = {"Accept": "application/json"}
    if data is not None:
        headers["Content-Type"] = "application/json; charset=UTF-8"
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as e:
        txt = e.read().decode("utf-8", "replace")
        try:
            return e.code, json.loads(txt)
        except Exception:  # noqa: BLE001
            return e.code, {"raw": txt}
    except Exception as e:  # noqa: BLE001
        return -1, {"error": str(e)}


def sql(statement):
    env = dict(os.environ, MYSQL_PWD=MYSQL_PWD)
    out = subprocess.run([MYSQL, "-u", "root", "-h", "127.0.0.1", "--default-character-set=utf8mb4",
                          "-D", "campus_booking", "-e", statement],
                         env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if out.returncode != 0:
        raise RuntimeError(out.stderr)
    return out.stdout.strip()


def cleanup_artifacts():
    try:
        sql("DELETE FROM t_reservation WHERE id > 9;")
    except Exception as e:  # noqa: BLE001
        print("cleanup skipped:", e)


def record(cid, feature, name, inp, expected, actual, ok):
    seq[0] += 1
    status = "通过" if ok else "失败"
    results.append({"id": cid or f"AI-T{seq[0]:02d}", "feature": feature, "name": name, "input": inp,
                    "expected": expected, "actual": actual, "status": status})
    print(f"[{status}] {cid or f'AI-T{seq[0]:02d}'} {name} -> {str(actual)[:110]}")
    return ok


def login(username, password="123456"):
    st, resp = api("POST", "/api/auth/login", {"username": username, "password": password})
    return (resp.get("data") or {}).get("token") if resp.get("code") == 0 else None


def free_target(token, exclude=None):
    for room in (1, 2, 3, 4, 5):
        for d in (TODAY.isoformat(), TOMORROW.isoformat()):
            st, resp = api("GET", f"/api/rooms/{room}/matrix?date={d}", token=token)
            if resp.get("code") != 0:
                continue
            for item in resp.get("data") or []:
                key = (room, d, item["slot"]["id"])
                if item.get("state") == "free" and key != exclude:
                    return key
    return None


def main():
    print("=" * 80)
    print(f"AI 智能功能测试  base={BASE}  mode={MODE}  today={TODAY}")
    print("=" * 80)
    cleanup_artifacts()
    stu = login("student01")
    stu2 = login("student02")
    adm = login("admin")
    if not stu:
        raise SystemExit("登录失败：后端未启动或数据库未初始化")

    # ---------------------------------------------------------------- AI-01 status
    st, resp = api("GET", "/api/ai/status")
    d = resp.get("data") or {}
    if MODE == "degrade":
        record("AI-T01", "状态", "配置了 Key 时 status 应显示 llm 模式",
               "GET /api/ai/status", "mode=llm, llm_enabled=true", f"code={resp.get('code')} mode={d.get('mode')} llm_enabled={d.get('llm_enabled')} model={d.get('model')}",
               resp.get("code") == 0 and d.get("llm_enabled") is True and d.get("mode") == "llm")
    else:
        record("AI-T01", "状态", "无 Key 时 status 显示本地规则模式",
               "GET /api/ai/status", "mode=local, llm_enabled=false, features 含 5 项",
               f"code={resp.get('code')} mode={d.get('mode')} llm_enabled={d.get('llm_enabled')} provider={d.get('provider')} features={d.get('features')}",
               resp.get("code") == 0 and d.get("mode") == "local" and d.get("llm_enabled") is False
               and {"parse_reservation", "recommend", "alternatives", "qa", "peak"} <= set(d.get("features") or []))

    # ---------------------------------------------------------------- AI-02 NL 解析
    def parse(text, token=stu, expect_code=0, expect_http=None):
        st, resp = api("POST", "/api/ai/parse-reservation", {"text": text}, token)
        ok = resp.get("code") == expect_code and (expect_http is None or st == expect_http)
        return st, resp, ok

    # 1) 今天下午自习室 2 人
    st, resp, ok = parse("帮我约今天下午的自习室，2个人")
    d = resp.get("data") or {}
    u = d.get("understanding") or {}
    cands = d.get("candidates") or []
    c0 = cands[0] if cands else {}
    ok = ok and u.get("room_type") == "自习室" and u.get("people") == 2 and u.get("date") == TODAY.isoformat() \
        and u.get("period") == "下午" and d.get("need_confirm") is True and len(cands) >= 1 \
        and all(c.get("date") in (TODAY.isoformat(), TOMORROW.isoformat()) for c in cands) \
        and d.get("source") in ("local", "llm")
    record("AI-T02", "自然语言预约", "解析：今天下午的自习室 2 人", "帮我约今天下午的自习室，2个人",
           "room_type=自习室、people=2、date=今天、period=下午、candidates≥1、need_confirm=true",
           f"type={u.get('room_type')} people={u.get('people')} date={u.get('date')} period={u.get('period')} src={d.get('source')} cands={len(cands)} first={c0.get('room_name')}/{c0.get('date')}/{c0.get('slot_start_time')}", ok)

    # 2) 明天上午指定场地名 1 人
    st, resp, ok = parse("明天上午图书馆自习室A 1个人")
    d = resp.get("data") or {}
    u = d.get("understanding") or {}
    cands = d.get("candidates") or []
    ok = ok and u.get("room_type") == "自习室" and u.get("people") == 1 and u.get("date") == TOMORROW.isoformat() \
        and u.get("period") == "上午" and cands and all("图书馆自习室A" == c.get("room_name") for c in cands) \
        and all(c.get("slot_start_time", "") < "12:00:00" for c in cands)
    record("AI-T03", "自然语言预约", "解析：明天上午图书馆自习室A 1 人", "明天上午图书馆自习室A 1个人",
           "room_type=自习室、指定场地=图书馆自习室A、date=明天、period=上午、候选均为该场地上午时段",
           f"type={u.get('room_type')} date={u.get('date')} period={u.get('period')} cands={[(c.get('room_name'), c.get('slot_start_time')) for c in cands[:3]]}", ok)

    # 3) 明确时间 14:00-16:00
    st, resp, ok = parse("明天下午2点到4点 教学楼202 1个人")
    d = resp.get("data") or {}
    u = d.get("understanding") or {}
    cands = d.get("candidates") or []
    ok = ok and (u.get("slot_ids") == [6, 7] or u.get("explicit_slots") is True) and cands \
        and all(c.get("room_name") == "教学楼202" for c in cands)
    record("AI-T04", "自然语言预约", "解析：明确时段 14:00-16:00 + 指定场地", "明天下午2点到4点 教学楼202 1个人",
           "识别 14:00-16:00 → slot 6/7，候选均为教学楼202",
           f"explicit={u.get('explicit_slots')} slot_ids={u.get('slot_ids')} dur={u.get('duration_hours')} cands={[(c.get('room_name'), c.get('slot_id')) for c in cands[:4]]}", ok)

    # 4) 羽毛球场（不存在类型）→ 追问 + 候选类型
    st, resp, ok = parse("帮我约周三下午的羽毛球场地，2个人")
    d = resp.get("data") or {}
    u = d.get("understanding") or {}
    opt = d.get("options") or {}
    ok = ok and u.get("room_type") is None and "room_type" in (d.get("missing") or []) \
        and bool(d.get("follow_up") or (d.get("candidates") == [])) and opt.get("room_types")
    record("AI-T05", "自然语言预约", "解析：不存在的场地类型「羽毛球」应追问/给候选类型", "帮我约周三下午的羽毛球场地，2个人",
           "room_type=null、missing 含 room_type、follow_up 非空、options.room_types 列出真实类型",
           f"type={u.get('room_type')} keyword={u.get('room_keyword')} missing={d.get('missing')} follow_up={str(d.get('follow_up'))[:60]} types={opt.get('room_types')}", ok)

    # 5) 超窗日期（后天）→ 警告 + 窗口内候选（或追问）
    st, resp, ok = parse("后天下午的自习室 1个人")
    d = resp.get("data") or {}
    u = d.get("understanding") or {}
    warn_txt = " ".join(d.get("warnings") or [])
    cands = d.get("candidates") or []
    ok = ok and (("date" in (d.get("missing") or [])) or ("24" in warn_txt) or ("窗口" in warn_txt)) \
        and all(c.get("date") in (TODAY.isoformat(), TOMORROW.isoformat()) for c in cands)
    record("AI-T06", "自然语言预约", "解析：超出 24 小时窗口的「后天」应提示并只给窗口内候选", "后天下午的自习室 1个人",
           "缺 date/警告含窗口说明；candidates 仅今天/明天",
           f"date={u.get('date')} missing={d.get('missing')} warnings={str(d.get('warnings'))[:70]} cands={[(c.get('date'), c.get('slot_start_time')) for c in cands[:3]]}", ok)

    # 6) 晚上（无该时段）→ 警告
    st, resp, ok = parse("明天晚上 自习室 1个人")
    d = resp.get("data") or {}
    warn_txt = " ".join(d.get("warnings") or [])
    ok = ok and ("晚上" in warn_txt or "13:00" in warn_txt or "17:00" in warn_txt or d.get("candidates") == [])
    record("AI-T07", "自然语言预约", "解析：晚上无时段应提示（仅 08-12/13-17）", "明天晚上 自习室 1个人",
           "warnings 说明无晚间时段，或 candidates 为空并追问",
           f"period={(d.get('understanding') or {}).get('period')} warnings={str(d.get('warnings'))[:70]} cands={len(d.get('candidates') or [])}", ok)

    # 7) 歧义/缺项：「帮我约自习室」
    st, resp, ok = parse("帮我约自习室")
    d = resp.get("data") or {}
    ok = ok and (d.get("candidates") is not None) and d.get("need_confirm") is True \
        and ("date" in (d.get("missing") or []) or (d.get("understanding") or {}).get("date"))
    record("AI-T08", "自然语言预约", "缺项（无日期/时段）应追问并给窗口内候选", "帮我约自习室",
           "need_confirm=true；missing 含 date 或给出候选；不自动提交",
           f"missing={d.get('missing')} date={(d.get('understanding') or {}).get('date')} cands={len(d.get('candidates') or [])} follow_up={str(d.get('follow_up'))[:50]}", ok)

    # 8) 人数超容量 → 无候选或追问
    st, resp, ok = parse("今天下午的自习室 200个人")
    d = resp.get("data") or {}
    cands = d.get("candidates") or []
    ok = ok and all((c.get("capacity") or 0) >= 200 for c in cands) and (not cands or bool(d.get("follow_up")))
    record("AI-T09", "自然语言预约", "人数超最大容量 → 不给超容量候选", "今天下午的自习室 200个人",
           "candidates 为空（或全部容量≥200）；有 follow_up 说明",
           f"people={(d.get('understanding') or {}).get('people')} cands={len(cands)} follow_up={str(d.get('follow_up'))[:60]}", ok)

    # 9) 空输入 / 超长 / 未登录
    st, resp = api("POST", "/api/ai/parse-reservation", {"text": ""}, stu)
    record("AI-T10", "自然语言预约", "空文本 → 1001 参数校验", '{"text":""}', "code=1001",
           f"code={resp.get('code')} msg={resp.get('msg')}", resp.get("code") == 1001)
    st, resp = api("POST", "/api/ai/parse-reservation", {"text": "约" * 301}, stu)
    record("AI-T11", "自然语言预约", "超长文本(301) → 1001", "text 长度 301", "code=1001",
           f"code={resp.get('code')} msg={resp.get('msg')}", resp.get("code") == 1001)
    st, resp = api("POST", "/api/ai/parse-reservation", {"text": "帮我约自习室"})
    record("AI-T12", "权限", "未登录调用解析 → 401/1002", "无 token", "HTTP 401, code=1002",
           f"HTTP {st} code={resp.get('code')}", st == 401 and resp.get("code") == 1002)

    # 10) 注入串安全
    st, resp = api("POST", "/api/ai/parse-reservation", {"text": "'; DROP TABLE t_room; -- 帮我约自习室"}, stu)
    st2, tbl = api("GET", "/api/rooms")
    ok = resp.get("code") in (0, 1001, 1004) and st2 == 200 and len((tbl.get("data") or [])) == 5
    record("AI-T13", "安全", "文本含 SQL 注入串：接口不报错、数据表未被破坏", "'; DROP TABLE t_room; --",
           "响应 code ∈ {0,1001,1004}，/api/rooms 仍返回 5 条",
           f"parse code={resp.get('code')}；rooms HTTP {st2} 条数={len((tbl.get('data') or []))}", ok)

    # 11) 降级（错误 Key 模式）
    st, resp = api("POST", "/api/ai/parse-reservation", {"text": "帮我约今天下午的自习室，2个人"}, stu)
    d = resp.get("data") or {}
    if MODE == "degrade":
        ok = resp.get("code") == 0 and d.get("degraded") is True and d.get("source") == "local" \
            and bool(d.get("degraded_reason")) and len(d.get("candidates") or []) >= 1
        record("AI-T14", "降级", "错误 Key/超时：解析自动降级本地规则（不 5000）", "AI_API_KEY=sk-invalid + 不可达 base",
               "code=0, degraded=true, source=local, degraded_reason 非空, candidates≥1",
               f"code={resp.get('code')} degraded={d.get('degraded')} source={d.get('source')} reason={d.get('degraded_reason')} cands={len(d.get('candidates') or [])}", ok)
    else:
        ok = resp.get("code") == 0 and d.get("degraded") is False and d.get("source") == "local"
        record("AI-T14", "降级/来源", "无 Key 模式：source=local 且 degraded=false", "无 AI_API_KEY",
               "code=0, degraded=false, source=local",
               f"code={resp.get('code')} degraded={d.get('degraded')} source={d.get('source')} reason={d.get('degraded_reason')}", ok)

    # ---------------------------------------------------------------- AI-03 推荐
    st, resp = api("POST", "/api/ai/recommend", {"date": TODAY.isoformat(), "people": 2, "period": "下午"}, stu)
    d = resp.get("data") or {}
    recs = d.get("recommendations") or []
    ok = resp.get("code") == 0 and d.get("need_confirm") is True and len(recs) >= 1 \
        and all(r.get("reasons") and (r.get("capacity") or 0) >= 2 and r.get("slot_start_time", "") >= "13:00:00" for r in recs) \
        and all(r.get("score") is not None for r in recs)
    record("AI-T15", "智能推荐", "推荐：今天下午 2 人，返回排序+理由", '{"date":今天,"people":2,"period":"下午"}',
           "recommendations≥1，每条含 reasons/capacity≥2/下午时段/score，need_confirm=true",
           f"code={resp.get('code')} recs={len(recs)} first={(recs[0].get('room_name'), recs[0].get('slot_start_time'), recs[0].get('score'), recs[0].get('reasons')) if recs else None}", ok)

    st, resp = api("POST", "/api/ai/recommend", {"date": TODAY.isoformat(), "people": 999}, stu)
    d = resp.get("data") or {}
    recs = d.get("recommendations") or []
    ok = resp.get("code") == 0 and recs == [] and bool(d.get("warnings"))
    record("AI-T16", "智能推荐", "人数 999 超容量 → 空推荐 + 警告", '{"date":今天,"people":999}',
           "code=0, recommendations=[], warnings 非空",
           f"code={resp.get('code')} recs={len(recs)} warnings={str(d.get('warnings'))[:70]}", ok)

    st, resp = api("POST", "/api/ai/recommend", {"date": DAY_AFTER.isoformat(), "people": 1}, stu)
    record("AI-T17", "智能推荐", "非法日期（后天）→ 1004", '{"date":后天,"people":1}', "code=1004",
           f"HTTP {st} code={resp.get('code')} msg={resp.get('msg')}", resp.get("code") == 1004)
    st, resp = api("POST", "/api/ai/recommend", {"date": TODAY.isoformat(), "people": 0}, stu)
    record("AI-T18", "智能推荐", "people=0 → 1001 参数校验", '{"date":今天,"people":0}', "code=1001",
           f"code={resp.get('code')} msg={resp.get('msg')}", resp.get("code") == 1001)
    st, resp = api("POST", "/api/ai/recommend", {"date": TODAY.isoformat(), "people": 1})
    record("AI-T19", "权限", "未登录推荐 → 401/1002", "无 token", "HTTP 401, code=1002",
           f"HTTP {st} code={resp.get('code')}", st == 401 and resp.get("code") == 1002)

    # ---------------------------------------------------------------- AI-04 冲突替代
    target = free_target(stu)
    room, dstr, slot = target if target else (2, TOMORROW.isoformat(), 8)
    st, resp = api("POST", "/api/reservations", {"room_id": room, "slot_date": dstr, "slot_id": slot}, stu)
    occupied_id = (resp.get("data") or {}).get("id")
    st, resp = api("POST", "/api/ai/alternatives", {"room_id": room, "slot_date": dstr, "slot_id": slot}, stu2)
    d = resp.get("data") or {}
    conf = d.get("conflict") or {}
    alts = (d.get("same_room_other_slots") or []) + (d.get("other_rooms_same_slot") or []) + (d.get("other_rooms_other_slots") or [])
    ok = resp.get("code") == 0 and conf.get("reason") == "SLOT_OCCUPIED" and bool(conf.get("reason_text")) and len(alts) >= 1 \
        and all(a.get("slot_id") != slot or a.get("room_id") != room for a in alts)
    record("AI-T20", "冲突替代", "冲突时段 → 返回冲突原因 + 替代列表", f"room={room},date={dstr},slot={slot}（先由 student01 占用）",
           "conflict.reason=SLOT_OCCUPIED；替代列表≥1，且不含冲突格本身",
           f"code={resp.get('code')} reason={conf.get('reason')} text={conf.get('reason_text')} same_room={len(d.get('same_room_other_slots') or [])} other_same={len(d.get('other_rooms_same_slot') or [])} other_other={len(d.get('other_rooms_other_slots') or [])} summary={str(d.get('summary'))[:40]}", ok)

    # 空闲格调用 → NONE
    free2 = free_target(stu2, exclude=(room, dstr, slot))
    if free2:
        st, resp = api("POST", "/api/ai/alternatives", {"room_id": free2[0], "slot_date": free2[1], "slot_id": free2[2]}, stu2)
        d = resp.get("data") or {}
        ok = resp.get("code") == 0 and (d.get("conflict") or {}).get("reason") == "NONE" and bool(d.get("warnings"))
        record("AI-T21", "冲突替代", "空闲格调用 → reason=NONE 并提示可直接预约", f"room={free2[0]},date={free2[1]},slot={free2[2]}",
               "conflict.reason=NONE，warnings 提示可预约",
               f"code={resp.get('code')} reason={(d.get('conflict') or {}).get('reason')} warnings={str(d.get('warnings'))[:60]}", ok)
    else:
        record("AI-T21", "冲突替代", "空闲格调用 → reason=NONE", "-", "-", "无空闲格（跳过）", True)

    st, resp = api("POST", "/api/ai/alternatives", {"room_id": 99999, "slot_date": dstr, "slot_id": 1}, stu2)
    d = resp.get("data") or {}
    ok = (resp.get("code") == 1004) or (resp.get("code") == 0 and (d.get("conflict") or {}).get("reason") in ("ROOM_UNAVAILABLE", "SLOT_NOT_FOUND"))
    record("AI-T22", "冲突替代", "不存在场地 → 明确冲突原因", '{"room_id":99999}', "1004 或 conflict.reason=ROOM_UNAVAILABLE",
           f"code={resp.get('code')} reason={(d.get('conflict') or {}).get('reason')} msg={resp.get('msg')}", ok)
    st, resp = api("POST", "/api/ai/alternatives", {"room_id": room, "slot_date": dstr, "slot_id": slot})
    record("AI-T23", "权限", "未登录替代 → 401/1002", "无 token", "HTTP 401, code=1002",
           f"HTTP {st} code={resp.get('code')}", st == 401 and resp.get("code") == 1002)

    # 清理本次创建的预约
    cleanup_artifacts()

    # ---------------------------------------------------------------- AI-05 规则问答
    qa_cases = [
        ("预约可以提前多久？", ["24", "今天", "明天"]),
        ("取消预约后，时段会释放吗？", ["释放", "NULL", "重新"]),
        ("管理员审批后状态怎么变？", ["APPROVED", "通过", "待审批"]),
        ("学生可以审批预约吗？", ["不可以", "管理员", "403"]),
        ("同一时段会被重复预约吗？", ["唯一", "不会", "重复"]),
        ("登录多久会过期？", ["2 小时", "两小时", "过期"]),
        ("矩阵里能看到别人的姓名和学号吗？", ["不会", "不返回", "隐私"]),
        ("每天有哪些时段？", ["08:00", "13:00", "时段"]),
        ("怎么新增场地？", ["管理员", "场地管理", "新增"]),
        ("演示账号的密码是什么？", ["123456", "演示", "口令"]),
    ]
    qa_pass = 0
    qa_detail = []
    for i, (q, keys) in enumerate(qa_cases, start=1):
        st, resp = api("POST", "/api/ai/qa", {"question": q})
        d = resp.get("data") or {}
        ans = d.get("answer") or ""
        ok = resp.get("code") == 0 and bool(ans) and d.get("source") in ("local", "llm") \
            and len(d.get("matched") or []) >= 1 and any(k in ans for k in keys)
        if MODE == "degrade" and i in (1, 2):
            ok = resp.get("code") == 0 and bool(ans) and d.get("source") == "local" and d.get("degraded") is True \
                and bool(d.get("degraded_reason"))
        if ok:
            qa_pass += 1
        qa_detail.append((q, ok, resp.get("code"), d.get("source"), d.get("degraded"), str(d.get("matched"))[:60], ans[:60]))
        record(f"AI-T{24 + i:02d}", "规则问答", f"问答：{q}", q,
               "根据 FAQ 命中并给出答案+出处；降级模式下自动回退本地",
               f"code={resp.get('code')} source={d.get('source')} degraded={d.get('degraded')} matched={len(d.get('matched') or [])} ans={ans[:40]}", ok)
    # 未知问题
    st, resp = api("POST", "/api/ai/qa", {"question": "火星上有没有自习室？"})
    d = resp.get("data") or {}
    ok = resp.get("code") == 0 and bool(d.get("answer")) and len(d.get("suggestions") or []) >= 1
    record("AI-T35", "规则问答", "无关问题 → 未匹配提示 + 推荐问题", "火星上有没有自习室？",
           "code=0，answer 说明未找到，suggestions≥1",
           f"code={resp.get('code')} matched={len(d.get('matched') or [])} suggestions={len(d.get('suggestions') or [])} ans={str(d.get('answer'))[:40]}", ok)
    # 问答校验与安全
    st, resp = api("POST", "/api/ai/qa", {"question": ""})
    record("AI-T36", "规则问答", "空问题 → 1001", '{"question":""}', "code=1001", f"code={resp.get('code')} msg={resp.get('msg')}", resp.get("code") == 1001)
    st, resp = api("POST", "/api/ai/qa", {"question": "'; DROP TABLE t_user; --"})
    st2, _ = api("GET", "/api/rooms")
    record("AI-T37", "安全", "问答含 SQL 注入串：正常响应、数据表完好", "'; DROP TABLE t_user; --",
           "code ∈ {0,1001,1004}，/api/rooms 仍 200", f"code={resp.get('code')} rooms HTTP {st2}",
           resp.get("code") in (0, 1001, 1004) and st2 == 200)

    # ---------------------------------------------------------------- AI-06 高峰
    st, resp = api("GET", f"/api/ai/peak?date={TODAY.isoformat()}")
    d = resp.get("data") or {}
    slots = d.get("slots") or []
    ok = resp.get("code") == 0 and len(slots) == 8 and d.get("sample_size") is not None \
        and "样本" in (d.get("disclaimer") or "") and all(x.get("label") in ("空闲", "较忙", "紧张") and x.get("rooms") == 5 for x in slots)
    record("AI-T38", "高峰提醒", "高峰统计：今天 8 时段 + 占用率 + 标签 + 样本声明", f"GET /api/ai/peak?date={TODAY}",
           "code=0；slots=8；label ∈ {空闲,较忙,紧张}；disclaimer 含样本说明；sample_size 非空",
           f"code={resp.get('code')} slots={len(slots)} sample={d.get('sample_size')} labels={[x.get('label') for x in slots]} rate={[x.get('rate') for x in slots]} tips={len(d.get('tips') or [])}", ok)
    st, resp = api("GET", "/api/ai/peak")
    d = resp.get("data") or {}
    record("AI-T39", "高峰提醒", "不传日期默认今天", "GET /api/ai/peak", "code=0，date=今天",
           f"code={resp.get('code')} date={d.get('date')}", resp.get("code") == 0 and d.get("date") == TODAY.isoformat())
    st, resp = api("GET", f"/api/ai/peak?date={DAY_AFTER.isoformat()}")
    record("AI-T40", "高峰提醒", "非法日期（后天）→ 1004", f"date={DAY_AFTER}", "code=1004",
           f"HTTP {st} code={resp.get('code')} msg={resp.get('msg')}", resp.get("code") == 1004)
    st, resp = api("GET", "/api/ai/peak?date=not-a-date")
    record("AI-T41", "高峰提醒", "非法日期格式 → 1001", "date=not-a-date", "code=1001",
           f"code={resp.get('code')} msg={resp.get('msg')}", resp.get("code") == 1001)

    # ---------------------------------------------------------------- 汇总
    passed = sum(1 for r in results if r["status"] == "通过")
    failed = [r for r in results if r["status"] != "通过"]
    summary = {"generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "base": BASE, "mode": MODE,
               "total": len(results), "passed": passed, "failed": len(failed),
               "pass_rate": round(passed / len(results) * 100, 1) if results else 0,
               "qa_passed": qa_pass, "qa_total": len(qa_cases),
               "failures": failed}
    os.makedirs(OUT_DIR, exist_ok=True)
    json.dump({"summary": summary, "cases": results}, open(OUT_JSON, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    lines = [f"# AI 智能功能测试结果（mode={MODE}）", "",
             f"> 时间：{summary['generated_at']} ｜ 服务：{BASE} ｜ 结果：{passed}/{len(results)} 通过（{summary['pass_rate']}%）；规则问答 {qa_pass}/{len(qa_cases)}", "",
             "| 编号 | 功能 | 用例 | 输入 | 预期 | 实际 | 状态 |", "| --- | --- | --- | --- | --- | --- | --- |"]
    for r in results:
        lines.append("| " + " | ".join(str(r[k]).replace("|", "\\|").replace("\n", " ")[:150] for k in
                                        ("id", "feature", "name", "input", "expected", "actual", "status")) + " |")
    open(OUT_MD, "w", encoding="utf-8").write("\n".join(lines))

    print("=" * 80)
    print(f"总计 {len(results)} 条：通过 {passed}，失败 {len(failed)}，通过率 {summary['pass_rate']}%")
    for f in failed:
        print("  FAIL:", f["id"], f["name"], "->", str(f["actual"])[:160])
    print("输出：", OUT_JSON)
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
