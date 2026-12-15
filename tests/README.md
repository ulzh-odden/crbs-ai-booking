# AI 智能功能测试说明（tests/）

> 适用：`比赛版-AI原生代码创意编程`。测试对象：`/api/ai/*` 6 个接口 + 降级 + 安全/权限；**不含密钥**（数据库口令从环境变量或工程根 `.env` 读取，不写死）。

## 1. 本地规则模式（默认，无 API Key）

前置：后端已在 8080 启动（`start-local` 的 MySQL 模式，或 `start-demo` 的 H2 模式；两者 AI 逻辑相同）。

```powershell
# 可选：测试清理需要 DB 口令时，用环境变量提供（不提供则跳过清理，不影响断言）
$env:DB_PASSWORD = "<你的本地 MySQL root 口令>"
.\.venvs\ds\Scripts\python.exe 比赛版-AI原生代码创意编程\tests\ai_test.py
```

输出：`tests/ai_test_result.json`、`tests/ai_test_result.md`（40 条用例：AI-T01~AI-T41 中的 40 个实际记录，问答 10 条合并计）。  
断言要点：无 Key 时 `status.mode=local`、`source=local`、`degraded=false`；解析结果需 `need_confirm=true` 且不自动提交；候选/替代/推荐/高峰只来自真实库数据；未登录 401、越权按既有规则、注入串不影响表。

## 2. 降级模式（错误 Key / 不可达 base）

用错误 Key 启动另一个后端（不占 8080；H2 demo 模式最低成本）：

```powershell
# 1) 清掉 demo data（本机沙箱下 H2 重开只读问题；正常环境可省略）
Remove-Item -Recurse -Force 比赛版-AI原生代码创意编程\data -ErrorAction SilentlyContinue
# 2) 用“错误的 Key + 不可达 base”启动 demo（8091 端口）
$env:SPRING_PROFILES_ACTIVE = "demo"
$env:AI_API_KEY = "sk-invalid-demo-key"
$env:AI_API_BASE = "http://127.0.0.1:9/v1"
$env:AI_TIMEOUT_MS = "500"
$env:PORT = "8091"
java -jar 比赛版-AI原生代码创意编程\booking-backend\target\booking-backend-1.0.0.jar
# 3) 另开终端跑降级用例
$env:AI_TEST_BASE = "http://localhost:8091"
$env:AI_TEST_MODE = "degrade"
.\.venvs\ds\Scripts\python.exe 比赛版-AI原生代码创意编程\tests\ai_test.py
```

预期：`status` 为 `mode=llm` 但 `parse/qa` 响应 `degraded=true`、`source=local`、`degraded_reason` 非空、HTTP 200/code=0；**无 5000、无异常栈**；预约等原有功能不受影响。

> 说明：降级模式完整跑 40 条会包含需要预约写入/清理的用例；若没有配置 DB 口令（H2 同源无法直接 mysql 清理），建议只观察 parse/qa 的降级判定，或用 H2 重启重置数据。

## 3. 结果文件

| 文件 | 说明 |
| --- | --- |
| `tests/ai_test_result.json` | 结构化结果（summary + 每条用例 input/expected/actual/status） |
| `tests/ai_test_result.md` | 上述结果的 Markdown 表（可直接贴入《测试与验证报告》/截图） |

## 4. 与原有回归的关系

- 原有接口回归：`实验十三-核心功能编码与联调/scripts/api_test.py`（52 条）、`比赛版…/booking-backend/scripts/smoke_test.py`（64 条）；
- 页面回归：`booking-frontend/scripts/verify.mjs`（98 项，jsdom）；AI 页面：`booking-frontend/scripts/verify-ai.mjs`（73 项）；
- H2 demo 专项：`deploy/demo_verify.py`（76 项）。

## 5. 浏览器 Origin / CORS 回归（`cors_origin_test.py`，7 项）

用于验证“浏览器经云端反代访问”时带 `Origin` 头的请求不会被 Spring CORS 误判为非法跨域（曾导致登录 403 `Invalid CORS request`）：

```powershell
.\.venvs\ds\Scripts\python.exe 比赛版-AI原生代码创意编程\tests\cors_origin_test.py
# 对公网实例：
$env:AI_TEST_BASE = "https://crbs-demo-production-73362ff8.up.railway.app"; .\.venvs\ds\Scripts\python.exe 比赛版-AI原生代码创意编程\tests\cors_origin_test.py
```
结果：`tests/cors_origin_result.json` / `.md`。
