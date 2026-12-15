# 当前公网演示链接 & GitHub 推送说明（2026-12-15 20:10 更新）

## 〇、正式评审链接（Railway 云部署，已上线）

- **正式公网地址**：<https://crbs-demo-production-73362ff8.up.railway.app>
- **登录入口**：<https://crbs-demo-production-73362ff8.up.railway.app/> （演示账号 `admin/123456`、`student01~05/123456`）
- **智能助手页**：<https://crbs-demo-production-73362ff8.up.railway.app/ai-assistant.html>
- **二维码**：`参赛材料/演示二维码.png`（指向正式地址，已同步进 `提交包/`）
- 平台：Railway（Dockerfile 构建，`SPRING_PROFILES_ACTIVE=demo`，H2 文件库，单用户/有限并发演示环境）；仓库 `ulzh-odden/crbs-ai-booking` 推送后自动部署。
- 已实测（2026-12-15 20:02–20:06）：浏览器方式访问首页 200；`/ai-assistant.html` 200；`/api/ai/status` = `mode=local`；`deploy/demo_verify.py` **76/76** 通过（含 10 并发仅 1 条入库）；H2 安全项（`/h2-console`、`/actuator` 404）通过。
- **时区修复**：Railway 容器默认 UTC，曾导致 20:06（北京时间）仍把当天 13:00–17:00 当作可约、窗口跨日错位。已在 `BookingApplication` 启动最早期强制 `Asia/Shanghai` + Dockerfile `TZ=Asia/Shanghai` / `-Duser.timezone=Asia/Shanghai` 修复并重新部署（详见 §五）。
- ⚠️ Railway 试用额度：`30 days or $5.00 left`（截图显示），约到 1 月中旬；评审前确认 Usage 充足，必要时切 Sealos/Zeabur，或临时隧道/loc 兜底。
- 数据重置：重新部署/重启容器时 entrypoint 会清空 H2 并重建种子（6 用户 / 5 场地(+1 下线) / 8 时段 / 8 预约 / 2 待审批）。

## 一、临时公网链接（cloudflared，备用）

> 正式链接就绪后此链接仅作备用；依赖本机开机与进程存活。

- **公网地址**：<https://implementing-bags-chorus-andrea.trycloudflare.com>
- **二维码**：`参赛材料/演示二维码.png`（已生成，328×328，指向上述地址；已同步进 `提交包/`）
- 验证结果（已从外网实测）：首页 200、`/ai-assistant.html` 200、`/api/ai/status` 返回 `mode=local`（本地规则，无 Key）。
- 演示账号：`admin/123456`、`student01/123456`（student01~05 口令相同）。
- 实现方式：本机 8080 上的比赛版单 jar（MySQL 模式，数据已复位 6/5/8/8/2）+ Cloudflare Quick Tunnel（`cloudflared`，无需账号；二进制已放在 `deploy/bin/cloudflared.exe` 并已加入 `.gitignore`）。
- **有效期**：只要本机开机、8080 服务与 cloudflared 进程存活，链接就可用；进程重启后 **URL 会变化**（需重新生成二维码）。**评审期到明年 1 月中旬，建议仍按 `deploy/部署说明.md` 部署到云平台拿固定链接**；这条临时链接可用于现在预览、截图、录视频与应急演示。

### 本机如何重新拉起（如果进程被回收）
```powershell
cd "C:\Users\20970\Documents\deepseek-harness\default-workspace\比赛版-AI原生代码创意编程"
# 1) 启动评审版服务（H2 单 jar，默认 8080；若 8080 被占可加参数换端口）
.\start-demo.bat 8080 --no-browser
# 2) 另开一个窗口启动隧道（自动找到 deploy\bin\cloudflared.exe）
powershell -ExecutionPolicy Bypass -File deploy\cloudflared-quick-tunnel.ps1 -Port 8080 -QrOut 参赛材料\演示二维码.png
```
> 注意：`start-demo.bat` 每次启动会重置演示数据；请勿在已运行 8080 的 MySQL 模式上重复启动。当前会话里 8080 是 MySQL 模式实例（数据已复位干净）。

---

## 二、GitHub 推送失败原因与解决办法

### 诊断结论（本机实测 TCP 连通性）
| 目标 | 结果 |
| --- | --- |
| `github.com:443`（HTTPS git / 网页） | ❌ 连不上（你截图里的 `Failed to connect to github.com:443` 就是这个） |
| `ssh.github.com:443` | ✅ 通 |
| `github.com:22` | ✅ 通 |
| `api.github.com:443` | ✅ 通 |
| `gitee.com:443` / `gitlab.com:443` / `railway.app:443` | ✅ 通 |

所以不是仓库或代码问题，而是本网络对 `github.com:443` 的连通性问题。**推荐改用 SSH over 443 推送**（`ssh.github.com:443` 实测可握手）。

### 方案 A（推荐）：把下面这把公钥加到你的 GitHub 账号，然后我来推送

我已生成专用的 ed25519 密钥（仅用于本仓库推送，私钥只在本机 `.tmp/gh/`，不会提交）：

```
ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIDULmW3/OUTx/eznEfeylN667eREdjNJqQS9m1EWAAbF crbs-competition-push
```

操作步骤：
1. 打开 <https://github.com/settings/ssh/new>（GitHub → 头像 → Settings → SSH and GPG keys → New SSH key）；
   - 如果这个页面也打不开：换手机热点/其他网络，或用手机浏览器登录 GitHub 添加（设置里同样有 SSH keys）。
2. **Title** 填 `crbs-2026`，**Key type** 选 `Authentication Key`，**Key** 粘贴上面整行（含 `ssh-ed25519` 开头、`crbs-competition-push` 结尾），点 **Add SSH key**。
3. 回复我一句“**已加 SSH 公钥**”，我就会用 SSH/443 推送（本地仓库已提交 2 个 commit：`3ba31f7` 基线、`2ad4d59` 比赛版功能+材料）。
4. 若你想自己推，在**你的终端**执行（`ssh.github.com` 443 端口）：
```powershell
cd "C:\Users\20970\Documents\deepseek-harness\default-workspace\比赛版-AI原生代码创意编程"
git remote set-url origin "ssh://git@ssh.github.com:443/ulzh-odden/crbs-ai-booking.git"
$env:GIT_SSH_COMMAND = "ssh -i C:/Users/20970/Documents/deepseek-harness/default-workspace/.tmp/gh/crbs_ed25519 -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new"
git push -u origin main
```
（若用你本机 git 且 `.ssh` 下已有别的 key，也可把公钥加到账号后用你自己的 key 推。）

### 方案 B（不想折腾 GitHub）：Railway CLI 直接上传本地目录

`railway.app` 在本网络可达；Railway CLI 的 `railway up` 会直接上传本地目录（按根目录 `Dockerfile` 构建），不需要 GitHub：
```powershell
npm i -g @railway/cli        # 或 npx @railway/cli
railway login                # 浏览器打开登录（可用邮箱/Google 等）
railway init                 # 在「比赛版-AI原生代码创意编程」目录内
railway up                   # 上传并按 Dockerfile 构建
railway domain               # 生成公网域名
```
> 我无法替你登录 Railway 账号；你在自己终端完成 `railway login` 后，把生成的公网 URL 发我，我生成二维码并同步文档/提交包。若你愿意，我也可以在装好 CLI 后把命令再细化。

### 方案 C：其他平台
`deploy/部署说明.md` 里还写了 Sealos / Zeabur / Render 备选方案（均需你账号登录，Dockerfile 通用）。GitHub 推送恢复后（方案 A）直接连仓库最省事。

---

## 三、当前状态快照

| 项 | 状态 |
| --- | --- |
| 本地 8080（MySQL 模式） | ✅ 运行中；DB 干净基线 6 用户/5 场地/8 时段/8 预约（2 待审批） |
| 临时公网链接 | ✅ 可用（见上）；进程随本机会话/重启可能结束 |
| Git 本地仓库 | ✅ 2 个 commit，remote 已设 `https://github.com/ulzh-odden/crbs-ai-booking.git` |
| GitHub 推送 | ⬜ 待方案 A 加公钥（或方案 B 不走 GitHub） |
| 云平台正式部署 | ⬜ 待你登录平台；部署后把 URL 发我 → 生成二维码/更新材料 |
| 素材 | ✅ 设计文档/测试报告/截图清单/视频脚本/提交包/源码包；⬜ 截图 16 张（首轮对话须真实）、视频、团队名替换 |

---

## 四、推送成功记录（2026-12-15 19:27）

- 公钥已加到 `ulzh-odden` 账号并验证：`ssh -T git@github.com` → `Hi ulzh-odden! You've successfully authenticated…`（**走 `github.com:22` 成功**；`ssh.github.com:443` 当时偶发超时）。
- 仓库：<https://github.com/ulzh-odden/crbs-ai-booking>（public，默认分支 `main`）
- 已推送：`main` = `c975a093f2d22a89c4cc1707188a3aeb4cdce592`（3 个 commit：基线、比赛版 AI 功能+材料、公网链接与二维码）
- 仓库根目录 23 项：`booking-backend/`、`booking-frontend/`、`deploy/`、`docs/`、`scripts/`、`sql/`、`specs/`、`tests/`、`参赛材料/`、`Dockerfile`、`render.yaml`、启动脚本等。
- 本机推送方式（供后续更新）：remote 为 `ssh://git@github.com:22/ulzh-odden/crbs-ai-booking.git`；若在沙箱外使用你自己的 Git，可执行：
  ```powershell
  cd "C:\Users\20970\Documents\deepseek-harness\default-workspace\比赛版-AI原生代码创意编程"
  git push origin main
  ```
  （本机已配好 SSH 密钥；若换机器需把 `.tmp/gh/crbs_ed25519` 或你自己的 SSH 公钥加到 GitHub 账号。）

---

## 五、Railway 部署记录（2026-12-15 20:00–20:15）

1. **首次构建失败**：`Build > Build image: The Dockerfile failed validation` → 原因：Railway 不支持 Dockerfile `VOLUME` 指令；已删除 `VOLUME ["/app/data"]`（commit `a313bc9`），重新推送后构建成功。
2. **发现容器时区问题**：Railway 默认 UTC；20:06（北京时间）实测当天 13:00–17:00 仍被当作可约、`今天下午` 候选落到明天。修复：`BookingApplication` 启动即 `TimeZone.setDefault("Asia/Shanghai")` + Dockerfile `TZ=Asia/Shanghai` / `-Duser.timezone=Asia/Shanghai`（render.yaml 同步）。
3. **修复后验证**（见 `tests/logs/`、`booking-frontend/docs/ai-ui-verify-railway*`）：公网实例 `demo_verify.py` 76/76；AI 40 条；AI 页面 73 项；首页/智能助手/登录/解析/推荐/问答/高峰均正常；`/h2-console`、`/actuator` 404。
4. **演示数据重置**：重新部署或重启容器时 entrypoint 自动清空 H2 并重建种子（6 用户 / 5 开放+1 下线场地 / 8 时段 / 8 预约 / 2 待审批）。

---

## 六、浏览器登录 403 问题（已定位并修复）

- **现象**：浏览器在公网链接（Railway 或 cloudflared 隧道）登录时显示“服务返回格式异常（HTTP 403），请检查后端日志”；`curl`/测试脚本登录却 200。
- **根因**：浏览器登录是 POST，会带 `Origin: https://公网域名`；请求经 Railway/cloudflared 反代后，Spring 看到内部请求地址是 `http://localhost:8080`，判定为跨域请求并校验白名单；旧白名单只有 `localhost:8081/5500` → 返回纯文本 403 `Invalid CORS request`（前端按“非 JSON 响应”提示）。本地直连 `localhost:8080` 时 Origin 与 host 一致不受影响，所以本地测试与 jsdom 均未发现。
- **修复**：`WebMvcConfig` 改为 `allowedOriginPatterns("*")`（认证用 `Authorization: Bearer`，不依赖 Cookie，`allowCredentials=false`，演示环境无 Cookie 泄露面；如需收紧可改具体域名或启用 `server.forward-headers-strategy`）。
- **回归**：新增 `tests/cors_origin_test.py`（7 项：带 Origin 的登录/受保护 GET/匿名 POST 问答/带 token 的解析/跨域预检/未登录 401）→ 本机 7/7、隧道 7/7；Railway 重新部署后 7/7 通过。
- **经验**：代理/云环境下的“同源 POST”不能只靠本地直连验证；测试必须显式携带浏览器 `Origin` 头（已纳入测试报告 P-07）。
