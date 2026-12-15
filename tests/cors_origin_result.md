# 浏览器 Origin / CORS 回归测试（base=https://implementing-bags-chorus-andrea.trycloudflare.com）

> 结果：7/7 通过

| 编号 | 用例 | Origin | 结果 | 详情 |
| --- | --- | --- | --- | --- |
| CORS-01 | 登录 POST 携带同源 Origin（浏览器真实行为） | https://implementing-bags-chorus-andrea.trycloudflare.com | 通过 | HTTP 200 | is_json=True | code=0 | ACAO=https://implementing-bags-chorus-andrea.trycloudflare.com | body={"code":0,"msg":"操作成功","data":{"token":"2.179 |
| CORS-02 | 登录 POST 携带第三方 Origin | https://example.com | 通过 | HTTP 200 | is_json=True | code=0 | ACAO=https://example.com | body={"code":0,"msg":"操作成功","data":{"token":"1.1797344811186.c1a377ce862668 |
| CORS-03 | 受保护 GET /api/auth/me 带同源 Origin | https://implementing-bags-chorus-andrea.trycloudflare.com | 通过 | HTTP 200 | is_json=True | code=0 | ACAO=https://implementing-bags-chorus-andrea.trycloudflare.com | body={"code":0,"msg":"操作成功","data":{"id":2,"userna |
| CORS-04 | 匿名 POST /api/ai/qa 带同源 Origin | https://implementing-bags-chorus-andrea.trycloudflare.com | 通过 | HTTP 200 | is_json=True | code=0 | ACAO=https://implementing-bags-chorus-andrea.trycloudflare.com | body={"code":0,"msg":"操作成功","data":{"answer":"预约只能 |
| CORS-05 | POST /api/ai/parse-reservation 带 Origin+token | https://implementing-bags-chorus-andrea.trycloudflare.com | 通过 | HTTP 200 | is_json=True | code=0 | ACAO=https://implementing-bags-chorus-andrea.trycloudflare.com | body={"code":0,"msg":"操作成功","data":{"text":"帮我约明天下 |
| CORS-06 | 本地 8081 跨域预检 OPTIONS | http://localhost:8081 | 通过 | HTTP 200 | ACAO=http://localhost:8081 | ACAM=None |
| CORS-07 | 未登录受保护请求（带 Origin）应 401+JSON 1002 | https://implementing-bags-chorus-andrea.trycloudflare.com | 通过 | HTTP 401 | body={"code":1002,"msg":"未登录或登录已失效，请重新登录","data":null} |
