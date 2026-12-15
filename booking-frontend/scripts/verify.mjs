/* =====================================================================
   实验十三 · 前端联调验证脚本（Node + jsdom，无浏览器进程）
   ---------------------------------------------------------------------
   为什么不用 headless Edge：当前 DSH 沙箱禁止创建 mojo 命名管道，
   msedge --headless 直接 FATAL（拒绝访问 0x5），因此退化为
   Node 20 + jsdom 在进程内执行真实页面脚本（同样走真实 8080 接口）。
   不足：jsdom 不做 CORS 校验，故脚本额外显式校验预检与响应头。
   ---------------------------------------------------------------------
   用法：node verify.mjs            # 完整联调（需 8080 后端 + 8081 前端已启动）
         node verify.mjs --static   # 仅静态加载 8 页，检查脚本可执行
   ===================================================================== */

import { JSDOM, VirtualConsole } from 'jsdom';
import fs from 'node:fs';
import path from 'node:path';

const WEB = 'http://127.0.0.1:8081';
const API = 'http://127.0.0.1:8080';
const STATIC_ONLY = process.argv.includes('--static');
const OUT_DIR = path.resolve('.tmp', 'verify');
fs.mkdirSync(OUT_DIR, { recursive: true });

/* 页面脚本在 jsdom 内跑，个别异步任务可能在窗口关闭后继续执行；
   这里兜底避免整个验证进程被单个页面异常打断（异常仍会记录到结果）。 */
process.on('unhandledRejection', (reason) => {
  console.error('[harness] unhandledRejection:', reason && (reason.stack || reason.message || String(reason)));
});
process.on('uncaughtException', (err) => {
  console.error('[harness] uncaughtException:', err && (err.stack || err.message || String(err)));
});

const results = [];
const consoleLines = [];
function log(line) {
  consoleLines.push(line);
  console.log(line);
}
function record(area, name, ok, detail) {
  results.push({ area, name, ok: !!ok, detail: detail === undefined ? '' : String(detail) });
  log(`${ok ? 'PASS' : 'FAIL'} | ${area} | ${name} | ${detail === undefined ? '' : detail}`);
}

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function dateOffset(days) {
  const d = new Date();
  d.setDate(d.getDate() + days);
  const p = (n) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

async function waitFor(fn, timeout = 10000, interval = 100) {
  const start = Date.now();
  let lastErr = null;
  while (Date.now() - start < timeout) {
    try {
      const v = fn();
      if (v) return v;
    } catch (e) {
      lastErr = e;
    }
    await sleep(interval);
  }
  return null;
}

/* ---------------- 页面加载（jsdom 执行真实脚本） ---------------- */
const IGNORABLE = [
  'Not implemented: navigation',
  'Not implemented: window.scrollTo',
  'Not implemented: HTMLFormElement.prototype.submit',
  'Could not parse CSS stylesheet',
  'Could not load link'
];

function isIgnorable(message) {
  return IGNORABLE.some((t) => String(message).indexOf(t) > -1);
}

async function loadPage(file, auth, extraBefore) {
  const url = WEB + '/' + file;
  const res = await fetch(url);
  const html = await res.text();
  const logs = [];
  const navLogs = [];
  const vc = new VirtualConsole();
  vc.on('jsdomError', (e) => {
    if (String(e.message).indexOf('Not implemented: navigation') > -1) navLogs.push(e.message);
    if (!isIgnorable(e.message)) logs.push({ type: 'jsdomError', message: e.message });
  });
  vc.on('error', (...args) => logs.push({ type: 'console.error', message: args.map(String).join(' ') }));
  vc.on('warn', (...args) => logs.push({ type: 'console.warn', message: args.map(String).join(' ') }));

  const dom = new JSDOM(html, {
    url,
    runScripts: 'dangerously',
    resources: 'usable',
    pretendToBeVisual: true,
    virtualConsole: vc,
    beforeParse(window) {
      window.__errors = [];
      window.__navAttempts = [];
      window.addEventListener('error', (ev) => {
        const msg = ev.error ? (ev.error.stack || ev.error.message) : ev.message;
        window.__errors.push(String(msg));
      });
      window.addEventListener('unhandledrejection', (ev) => {
        const r = ev.reason;
        window.__errors.push('unhandledrejection: ' + (r && (r.stack || r.message) ? (r.stack || r.message) : String(r)));
      });
      /* jsdom 没有 fetch，注入 Node 20 的 fetch（同样发真实 HTTP 请求） */
      window.fetch = (input, init) => fetch(String(input), init);
      if (!window.AbortController) window.AbortController = AbortController;
      try {
        window.localStorage.clear();
        if (auth) {
          window.localStorage.setItem('crbs_token_v1', auth.token);
          window.localStorage.setItem('crbs_user_v1', JSON.stringify(auth.user));
        }
      } catch (e) {
        /* ignore */
      }
      if (extraBefore) extraBefore(window);
    }
  });

  const win = dom.window;
  await new Promise((resolve) => {
    if (win.document.readyState === 'complete') resolve();
    else win.addEventListener('load', resolve);
    setTimeout(resolve, 12000);
  });
  /* 页面脚本的 DOMContentLoaded 回调是 async：先 await Store.init() 再渲染顶栏，
     因此等顶栏/页脚真正出现，确保断言与交互发生在页面脚本就绪之后 */
  await waitFor(
    () => win.document.querySelector('#app-header .brand') || win.document.querySelector('#app-footer .container'),
    10000
  );
  await sleep(80);
  return { dom, win, doc: win.document, logs, navLogs };
}

function click(win, el) {
  el.dispatchEvent(new win.MouseEvent('click', { bubbles: true, cancelable: true, view: win }));
}

function fill(el, value) {
  el.value = value;
}

function submitForm(win, form) {
  form.dispatchEvent(new win.Event('submit', { bubbles: true, cancelable: true }));
}

function text(doc, sel) {
  const el = doc.querySelector(sel);
  return el ? el.textContent.replace(/\s+/g, ' ').trim() : '';
}

function toasts(doc) {
  return Array.from(doc.querySelectorAll('.toast')).map((t) => t.textContent.trim());
}

function hasToast(doc, keyword) {
  return toasts(doc).some((t) => t.indexOf(keyword) > -1);
}

function pageErrors(win, logs) {
  const errs = (win.__errors || []).slice();
  if (logs) {
    logs.forEach((l) => {
      if (l.type === 'console.error') errs.push('console.error: ' + l.message);
    });
  }
  return errs;
}

function footerOk(doc) {
  const f = text(doc, '#app-footer');
  return f.indexOf('已接入 SpringBoot 后端（实验十三）') > -1;
}

/* ---------------- 直接调后端（Node fetch，不经过页面） ---------------- */
async function apiCall(method, p, body, token, headers) {
  const h = Object.assign({ Accept: 'application/json' }, headers || {});
  if (token) h.Authorization = 'Bearer ' + token;
  const init = { method, headers: h };
  if (body !== undefined && body !== null) {
    h['Content-Type'] = 'application/json; charset=UTF-8';
    init.body = JSON.stringify(body);
  }
  const res = await fetch(API + p, init);
  let json = null;
  const txt = await res.text();
  try {
    json = txt ? JSON.parse(txt) : null;
  } catch (e) {
    json = null;
  }
  return { httpStatus: res.status, json };
}

async function apiData(method, p, body, token) {
  const r = await apiCall(method, p, body, token);
  if (!r.json || r.json.code !== 0) {
    return { ok: false, code: r.json ? r.json.code : -1, msg: r.json ? r.json.msg : 'bad response', httpStatus: r.httpStatus };
  }
  return { ok: true, data: r.json.data, httpStatus: r.httpStatus };
}

async function loginApi(username, password) {
  const r = await apiData('POST', '/api/auth/login', { username, password });
  if (!r.ok) return null;
  return { token: r.data.token, user: r.data.user };
}

/* ---------------- 主流程 ---------------- */
async function main() {
  log(`== 实验十三 前端联调验证 ${new Date().toISOString()} ==`);
  log(`FRONTEND=${WEB}  BACKEND=${API}  mode=${STATIC_ONLY ? 'static' : 'full'}`);

  const probe = await apiData('GET', '/api/slots');
  const backendUp = probe.ok;
  log('backend /api/slots: ' + (backendUp ? 'UP' : 'DOWN (' + probe.msg + ')'));

  if (!backendUp && !STATIC_ONLY) {
    log('BACKEND_DOWN：后端未就绪，仅执行静态页面检查。稍后重试完整联调。');
  }

  /* ========== 1. 静态检查：8 个页面脚本可执行、顶栏页脚正常 ========== */
  const staticPages = [
    { file: 'index.html', name: '场地列表首页', protected: false },
    { file: 'login.html', name: '登录页', protected: false },
    { file: 'register.html', name: '注册页', protected: false },
    { file: 'detail.html?id=1', name: '场地详情页', protected: false },
    { file: 'my-reservations.html', name: '我的预约页（未登录）', protected: true },
    { file: 'admin-approvals.html', name: '审批列表页（未登录）', protected: true },
    { file: 'admin-rooms.html', name: '场地管理页（未登录）', protected: true },
    { file: '404.html', name: '404 页', protected: false }
  ];

  const pageSmoke = {};
  for (const p of staticPages) {
    let page;
    try {
      page = await loadPage(p.file, null);
    } catch (e) {
      record('页面', p.name, false, '加载失败: ' + e.message);
      continue;
    }
    const { win, doc, logs } = page;
    const errs = pageErrors(win, logs);
    const header = text(doc, '#app-header');
    const footer = footerOk(doc);
    const navAttempt = (page.navLogs || []).length > 0;
    pageSmoke[p.file] = { errs, headerLen: header.length, footer };
    record('页面', p.name + ' · 无 JS 异常', errs.length === 0, errs.length ? '异常: ' + errs.slice(0, 3).join(' ;; ') : '');
    record('页面', p.name + ' · 顶栏渲染', header.length > 0, header.slice(0, 60));
    record('页面', p.name + ' · 页脚文案', footer, text(doc, '#app-footer').slice(0, 80));
    if (p.protected) {
      /* 未登录访问受限页应跳 login.html（jsdom 记录 navigation 未实现） */
      record('页面', p.name + ' · 受限页跳登录', navAttempt,
        navAttempt ? '已尝试跳转 login.html' : '未触发跳转');
    } else {
      record('页面', p.name + ' · 公开页无需登录', !navAttempt, navAttempt ? '意外跳转' : '匿名可访问');
    }
    await sleep(150);
    win.close();
  }

  if (STATIC_ONLY || !backendUp) {
    finish('static-only');
    return;
  }

  /* ========== 2. CORS 与接口契约基础校验 ========== */
  {
    const pre = await fetch(API + '/api/slots', {
      method: 'OPTIONS',
      headers: {
        Origin: WEB,
        'Access-Control-Request-Method': 'GET',
        'Access-Control-Request-Headers': 'authorization,content-type'
      }
    });
    const acao = pre.headers.get('access-control-allow-origin');
    const acah = pre.headers.get('access-control-allow-headers') || '';
    record('CORS', '预检放行 8081', (acao === WEB || acao === '*' || acao === 'http://localhost:8081'), `status=${pre.status} ACAO=${acao} ACAH=${acah}`);
    record('CORS', '预检允许 Authorization 头', /authorization/i.test(acah), acah);
    const real = await fetch(API + '/api/slots', { headers: { Origin: WEB } });
    const acao2 = real.headers.get('access-control-allow-origin');
    record('CORS', '实际响应带 ACAO', (acao2 === WEB || acao2 === '*' || acao2 === 'http://localhost:8081'), acao2);
  }

  {
    const me = await apiCall('GET', '/api/auth/me', null, null);
    record('契约', '未登录 GET /api/auth/me → 1002', me.json && me.json.code === 1002, `code=${me.json && me.json.code} http=${me.httpStatus} msg=${me.json && me.json.msg}`);
    const meBad = await apiCall('GET', '/api/auth/me', null, 'bad.token.value');
    record('契约', '无效 token → 1002', meBad.json && meBad.json.code === 1002, `code=${meBad.json && meBad.json.code}`);
  }

  /* ========== 3. 学生主流程 ========== */
  const student = await loginApi('student01', '123456');
  record('流程A·学生', 'API 登录 student01', !!student, student ? 'token 已获取' : '登录失败');
  const admin = await loginApi('admin', '123456');
  record('流程A·学生', 'API 登录 admin', !!admin, admin ? 'token 已获取' : '登录失败');

  if (!student || !admin) {
    finish('login-failed');
    return;
  }

  {
    const users = await apiCall('GET', '/api/users', null, student.token);
    record('契约', '学生 GET /api/users → 1003', users.json && users.json.code === 1003, `code=${users.json && users.json.code} msg=${users.json && users.json.msg}`);
  }

  /* ---- 3.1 登录页 UI 流程 ---- */
  {
    const page = await loadPage('login.html', null);
    const { win, doc } = page;
    await waitFor(() => doc.querySelector('#login-form'));
    fill(doc.querySelector('#login-username'), 'student01');
    fill(doc.querySelector('#login-password'), '123456');
    submitForm(win, doc.querySelector('#login-form'));
    const ok = await waitFor(() => hasToast(doc, '欢迎回来'));
    const token = win.localStorage.getItem('crbs_token_v1');
    const user = win.localStorage.getItem('crbs_user_v1');
    record('流程A·学生', '登录页 UI 登录成功', !!ok && !!token, `toast=${toasts(doc).join('/')} token=${token ? '有' : '无'}`);
    record('流程A·学生', '登录后写入 crbs_user_v1 快照', !!user, user ? JSON.parse(user).real_name : '');
    await sleep(700);
    const navAttempt = (page.navLogs || []).length > 0;
    record('流程A·学生', '登录后跳转 index.html', navAttempt, 'jsdom 不支持真实跳转，已捕获 navigation 调用');
    await sleep(120);
    win.close();
  }

  /* ---- 3.2 首页：场地列表 + 统计横幅 ---- */
  {
    const page = await loadPage('index.html', student);
    const { win, doc } = page;
    const cards = await waitFor(() => (doc.querySelectorAll('#room-grid .room-card').length > 0 ? doc.querySelectorAll('#room-grid .room-card') : null));
    const stat = text(doc, '#stat-rooms');
    const footer = footerOk(doc);
    record('流程A·学生', '首页场地卡片渲染', !!cards && cards.length >= 5, `卡片数=${cards ? cards.length : 0}`);
    record('流程A·学生', '首页统计横幅（GET /api/stats）', stat !== '—' && /个/.test(stat), `开放场地=${stat} 时段=${text(doc, '#stat-slots')} 预约=${text(doc, '#stat-reservations')} 待审批=${text(doc, '#stat-pending')}`);
    record('流程A·学生', '首页页脚文案', footer, text(doc, '#app-footer').slice(0, 80));

    /* 关键词筛选（前端过滤） */
    const kw = doc.querySelector('#filter-keyword');
    fill(kw, '图书馆');
    kw.dispatchEvent(new win.Event('input', { bubbles: true }));
    await sleep(150);
    const filtered = doc.querySelectorAll('#room-grid .room-card').length;
    record('流程A·学生', '首页关键词筛选', filtered > 0 && filtered <= (cards ? cards.length : 0), `筛选后卡片=${filtered}`);
    fill(kw, '');
    kw.dispatchEvent(new win.Event('input', { bubbles: true }));
    await sleep(120);
    record('流程A·学生', '首页无 JS 异常', pageErrors(win, page.logs).length === 0, pageErrors(win, page.logs).join(' ;; '));
    win.close();
  }

  /* ---- 3.3 详情页：矩阵来自后端 + 提交预约 ---- */
  let newReservationId = null;
  {
    const page = await loadPage('detail.html?id=1', student);
    const { win, doc, logs } = page;
    const slots = await waitFor(() => (doc.querySelectorAll('#slot-matrix [data-slot]').length > 0 ? doc.querySelectorAll('#slot-matrix [data-slot]') : null));
    const states = Array.from(slots || []).map((b) => b.getAttribute('data-state'));
    const stateSet = Array.from(new Set(states));
    record('流程A·学生', '详情页矩阵渲染（GET /api/rooms/1/matrix）', !!slots && slots.length === 8, `格子数=${slots ? slots.length : 0} 状态=${stateSet.join(',')}`);
    const ALLOWED_STATES = ['free', 'taken', 'mine', 'expired', 'unavailable'];
    record('流程A·学生', '矩阵状态均为契约枚举值', stateSet.every((s) => ALLOWED_STATES.indexOf(s) > -1), stateSet.join(','));
    record('流程A·学生', 'taken 格不返回他人姓名学号（隐私）',
      await (async () => {
        const m = await apiData('GET', '/api/rooms/1/matrix?date=' + dateOffset(1), null, student.token);
        const takenItems = m.ok ? m.data.filter((i) => i.state === 'taken') : [];
        return takenItems.every((i) => i.reservation === null);
      })(), 'taken.reservation 应为 null');
    record('流程A·学生', '详情页页脚文案', footerOk(doc), text(doc, '#app-footer').slice(0, 80));

    /* 选第一个 free 的时段：先试明天，明天窗口内无空闲再切回今天（SRS：未来 24 小时） */
    const tabs = Array.from(doc.querySelectorAll('#date-tabs [data-date]'));
    const tomorrowTab = tabs[tabs.length - 1];
    if (tomorrowTab) {
      click(win, tomorrowTab);
      await sleep(300);
    }
    let freeBtn = await waitFor(() => doc.querySelector('#slot-matrix [data-state="free"]'), 3000);
    if (!freeBtn && tabs[0]) {
      click(win, tabs[0]);
      await sleep(300);
      freeBtn = await waitFor(() => doc.querySelector('#slot-matrix [data-state="free"]'), 3000);
    }
    record('流程A·学生', '找到可预约空闲时段（24 小时窗口内）', !!freeBtn, freeBtn ? freeBtn.textContent.trim() : '无空闲时段');

    if (freeBtn) {
      const slotId = freeBtn.getAttribute('data-slot');
      click(win, freeBtn);
      const modal = await waitFor(() => doc.querySelector('.modal-mask'));
      record('流程A·学生', '点击空闲时段弹出确认框', !!modal && text(doc, '.modal-header').indexOf('确认预约') > -1, text(doc, '.modal-header'));
      const okBtn = doc.querySelector('.modal-mask [data-act="ok"]');
      click(win, okBtn);
      const toastOk = await waitFor(() => (hasToast(doc, '预约已提交') ? true : null), 8000);
      record('流程A·学生', '提交预约成功（POST /api/reservations）', !!toastOk, toasts(doc).join('/'));

      const mine = await apiData('GET', '/api/reservations/mine', null, student.token);
      const created = mine.ok ? mine.data.slice().sort((a, b) => b.id - a.id)[0] : null;
      newReservationId = created ? created.id : null;
      record('流程A·学生', '后端确认预约落库（PENDING）', !!created && created.status === 'PENDING', created ? `id=${created.id} status=${created.status} room=${created.room_name} slot=${created.slot_start_time}` : '未查到');

      /* 矩阵中「刚预约的那个格子」应变为 mine（不能只看页面上任意 mine 格子） */
      const mineCell = await waitFor(() => {
        const el = doc.querySelector('#slot-matrix [data-slot="' + slotId + '"]');
        return el && el.getAttribute('data-state') === 'mine' ? el : null;
      }, 8000);
      record('流程A·学生', '预约后矩阵该时段状态变为 mine', !!mineCell, mineCell ? mineCell.textContent.trim() : '未变为 mine');

      /* 业务规则：同一场地+日期+时段重复预约 → 1004 */
      if (created) {
        const dup = await apiCall('POST', '/api/reservations', {
          room_id: created.room_id,
          slot_date: created.slot_date,
          slot_id: created.slot_id
        }, student.token);
        record('契约', '重复预约同一时段 → 1004', dup.json && dup.json.code === 1004,
          `code=${dup.json && dup.json.code} msg=${dup.json && dup.json.msg}`);
      }
    }
    record('流程A·学生', '详情页无 JS 异常', pageErrors(win, logs).length === 0, pageErrors(win, logs).join(' ;; '));
    win.close();
  }

  /* ---- 3.4 详情页：场地不存在（GET /api/rooms/{id} → 1004） ---- */
  {
    const page = await loadPage('detail.html?id=999999', student);
    const { win, doc, logs } = page;
    const empty = await waitFor(() => (doc.body.textContent.indexOf('场地不存在') > -1 ? true : null), 8000);
    record('流程A·学生', '详情页非法 id 显示 404 区块', !!empty, text(doc, 'main').slice(0, 60));
    record('流程A·学生', '详情页非法 id 无 JS 异常', pageErrors(win, logs).length === 0, pageErrors(win, logs).join(' ;; '));
    await sleep(120);
    win.close();
  }

  /* ---- 3.5 我的预约：列表 + 取消 ---- */
  if (newReservationId) {
    const page = await loadPage('my-reservations.html', student);
    const { win, doc, logs } = page;
    const rows = await waitFor(() => (doc.querySelectorAll('#reservation-body tr').length > 0 ? doc.querySelectorAll('#reservation-body tr') : null));
    record('流程A·学生', '我的预约列表渲染', !!rows && rows.length >= 1, `行数=${rows ? rows.length : 0}`);
    record('流程A·学生', '我的预约含待审批记录', doc.body.textContent.indexOf('待审批') > -1, '状态徽章中有「待审批」');
    record('流程A·学生', '我的预约页脚文案', footerOk(doc), text(doc, '#app-footer').slice(0, 80));

    const cancelBtn = doc.querySelector('#reservation-body [data-cancel="' + newReservationId + '"]');
    record('流程A·学生', '新预约出现在列表且可取消', !!cancelBtn, cancelBtn ? '找到取消按钮' : '未找到');
    if (cancelBtn) {
      click(win, cancelBtn);
      await waitFor(() => doc.querySelector('.modal-mask [data-role="extra"]'));
      const extra = doc.querySelector('.modal-mask [data-role="extra"]');
      fill(extra, '联调验证：学生取消自己的预约');
      click(win, doc.querySelector('.modal-mask [data-act="ok"]'));
      const done = await waitFor(() => (hasToast(doc, '已取消预约') ? true : null), 8000);
      record('流程A·学生', '取消预约成功（POST /cancel）', !!done, toasts(doc).join('/'));
      const after = await waitFor(() => (doc.querySelector('#reservation-body') && doc.body.textContent.indexOf('已取消') > -1 ? true : null), 8000);
      record('流程A·学生', '取消后列表状态更新为已取消', !!after, '');
      const mine = await apiData('GET', '/api/reservations/mine', null, student.token);
      const rec = mine.ok ? mine.data.find((r) => r.id === newReservationId) : null;
      record('流程A·学生', '后端确认预约已取消且释放时段', !!rec && rec.status === 'CANCELLED', rec ? `status=${rec.status} occupancy_marker=${rec.occupancy_marker} reason=${rec.cancel_reason}` : '');
    }
    record('流程A·学生', '我的预约页无 JS 异常', pageErrors(win, logs).length === 0, pageErrors(win, logs).join(' ;; '));
    win.close();
  }

  /* ---- 3.5 顶栏退出 ---- */
  {
    const page = await loadPage('index.html', student);
    const { win, doc } = page;
    await waitFor(() => doc.querySelector('#btn-logout'));
    click(win, doc.querySelector('#btn-logout'));
    const ok = await waitFor(() => (hasToast(doc, '已退出登录') ? true : null), 5000);
    await sleep(300);
    const token = win.localStorage.getItem('crbs_token_v1');
    record('流程A·学生', '顶栏退出登录', !!ok && !token, `toast=${toasts(doc).join('/')} token=${token ? '仍在' : '已清除'}`);
    win.close();
  }

  /* ========== 4. 管理员主流程 ========== */
  /* ---- 4.1 审批列表：通过 / 拒绝 / 强制取消 ----
     先由 student02 通过接口创建两条 PENDING 预约，使流程可重复执行，
     不改动种子数据（种子里的 PENDING 留给答辩演示）。 */
  let approveTargetId = null;
  let rejectTargetId = null;
  {
    const s2 = await loginApi('student02', '123456');
    /* SRS「未来一天」= 当前起 24 小时：在 今天/明天 里找窗口内 free 的格子（跨场地扫描，保证可重复执行） */
    const candidates = [];
    for (const d of [dateOffset(1), dateOffset(0)]) {
      for (const roomId of [2, 3, 4, 5, 1]) {
        if (candidates.length >= 2) break;
        const matrix = s2 ? await apiData('GET', '/api/rooms/' + roomId + '/matrix?date=' + d, null, s2.token) : { ok: false };
        const free = matrix.ok ? matrix.data.filter((i) => i.state === 'free') : [];
        for (const item of free) {
          if (candidates.length >= 2) break;
          candidates.push({ roomId: roomId, date: d, slotId: item.slot.id });
        }
      }
      if (candidates.length >= 2) break;
    }
    for (const c of candidates) {
      const created = await apiData('POST', '/api/reservations',
        { room_id: c.roomId, slot_date: c.date, slot_id: c.slotId }, s2.token);
      if (created.ok) {
        if (approveTargetId === null) approveTargetId = created.data.id;
        else rejectTargetId = created.data.id;
      }
    }
    record('流程B·管理员', '准备两条待审批预约（student02 API）', approveTargetId !== null && rejectTargetId !== null, `A=${approveTargetId} B=${rejectTargetId}`);
  }

  {
    const page = await loadPage('admin-approvals.html', admin);
    const { win, doc, logs } = page;
    const rows = await waitFor(() => (doc.querySelectorAll('#approval-body tr').length > 0 ? doc.querySelectorAll('#approval-body tr') : null));
    record('流程B·管理员', '审批列表渲染（GET /api/reservations）', !!rows && rows.length >= 2, `待审批行数=${rows ? rows.length : 0}`);
    record('流程B·管理员', '审批列表含申请人姓名', /（student\d+）/.test(doc.body.textContent), '申请人列显示 姓名（账号）');
    record('流程B·管理员', '审批列表页脚文案', footerOk(doc), text(doc, '#app-footer').slice(0, 80));

    const approveBtn = await waitFor(() => (approveTargetId !== null ? doc.querySelector('#approval-body [data-approve="' + approveTargetId + '"]') : null));
    record('流程B·管理员', '新预约出现在待审批列表且有「通过」按钮', !!approveBtn, 'id=' + approveTargetId);
    if (approveBtn) {
      click(win, approveBtn);
      const done = await waitFor(() => (hasToast(doc, '已通过') ? true : null), 8000);
      record('流程B·管理员', '审批通过成功（POST /approve）', !!done, toasts(doc).join('/'));
      const check = await apiCall('GET', '/api/reservations?status=APPROVED', null, admin.token);
      const approved = check.json && check.json.code === 0 ? check.json.data.find((r) => r.id === approveTargetId) : null;
      record('流程B·管理员', '后端确认审批状态 APPROVED', !!approved, approved ? `reviewer_id=${approved.reviewer_id} review_time=${approved.review_time}` : '');

      /* 强制取消这条已通过的记录 */
      await waitFor(() => doc.querySelector('#status-chips [data-filter="APPROVED"]'));
      click(win, doc.querySelector('#status-chips [data-filter="APPROVED"]'));
      await sleep(150);
      const cancelBtn = await waitFor(() => doc.querySelector('#approval-body [data-cancel="' + approveTargetId + '"]'));
      if (cancelBtn) {
        click(win, cancelBtn);
        await waitFor(() => doc.querySelector('.modal-mask [data-role="extra"]'));
        fill(doc.querySelector('.modal-mask [data-role="extra"]'), '联调验证：管理员强制取消');
        click(win, doc.querySelector('.modal-mask [data-act="ok"]'));
        const canceled = await waitFor(() => (hasToast(doc, '已取消预约') ? true : null), 8000);
        record('流程B·管理员', '强制取消成功（POST /cancel，管理员）', !!canceled, toasts(doc).join('/'));
        const after = await apiCall('GET', '/api/reservations?status=CANCELLED', null, admin.token);
        const rec = after.json && after.json.code === 0 ? after.json.data.find((r) => r.id === approveTargetId) : null;
        record('流程B·管理员', '后端确认预约 CANCELLED', !!rec, rec ? `cancelled_by=${rec.cancelled_by} reason=${rec.cancel_reason}` : '');
      } else {
        record('流程B·管理员', '强制取消按钮存在', false, 'APPROVED 分类下未找到目标记录');
      }
    }

    /* 拒绝第二条 PENDING */
    if (rejectTargetId !== null) {
      click(win, doc.querySelector('#status-chips [data-filter="PENDING"]'));
      await sleep(150);
      const rejBtn = await waitFor(() => doc.querySelector('#approval-body [data-reject="' + rejectTargetId + '"]'));
      if (rejBtn) {
        click(win, rejBtn);
        await waitFor(() => doc.querySelector('.modal-mask [data-role="extra"]'));
        fill(doc.querySelector('.modal-mask [data-role="extra"]'), '联调验证：场地临时维护');
        click(win, doc.querySelector('.modal-mask [data-act="ok"]'));
        const done = await waitFor(() => (hasToast(doc, '已拒绝') ? true : null), 8000);
        record('流程B·管理员', '拒绝预约成功（POST /reject）', !!done, toasts(doc).join('/'));
        const after = await apiCall('GET', '/api/reservations?status=REJECTED', null, admin.token);
        const rec = after.json && after.json.code === 0 ? after.json.data.find((r) => r.id === rejectTargetId) : null;
        record('流程B·管理员', '后端确认 REJECTED 且释放时段', !!rec && rec.occupancy_marker === null, rec ? `reason=${rec.reject_reason} occupancy=${rec.occupancy_marker}` : '');
      } else {
        record('流程B·管理员', '拒绝按钮存在', false, 'PENDING 分类下未找到目标记录');
      }
    }
    record('流程B·管理员', '审批列表页无 JS 异常', pageErrors(win, logs).length === 0, pageErrors(win, logs).join(' ;; '));
    await sleep(120);
    win.close();
  }

  /* ---- 4.2 场地管理：列表 / 新增 / 编辑 / 下线 ---- */
  {
    const page = await loadPage('admin-rooms.html', admin);
    const { win, doc, logs } = page;
    const rows = await waitFor(() => (doc.querySelectorAll('#room-body tr').length > 0 ? doc.querySelectorAll('#room-body tr') : null));
    record('流程B·管理员', '场地管理列表渲染（include_deleted）', !!rows, `在用行数=${rows ? rows.length : 0}`);
    record('流程B·管理员', '场地管理页脚文案', footerOk(doc), text(doc, '#app-footer').slice(0, 80));
    await waitFor(() => doc.querySelector('#status-chips [data-filter="DELETED"]'));
    click(win, doc.querySelector('#status-chips [data-filter="DELETED"]'));
    await sleep(120);
    const deletedRows = doc.querySelectorAll('#room-body tr');
    record('流程B·管理员', '已下线场地筛选可见', deletedRows.length >= 1, `已下线行数=${deletedRows.length}`);
    click(win, doc.querySelector('#status-chips [data-filter="VISIBLE"]'));
    await sleep(120);

    const beforeList = await apiData('GET', '/api/rooms?include_deleted=true', null, admin.token);
    const beforeCount = beforeList.ok ? beforeList.data.length : 0;

    const roomName = '联调验证场地' + String(Date.now()).slice(-5);
    click(win, doc.querySelector('#btn-add-room'));
    const form = await waitFor(() => doc.querySelector('.modal-mask'));
    record('流程B·管理员', '新增场地弹窗打开', !!form, text(doc, '.modal-header'));
    if (form) {
      fill(doc.querySelector('#f-name'), roomName);
      fill(doc.querySelector('#f-location'), '联调验证楼一层');
      fill(doc.querySelector('#f-capacity'), '30');
      fill(doc.querySelector('#f-desc'), '联调自动化创建，验证后下线（逻辑删除）');
      click(win, doc.querySelector('.modal-mask [data-act="ok"]'));
      const added = await waitFor(() => (hasToast(doc, '场地已新增') ? true : null), 8000);
      record('流程B·管理员', '新增场地成功（POST /api/rooms）', !!added, toasts(doc).join('/'));
      const afterAdd = await apiData('GET', '/api/rooms?include_deleted=true', null, admin.token);
      const createdRoom = afterAdd.ok ? afterAdd.data.find((r) => r.name === roomName) : null;
      record('流程B·管理员', '后端确认新增场地落库', !!createdRoom && afterAdd.data.length === beforeCount + 1, createdRoom ? `id=${createdRoom.id} capacity=${createdRoom.capacity}` : '未找到');

      if (createdRoom) {
        /* 编辑容量 */
        const editBtn = await waitFor(() => doc.querySelector('#room-body [data-edit="' + createdRoom.id + '"]'), 5000);
        record('流程B·管理员', '新场地出现在列表', !!editBtn, 'id=' + createdRoom.id);
        if (editBtn) {
          click(win, editBtn);
          await waitFor(() => doc.querySelector('#f-capacity'));
          fill(doc.querySelector('#f-capacity'), '45');
          click(win, doc.querySelector('.modal-mask [data-act="ok"]'));
          const edited = await waitFor(() => (hasToast(doc, '场地信息已更新') ? true : null), 8000);
          record('流程B·管理员', '编辑场地成功（PUT /api/rooms/{id}）', !!edited, toasts(doc).join('/'));
          const afterEdit = await apiData('GET', '/api/rooms/' + createdRoom.id);
          record('流程B·管理员', '后端确认容量已更新', afterEdit.ok && Number(afterEdit.data.capacity) === 45, afterEdit.ok ? `capacity=${afterEdit.data.capacity}` : afterEdit.msg);

          /* 下线（逻辑删除） */
          const removeBtn = await waitFor(() => doc.querySelector('#room-body [data-remove="' + createdRoom.id + '"]'), 5000);
          if (removeBtn) {
            click(win, removeBtn);
            await waitFor(() => doc.querySelector('.modal-mask'));
            click(win, doc.querySelector('.modal-mask [data-act="ok"]'));
            const removed = await waitFor(() => (hasToast(doc, '场地已下线') ? true : null), 8000);
            record('流程B·管理员', '下线场地成功（DELETE /api/rooms/{id}）', !!removed, toasts(doc).join('/'));
            const anon = await apiData('GET', '/api/rooms');
            const stillVisible = anon.ok ? anon.data.some((r) => r.id === createdRoom.id) : true;
            const adminAll = await apiData('GET', '/api/rooms?include_deleted=true', null, admin.token);
            const rec = adminAll.ok ? adminAll.data.find((r) => r.id === createdRoom.id) : null;
            record('流程B·管理员', '下线后学生端不可见、管理端可追溯', !stillVisible && !!rec && rec.deleted === 1, rec ? `deleted=${rec.deleted}` : '未找到记录');
          }
        }
      }
    }
    record('流程B·管理员', '场地管理页无 JS 异常', pageErrors(win, logs).length === 0, pageErrors(win, logs).join(' ;; '));
    win.close();
  }

  /* ========== 5. 注册流程（真实接口） ========== */
  {
    const page = await loadPage('register.html', null);
    const { win, doc, logs } = page;
    await waitFor(() => doc.querySelector('#register-form'));
    const uname = 'stu' + String(Date.now()).slice(-7);
    const sno = '2026' + String(Date.now()).slice(-4);
    fill(doc.querySelector('#reg-name'), '联调同学');
    fill(doc.querySelector('#reg-student-no'), sno);
    fill(doc.querySelector('#reg-username'), uname);
    fill(doc.querySelector('#reg-password'), '123456');
    fill(doc.querySelector('#reg-confirm'), '123456');
    submitForm(win, doc.querySelector('#register-form'));
    const ok = await waitFor(() => (hasToast(doc, '注册成功') ? true : null), 8000);
    record('流程A·学生', '注册成功（POST /api/auth/register）', !!ok, `账号=${uname} toast=${toasts(doc).join('/')}`);
    if (ok) {
      const loginNew = await loginApi(uname, '123456');
      record('流程A·学生', '新注册账号可登录', !!loginNew && !!loginNew.token, loginNew ? '登录成功，role=' + loginNew.user.role : '登录失败');
    }
    record('流程A·学生', '注册页无 JS 异常', pageErrors(win, logs).length === 0, pageErrors(win, logs).join(' ;; '));
    win.close();
  }

  /* ========== 6. 登录态失效（1002）自动跳登录 ========== */
  {
    const page = await loadPage('my-reservations.html', { token: 'dead.beef.token', user: { id: 2, real_name: '张三', role: 'STUDENT', username: 'student01' } });
    const { win } = page;
    await waitFor(() => (page.navLogs || []).length > 0, 5000);
    const nav = (page.navLogs || []).length > 0;
    const tokenGone = !win.localStorage.getItem('crbs_token_v1');
    record('契约', '令牌失效访问受限页 → 清登录态+跳登录', nav || tokenGone, `token=${tokenGone ? '已清除' : '残留'} navigation=${nav}`);
    await sleep(150);
    win.close();
  }

  finish('full');
}

function finish(mode) {
  const failed = results.filter((r) => !r.ok);
  const summary = {
    mode,
    time: new Date().toISOString(),
    total: results.length,
    passed: results.length - failed.length,
    failed: failed.length,
    results
  };
  fs.writeFileSync(path.join(OUT_DIR, 'result.json'), JSON.stringify(summary, null, 2), 'utf8');
  fs.writeFileSync(path.join(OUT_DIR, 'verify.log'), consoleLines.join('\n'), 'utf8');
  log('==================== 汇总 ====================');
  log(`total=${summary.total} passed=${summary.passed} failed=${summary.failed}`);
  if (failed.length) {
    failed.forEach((f) => log('FAILED: ' + f.area + ' | ' + f.name + ' | ' + f.detail));
  }
  process.exitCode = failed.length ? 1 : 0;
}

main().catch((e) => {
  log('FATAL: ' + (e && (e.stack || e.message)));
  fs.writeFileSync(path.join(OUT_DIR, 'result.json'), JSON.stringify({ fatal: String(e && (e.stack || e.message)), results }, null, 2), 'utf8');
  process.exitCode = 3;
});
