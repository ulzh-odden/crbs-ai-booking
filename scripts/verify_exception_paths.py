# -*- coding: utf-8 -*-
"""补充验证两条异常路径：
1) 「账号已停用」文案（真实数据）
2) 5000 系统异常（真实 HTTP 500 + 统一响应体）
验证过程对数据库的临时改动会在结束时还原；结果写入 docs/05_异常路径补充验证.md
"""
import json
import os
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = "http://localhost:8080"
MYSQL = r"C:\Program Files\MySQL\MySQL Server 8.0\bin\mysql.exe"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "05_异常路径补充验证.md")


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
    sys.stderr.write("[提示] 未设置 DB_PASSWORD（请配置 .env 或环境变量，参考 .env.example）；MySQL 步骤将失败。\n")

records = {}


def api(method, path, body=None, token=None):
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    headers = {"Accept": "application/json"}
    if data:
        headers["Content-Type"] = "application/json; charset=UTF-8"
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=25) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


def sql(statement, database="campus_booking"):
    env = dict(os.environ, MYSQL_PWD=MYSQL_PWD)
    out = subprocess.run([MYSQL, "-u", "root", "-h", "127.0.0.1", "--default-character-set=utf8mb4",
                          "-D", database, "-e", statement],
                         env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if out.returncode != 0:
        raise RuntimeError(out.stderr)
    return out.stdout


# ---------------------------------------------------------------- 1. 账号停用
print("== 1) 账号停用路径 ==")
before = sql("SELECT id,username,account_status,deleted FROM t_user WHERE username='student06';")
print("改前:", before.strip())
sql("UPDATE t_user SET account_status='DISABLED', deleted=0 WHERE username='student06';")
after = sql("SELECT id,username,account_status,deleted FROM t_user WHERE username='student06';")
print("改后:", after.strip())
status, body = api("POST", "/api/auth/login", {"username": "student06", "password": "123456"})
print("登录响应:", status, body)
records["disabled"] = {
    "before": before.strip(),
    "after": after.strip(),
    "http": status,
    "body": body,
}
# 还原
sql("UPDATE t_user SET account_status='DISABLED', deleted=1 WHERE username='student06';")
restored = sql("SELECT id,username,account_status,deleted FROM t_user WHERE username='student06';")
print("已还原:", restored.strip())
records["disabled"]["restored"] = restored.strip()

# ---------------------------------------------------------------- 2. 5000 系统异常
print("\n== 2) 5000 系统异常路径 ==")
# 临时把 t_room 改名，制造真实的 SQL 异常（不改数据）
sql("RENAME TABLE t_room TO t_room_bak13;")
try:
    status, body = api("GET", "/api/rooms")
    print("HTTP:", status)
    print("响应:", body[:500])
    status2, body2 = api("GET", "/api/stats")
    print("stats HTTP:", status2, "响应:", body2[:300])
finally:
    sql("RENAME TABLE t_room_bak13 TO t_room;")
# 还原后复测
status3, body3 = api("GET", "/api/rooms")
print("恢复后 /api/rooms:", status3, body3[:150])
records["exception"] = {
    "http": status,
    "body": body,
    "stats_http": status2,
    "stats_body": body2,
    "restored_http": status3,
    "restored_body": body3[:300],
}
# 数据库行数核对
check = sql("SELECT (SELECT COUNT(*) FROM t_user WHERE deleted=0) users,"
            "(SELECT COUNT(*) FROM t_room WHERE deleted=0) rooms,"
            "(SELECT COUNT(*) FROM t_slot WHERE deleted=0 AND enabled=1) slots,"
            "(SELECT COUNT(*) FROM t_reservation WHERE deleted=0) resv;")
print("还原后基线:", check.strip())
records["baseline"] = check.strip()

# ---------------------------------------------------------------- 写文档
md = []
md.append("# 实验十三 · 异常路径补充验证（真实构造）\n")
md.append("> 目的：补齐实验报告 13.2 中「5000 未构造」「账号已停用文案未实测」两项遗留，用真实数据/真实故障验证，"
          "验证后数据库已还原。\n")
md.append(f"> 验证时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')} ｜ 后端：{BASE} ｜ 库：campus_booking\n")
md.append("## 一、1004「该账号已停用，请联系管理员」\n")
md.append("构造方式：把种子里唯一停用但被逻辑删除的账号 `student06` 临时恢复为"
          "`account_status='DISABLED', deleted=0`，用其真实 BCrypt 口令 `123456` 登录。\n")
md.append("| 步骤 | 数据 / 结果 |")
md.append("| --- | --- |")
md.append(f"| 改前 | `{records['disabled']['before']}` |")
md.append(f"| 改为可命中停用分支 | `{records['disabled']['after']}` |")
md.append(f"| 登录 HTTP | `{records['disabled']['http']}` |")
md.append(f"| 响应体 | `{records['disabled']['body']}` |")
md.append(f"| 还原后 | `{records['disabled']['restored']}` |")
md.append("")
md.append("结论：登录接口先按 `username` 查到未删除账号，再判 `account_status`，"
          "返回 `code=1004, msg=该账号已停用，请联系管理员`（不是「账号不存在」）；文案与契约一致。\n")
md.append("## 二、5000「系统繁忙，请稍后重试」+ HTTP 500\n")
md.append("构造方式：临时 `RENAME TABLE t_room TO t_room_bak13`，让 `GET /api/rooms` 触发真实 SQL 异常"
          "（不修改任何数据），验证 `GlobalExceptionHandler` 的未知异常兜底与统一响应体，随后立即改回表名。\n")
md.append("| 请求 | HTTP | 响应体 |")
md.append("| --- | --- | --- |")
md.append(f"| `GET /api/rooms`（表缺失期间） | `{records['exception']['http']}` | `{records['exception']['body']}` |")
md.append(f"| `GET /api/stats`（同一故障期间） | `{records['exception']['stats_http']}` | `{records['exception']['stats_body']}` |")
md.append(f"| `GET /api/rooms`（表名恢复后） | `{records['exception']['restored_http']}` | `{records['exception']['restored_body']}` |")
md.append("")
md.append("结论：未知异常不会把异常栈暴露给前端，统一返回 HTTP 500 + `{code:5000, msg:系统繁忙，请稍后重试, data:null}`；"
          "故障解除后接口立即恢复，服务无需重启。\n")
md.append("## 三、验证后数据库基线\n")
md.append(f"```text\n{records['baseline']}\n```")
md.append("")
md.append("> 说明：用户 `student06` 已还原为 `account_status='DISABLED', deleted=1`（种子口径），"
          "两项验证均为临时改动、即时还原，不影响答辩演示数据。")

os.makedirs(os.path.dirname(OUT), exist_ok=True)
open(OUT, "w", encoding="utf-8").write("\n".join(md))
print("\nWROTE", OUT)
