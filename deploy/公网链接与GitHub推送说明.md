# 当前公网演示链接 & GitHub 推送说明（2026-12-15 19:20）

## 一、现在就能用的公网链接（临时，已可用）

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
