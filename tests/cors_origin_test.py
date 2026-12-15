# -*- coding: utf-8 -*-
"""
浏览器 Origin 头回归测试（修复：反向代理下同源 POST 被 Spring CORS 判为跨域 → 403 "Invalid CORS request"）

背景：本地直接访问 http://localhost:8080 时 Origin 与请求 host 一致，Spring 视为同源不校验；
但经 Railway / cloudflared 反代后，请求内部地址为 http://localhost:8080，浏览器仍会带
Origin: https://公网域名，Spring 判定为跨域并校验白名单 → 旧白名单只有 localhost:8081/5500，
于是登录/解析/问答等所有 POST 返回纯文本 403，前端显示“服务返回格式异常（HTTP 403）”。
修复：WebMvcConfig 使用 allowedOriginPatterns("*")（Bearer 认证，无 Cookie）。

用法（默认 localhost:8080）：
  .venvs\\ds\\Scripts\\python.exe 比赛版-AI原生代码创意编程\\tests\\cors_origin_test.py
  set AI_TEST_BASE=https://crbs-demo-production-73362ff8.up.railway.app
  .venvs\\ds\\Scripts\\python.exe ...\\tests\\cors_origin_test.py
"""
import json
import os
import sys
import urllib.error
import urllib.request
from urllib.parse import urlparse

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.environ.get("AI_TEST_BASE", "http://localhost:8080").rstrip("/")
ORIGIN = f"{urlparse(BASE).scheme}://{urlparse(BASE).netloc}"
OUT_DIR = os.path.join(ROOT, "tests")
results = []


def raw_call(method, path, body=None, token=None, origin=None, extra_headers=None, timeout=30):
    data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
    h = {"Accept": "application/json",
         "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120 Safari/537.36"}
    if data is not None:
        h["Content-Type"] = "application/json; charset=UTF-8"
    if token:
        h["Authorization"] = "Bearer " + token
    if origin:
        h["Origin"] = origin
    if extra_headers:
        h.update(extra_headers)
    req = urllib.request.Request(BASE + path, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, {k.lower(): v for k, v in r.headers.items()}, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in e.headers.items()}, e.read().decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001
        return -1, {}, str(e)


def check(cid, name, method, path, body=None, token=None, origin=None, expect_ok=True, extra_headers=None):
    st, hd, raw = raw_call(method, path, body, token, origin, extra_headers)
    payload = None
    try:
        payload = json.loads(raw)
    except Exception:  # noqa: BLE001
        payload = None
    is_json = isinstance(payload, dict) and isinstance(payload.get("code"), int)
    ok = (st == 200 and is_json and payload.get("code") == 0) if expect_ok else (not (st == 403 and "Invalid CORS" in raw))
    if not expect_ok:
        ok = is_json and st in (200, 400, 401, 403, 404, 405, 409, 422)
    detail = f"HTTP {st} | is_json={is_json} | code={payload.get('code') if isinstance(payload, dict) else None} | ACAO={hd.get('access-control-allow-origin')} | body={raw[:70]}"
    results.append({"id": cid, "name": name, "origin": origin, "ok": ok, "detail": detail})
    print(("[PASS] " if ok else "[FAIL] ") + f"{cid} {name} | {detail}")
    return payload


def main():
    print(f"CORS/Origin 回归测试  base={BASE}  origin={ORIGIN}")
    # 1) 同源（经反代）Origin 登录 —— 修复前返回 403 text/plain "Invalid CORS request"
    p = check("CORS-01", "登录 POST 携带同源 Origin（浏览器真实行为）", "POST", "/api/auth/login",
              {"username": "student01", "password": "123456"}, origin=ORIGIN)
    token = (p or {}).get("data", {}).get("token") if isinstance(p, dict) else None
    # 2) 任意第三方 Origin 登录（allowedOriginPatterns=*；无 Cookie 认证，安全）
    check("CORS-02", "登录 POST 携带第三方 Origin", "POST", "/api/auth/login",
          {"username": "admin", "password": "123456"}, origin="https://example.com")
    # 3) 带 Origin 的受保护 GET
    check("CORS-03", "受保护 GET /api/auth/me 带同源 Origin", "GET", "/api/auth/me", token=token, origin=ORIGIN)
    # 4) 带 Origin 的匿名 POST（问答）
    check("CORS-04", "匿名 POST /api/ai/qa 带同源 Origin", "POST", "/api/ai/qa",
          {"question": "预约可以提前多久？"}, origin=ORIGIN)
    # 5) 带 Origin + token 的 POST（自然语言解析）
    check("CORS-05", "POST /api/ai/parse-reservation 带 Origin+token", "POST", "/api/ai/parse-reservation",
          {"text": "帮我约明天下午的自习室，2个人"}, token=token, origin=ORIGIN)
    # 6) 跨域预检（本地 8081 开发形态）
    st, hd, raw = raw_call("OPTIONS", "/api/reservations", origin="http://localhost:8081",
                           extra_headers={"Access-Control-Request-Method": "POST",
                                          "Access-Control-Request-Headers": "authorization,content-type"})
    ok = st in (200, 204) and (hd.get("access-control-allow-origin") in ("*", "http://localhost:8081"))
    results.append({"id": "CORS-06", "name": "本地 8081 跨域预检 OPTIONS", "origin": "http://localhost:8081",
                    "ok": ok, "detail": f"HTTP {st} | ACAO={hd.get('access-control-allow-origin')} | ACAM={hd.get('access-control-allow-methods')}"})
    print(("[PASS] " if ok else "[FAIL] ") + f"CORS-06 本地 8081 跨域预检 OPTIONS | HTTP {st} | ACAO={hd.get('access-control-allow-origin')}")
    # 7) 带 Origin 的未登录受保护请求：应为 401+JSON（而不是 CORS 403 文本）
    st, hd, raw = raw_call("GET", "/api/auth/me", origin=ORIGIN)
    try:
        payload = json.loads(raw)
        ok = st == 401 and payload.get("code") == 1002
    except Exception:  # noqa: BLE001
        payload, ok = None, False
    results.append({"id": "CORS-07", "name": "未登录受保护请求（带 Origin）应 401+JSON 1002", "origin": ORIGIN, "ok": ok,
                    "detail": f"HTTP {st} | body={raw[:70]}"})
    print(("[PASS] " if ok else "[FAIL] ") + f"CORS-07 未登录受保护请求（带 Origin）| HTTP {st} | {raw[:60]}")

    passed = sum(1 for r in results if r["ok"])
    summary = {"base": BASE, "origin": ORIGIN, "total": len(results), "passed": passed,
               "failed": len(results) - passed}
    json.dump({"summary": summary, "cases": results}, open(os.path.join(OUT_DIR, "cors_origin_result.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    with open(os.path.join(OUT_DIR, "cors_origin_result.md"), "w", encoding="utf-8") as f:
        f.write(f"# 浏览器 Origin / CORS 回归测试（base={BASE}）\n\n")
        f.write(f"> 结果：{passed}/{len(results)} 通过\n\n| 编号 | 用例 | Origin | 结果 | 详情 |\n| --- | --- | --- | --- | --- |\n")
        for r in results:
            f.write(f"| {r['id']} | {r['name']} | {r['origin']} | {'通过' if r['ok'] else '失败'} | {r['detail'][:150]} |\n")
    print(f"总计 {len(results)} 项，通过 {passed}，失败 {len(results) - passed}")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
