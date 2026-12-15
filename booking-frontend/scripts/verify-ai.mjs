/* =====================================================================
   比赛版 · AI 智能功能前端联调验证脚本（Node + jsdom，真实 8080 后端）
   ---------------------------------------------------------------------
   覆盖：
     · 智能助手页（匿名）：状态徽标、高峰提醒、规则问答、未登录解析引导
     · 智能助手页（学生）：12 句自然语言解析（含缺项/追问/超窗/晚上/无候选）、
       二次确认后提交、1004 冲突 → alternatives → 改约、智能推荐（预约/空态）、
       规则问答（命中/未命中/转义）、高峰提醒（与接口一致）
     · 场地详情页：高峰提醒（矩阵上方 + 格子标签）、1004 冲突 → alternatives 弹窗 →
       改约这个 → 二次确认 → 提交、带参跳转自动确认、匿名可看高峰
     · 数据清理：脚本结束（含失败）时取消本次验证新建的预约，保持种子数据不变
   运行：
     node booking-frontend\scripts\verify-ai.mjs
   环境变量：AI_WEB（默认 http://127.0.0.1:8081）、AI_API（默认 http://127.0.0.1:8080）
   输出：booking-frontend/docs/ai-ui-verify.log、ai-ui-verify-result.json
   ===================================================================== */

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

const SCRIPT_DIR = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(SCRIPT_DIR, '..', '..', '..');
const DOCS_DIR = path.resolve(SCRIPT_DIR, '..', 'docs');
const WEB = (process.env.AI_WEB || 'http://127.0.0.1:8081').replace(/\/+$/, '');
const API = (process.env.AI_API || 'http://127.0.0.1:8080').replace(/\/+$/, '');
/* 结果文件前缀：默认 ai-ui-verify；同源单 jar（如 8092/8090 演示端口）验证可用 AI_OUT=ai-ui-verify-8092 分开保存 */
const OUT_PREFIX = process.env.AI_OUT || 'ai-ui-verify';

/* jsdom 复用工作区 .tmp/jsdom-env 的依赖（与 verify.mjs 相同） */
let JSDOM;
let VirtualConsole;
try {
  ({ JSDOM, VirtualConsole } = await import('jsdom'));
} catch (e) {
  const require = createRequire(path.join(ROOT, '.tmp', 'jsdom-env', 'package.json'));
  ({ JSDOM, VirtualConsole } = require('jsdom'));
}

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

const pad = (n) => String(n).padStart(2, '0');
function dateOffset(days) {
  const d = new Date();
  d.setDate(d.getDate() + days);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}
const TODAY = dateOffset(0);
const TOMORROW = dateOffset(1);
const DAY_AFTER = dateOffset(2);

async function waitFor(fn, timeout = 12000, interval = 100) {
  const start = Date.now();
  while (Date.now() - start < timeout) {
    try {
      const v = fn();
      if (v) return v;
    } catch (e) { /* retry */ }
    await sleep(interval);
  }
  return null;
}

/* ---------------- 直接调后端（Node fetch） ---------------- */
async function apiCall(method, p, body, token) {
  const headers = { Accept: 'application/json' };
  const init = { method, headers };
  if (token) headers.Authorization = 'Bearer ' + token;
  if (body !== undefined && body !== null) {
    headers['Content-Type'] = 'application/json; charset=UTF-8';
    init.body = JSON.stringify(body);
  }
  const res = await fetch(API + p, init);
  const txt = await res.text();
  let json = null;
  try { json = txt ? JSON.parse(txt) : null; } catch (e) { json = null; }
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
  const r = await apiData('POST', '/api/auth/login', { username, password: password || '123456' });
  if (!r.ok) return null;
  return { token: r.data.token, user: r.data.user };
}
async function mineList(token) {
  const r = await apiData('GET', '/api/reservations/mine', null, token);
  return r.ok ? r.data : [];
}

/* ---------------- 页面加载 ---------------- */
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

async function loadPage(file, auth) {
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
      window.__fetches = [];
      window.addEventListener('error', (ev) => {
        const msg = ev.error ? (ev.error.stack || ev.error.message) : ev.message;
        window.__errors.push(String(msg));
      });
      window.addEventListener('unhandledrejection', (ev) => {
        const r = ev.reason;
        window.__errors.push('unhandledrejection: ' + (r && (r.stack || r.message) ? (r.stack || r.message) : String(r)));
      });
      window.fetch = (input, init) => {
        const u = String(input);
        window.__fetches.push({ url: u, method: (init && init.method) || 'GET' });
        return fetch(u, init);
      };
      window.AbortController = AbortController;
      try {
        window.localStorage.clear();
        if (auth) {
          window.localStorage.setItem('crbs_token_v1', auth.token);
          window.localStorage.setItem('crbs_user_v1', JSON.stringify(auth.user));
        }
      } catch (e) { /* ignore */ }
    }
  });

  const win = dom.window;
  await new Promise((resolve) => {
    if (win.document.readyState === 'complete') resolve();
    else win.addEventListener('load', resolve);
    setTimeout(resolve, 15000);
  });
  await waitFor(() => win.document.querySelector('#app-header .brand') || win.document.querySelector('#app-footer .container'), 12000);
  await sleep(120);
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
function hasToast(doc, kw) {
  return toasts(doc).some((t) => t.indexOf(kw) > -1);
}
function pageErrors(win, logs) {
  const errs = (win.__errors || []).slice();
  (logs || []).forEach((l) => {
    if (l.type === 'console.error') errs.push('console.error: ' + l.message);
  });
  return errs;
}
function reqCount(page, pathPart, method) {
  return (page.win.__fetches || []).filter((f) => f.url.indexOf(pathPart) > -1 && (!method || f.method === method)).length;
}

/* ---------------- 交互辅助 ---------------- */
async function runParse(page, value) {
  const { win, doc } = page;
  const before = reqCount(page, '/api/ai/parse-reservation', 'POST');
  fill(doc.querySelector('#ai-text'), value);
  click(win, doc.querySelector('#btn-parse'));
  await waitFor(() => reqCount(page, '/api/ai/parse-reservation', 'POST') > before, 9000);
  await waitFor(() => {
    const host = doc.querySelector('#parse-result');
    if (!host) return false;
    if (host.querySelector('.ai-loading')) return false;
    return !!(host.querySelector('.ai-understand') || host.querySelector('.ai-notice'));
  }, 12000);
  await sleep(150);
}

function candInfo(doc) {
  return Array.from(doc.querySelectorAll('#ai-candidates .ai-cand')).map((el) => ({
    el,
    title: text(el, '.ai-cand-title'),
    time: text(el, '.ai-cand-time'),
    text: el.textContent.replace(/\s+/g, ' ').trim()
  }));
}

async function runRecommend(page) {
  const { win, doc } = page;
  const before = reqCount(page, '/api/ai/recommend', 'POST');
  click(win, doc.querySelector('#btn-recommend'));
  await waitFor(() => reqCount(page, '/api/ai/recommend', 'POST') > before, 9000);
  await waitFor(() => {
    const host = doc.querySelector('#recommend-result');
    if (!host || host.querySelector('.ai-loading')) return false;
    return !!(host.querySelector('.ai-rec') || host.querySelector('.ai-empty') || host.querySelector('.ai-notice'));
  }, 12000);
  await sleep(150);
}

async function askQa(page, question, viaChip) {
  const { win, doc } = page;
  const before = reqCount(page, '/api/ai/qa', 'POST');
  if (viaChip) {
    click(win, doc.querySelector(`[data-qa-example="${question}"]`));
  } else {
    fill(doc.querySelector('#qa-question'), question);
    submitForm(win, doc.querySelector('#qa-form'));
  }
  await waitFor(() => reqCount(page, '/api/ai/qa', 'POST') > before, 9000);
  await waitFor(() => {
    const host = doc.querySelector('#qa-result');
    if (!host || host.querySelector('.ai-loading')) return false;
    return !!(host.querySelector('.ai-answer') || host.querySelector('.ai-notice'));
  }, 12000);
  await sleep(150);
}

function parsePeakApi(data) {
  const map = {};
  (data && data.slots ? data.slots : []).forEach((s) => {
    map[Number(s.slot_id)] = s;
  });
  return map;
}

/* =====================================================================
   主流程
   ===================================================================== */
let stu1 = null; let stu2 = null; let stu3 = null;
let baseline = { s1: new Set(), s2: new Set(), s3: new Set() };
let baselineReady = { s1: false, s2: false, s3: false };
const created = { s1: new Set(), s2: new Set(), s3: new Set() };

async function cleanupReservations() {
  log('---- 清理本次验证新建的预约（取消释放时段） ----');
  const users = [
    { key: 's1', login: stu1, name: 'student01' },
    { key: 's2', login: stu2, name: 'student02' },
    { key: 's3', login: stu3, name: 'student03' }
  ];
  for (const u of users) {
    if (!u.login || !baselineReady[u.key]) continue;
    let mine = [];
    try { mine = await mineList(u.login.token); } catch (e) { mine = []; }
    for (const r of mine) {
      if (baseline[u.key].has(r.id)) continue;
      if (r.status === 'PENDING' || r.status === 'APPROVED') {
        const res = await apiData('POST', '/api/reservations/' + r.id + '/cancel', { reason: 'AI 前端联调自动清理（验证后取消）' }, u.login.token);
        created[u.key].add(r.id);
        log(`cleanup: ${u.name} reservation id=${r.id} room=${r.room_name} date=${r.slot_date} slot=${r.slot_id} -> ${res.ok ? '已取消' : '取消失败: ' + res.msg}`);
      }
    }
  }
  const activeLeft = [];
  for (const u of users) {
    if (!u.login || !baselineReady[u.key]) continue;
    let mine = [];
    try { mine = await mineList(u.login.token); } catch (e) { mine = []; }
    mine.forEach((r) => {
      if (!baseline[u.key].has(r.id) && (r.status === 'PENDING' || r.status === 'APPROVED')) activeLeft.push(`${u.name}#${r.id}`);
    });
  }
  log(activeLeft.length ? 'cleanup: 仍有未取消的新预约: ' + activeLeft.join(',') : 'cleanup: 本次新建预约已全部取消释放');
  return activeLeft;
}

async function main() {
  log(`== 比赛版 AI 前端联调验证 ${new Date().toISOString()} ==`);
  log(`WEB=${WEB}  API=${API}  today=${TODAY} tomorrow=${TOMORROW}`);

  const probe = await apiData('GET', '/api/slots');
  const status = await apiData('GET', '/api/ai/status');
  if (!probe.ok || !status.ok) {
    log('前置检查失败：后端 8080 或 /api/ai/* 未就绪；请先启动后端（backend-ai）。');
    if (!probe.ok) log('  /api/slots: ' + probe.msg);
    if (!status.ok) log('  /api/ai/status: ' + status.msg);
    return 'precondition-failed';
  }
  const mode = status.data.mode === 'llm' || status.data.llm_enabled === true ? 'llm' : 'local';
  log(`AI 状态: mode=${status.data.mode} llm_enabled=${status.data.llm_enabled} provider=${status.data.provider} model=${status.data.model}`);
  try {
    const fe = await fetch(WEB + '/ai-assistant.html');
    log('前端 8081: ' + (fe.ok ? 'UP' : 'DOWN'));
    if (!fe.ok) throw new Error('frontend down');
  } catch (e) {
    log('前置检查失败：前端 8081 未启动（python -m http.server 8081 --directory booking-frontend）。');
    return 'precondition-failed';
  }

  stu1 = await loginApi('student01');
  stu2 = await loginApi('student02');
  stu3 = await loginApi('student03');
  if (!stu1) {
    log('登录 student01 失败，无法继续；请确认 MySQL 基线已初始化。');
    return 'login-failed';
  }
  for (const [k, login] of [['s1', stu1], ['s2', stu2], ['s3', stu3]]) {
    if (!login) continue;
    try {
      (await mineList(login.token)).forEach((r) => baseline[k].add(r.id));
      baselineReady[k] = true;
    } catch (e) { /* ignore */ }
  }
  log(`基线：student01 预约 ${baseline.s1.size} 条，student02 ${baseline.s2.size} 条，student03 ${baseline.s3.size} 条`);

  /* ========== 1. 匿名访问智能助手页 ========== */
  {
    const page = await loadPage('ai-assistant.html', null);
    const { win, doc, logs, navLogs } = page;
    record('匿名·入口', '顶栏激活「智能助手」', text(doc, '#app-header .nav-link.is-active') === '智能助手', text(doc, '#app-header .nav-link.is-active'));
    record('匿名·入口', '页脚沿用原文案', text(doc, '#app-footer').indexOf('已接入 SpringBoot 后端（实验十三）') > -1, '');

    const badgeOk = await waitFor(() => {
      const b = doc.querySelector('#ai-mode-badge');
      if (!b) return false;
      if (mode === 'llm') return b.textContent.indexOf('大模型增强') > -1;
      return b.textContent.indexOf('本地智能（规则）') > -1;
    }, 7000);
    record('匿名·状态', 'GET /api/ai/status → 模式徽标与后端一致', !!badgeOk,
      `${text(doc, '#ai-mode-badge')} | ${text(doc, '#ai-mode-note').slice(0, 80)}`);
    const heroText = text(doc, '.ai-hero');
    record('匿名·状态', '页面明示「AI 解析结果需人工确认后才提交」「无 API Key 时自动降级本地规则」',
      heroText.indexOf('AI 解析结果需人工确认后才提交') > -1 && heroText.indexOf('无 API Key 时自动降级本地规则') > -1, '');
    const tip = doc.querySelector('#ai-login-tip');
    record('匿名·状态', '未登录提示 + 登录入口（login.html?redirect=ai-assistant.html）',
      !!tip && !tip.hidden && tip.textContent.indexOf('当前未登录') > -1 && !!tip.querySelector('a[href*="login.html?redirect=ai-assistant.html"]'), '');

    const peakRows = await waitFor(() => {
      const rows = doc.querySelectorAll('#peak-result .ai-peak-row:not(.ai-peak-row-head)');
      return rows.length === 8 ? Array.from(rows) : null;
    }, 10000);
    const peakApi = await apiData('GET', '/api/ai/peak?date=' + TODAY);
    const peakMap = parsePeakApi(peakApi.ok ? peakApi.data : null);
    record('匿名·高峰', '高峰提醒自动加载 8 个时段', !!peakRows && peakRows.length === 8, `rows=${peakRows ? peakRows.length : 0}`);
    record('匿名·高峰', '每个时段含 label/占用率/占用数，且与 /api/ai/peak 一致',
      !!peakRows && peakRows.every((r) => {
        const sid = Number(r.getAttribute('data-peak-slot'));
        const exp = peakMap[sid];
        return exp && r.getAttribute('data-peak-label') === exp.label && r.textContent.indexOf(`${exp.occupied} / ${exp.rooms}`) > -1 && r.textContent.indexOf('·') > -1;
      }),
      peakRows ? Array.from(peakRows).map((r) => r.getAttribute('data-peak-slot') + ':' + r.getAttribute('data-peak-label')).join(',') : '');
    record('匿名·高峰', '含 disclaimer + 样本数 + tips（错峰建议）',
      text(doc, '#peak-result').indexOf('样本') > -1 && text(doc, '#peak-result').indexOf('参考') > -1 && text(doc, '#peak-result').indexOf('错峰建议') > -1 && text(doc, '#peak-result').indexOf('样本 ' + (peakApi.ok ? peakApi.data.sample_size : '') + ' 条') > -1,
      text(doc, '#peak-result').slice(0, 120));

    /* 高峰日期切换 */
    const peakSel = doc.querySelector('#peak-date');
    peakSel.value = TOMORROW;
    peakSel.dispatchEvent(new win.Event('change', { bubbles: true }));
    const peakRows2 = await waitFor(() => {
      const rows = doc.querySelectorAll('#peak-result .ai-peak-row:not(.ai-peak-row-head)');
      return rows.length === 8 && text(doc, '#peak-result .ai-result-title').indexOf(TOMORROW) > -1 ? Array.from(rows) : null;
    }, 10000);
    const peakApi2 = await apiData('GET', '/api/ai/peak?date=' + TOMORROW);
    const peakMap2 = parsePeakApi(peakApi2.ok ? peakApi2.data : null);
    record('匿名·高峰', '切换日期重新加载，与 /api/ai/peak?date=明天 一致',
      !!peakRows2 && Array.from(peakRows2).every((r) => {
        const sid = Number(r.getAttribute('data-peak-slot'));
        return peakMap2[sid] && r.getAttribute('data-peak-label') === peakMap2[sid].label;
      }),
      peakRows2 ? Array.from(peakRows2).map((r) => r.getAttribute('data-peak-slot') + ':' + r.getAttribute('data-peak-label')).join(',') : '');

    /* 规则问答：推荐问题 chips */
    await askQa(page, '预约可以提前多久？', true);
    const qa1 = text(doc, '#qa-result .ai-answer');
    record('匿名·问答', '推荐问题 chips 命中 FAQ：答案 + 出处 + 来源徽标 + suggestions',
      /24|今天|明天/.test(qa1) && doc.querySelectorAll('#qa-result .ai-matched li').length >= 1 &&
      text(doc, '#qa-result .ai-matched').indexOf('出处：') > -1 &&
      text(doc, '#qa-result .ai-badges').indexOf(mode === 'llm' ? '大模型增强' : '本地规则') > -1 &&
      doc.querySelectorAll('#qa-result .ai-suggest .chip').length >= 1,
      qa1.slice(0, 70));

    /* 未匹配问题 → suggestions */
    await askQa(page, '火星上有没有自习室？', false);
    const qa2 = text(doc, '#qa-result .ai-answer');
    record('匿名·问答', '未匹配问题：answer 说明未找到 + matched=[] + suggestions',
      /未找到|没有找到|暂无/.test(qa2) && doc.querySelectorAll('#qa-result .ai-matched li').length === 0 && doc.querySelectorAll('#qa-result .ai-suggest .chip').length >= 1,
      qa2.slice(0, 70));

    /* 转义：问题/回答中的 HTML 必须按文本展示 */
    await askQa(page, '<b>测试</b> 矩阵里能看到别人的姓名和学号吗？', false);
    const qa3 = text(doc, '#qa-result');
    record('匿名·问答', '问答转义：问题里的 <b> 按文本展示、不产生注入元素',
      qa3.indexOf('<b>测试</b>') > -1 && doc.querySelectorAll('#qa-result b').length === 0 && doc.querySelectorAll('#qa-result script').length === 0,
      `b=${doc.querySelectorAll('#qa-result b').length} 答案=${text(doc, '#qa-result .ai-answer').slice(0, 50)}`);

    /* 未登录点解析 → 登录提示；不发起解析/预约请求 */
    fill(doc.querySelector('#ai-text'), '帮我约明天下午的自习室，2个人');
    click(win, doc.querySelector('#btn-parse'));
    const loginModal = await waitFor(() => (text(doc, '.modal-header').indexOf('请先登录') > -1 ? true : null), 5000);
    record('匿名·登录引导', '点「解析需求」弹出「请先登录」提示', !!loginModal, text(doc, '.modal-header'));
    record('匿名·登录引导', '未登录不发起解析请求、不提交预约',
      reqCount(page, '/api/ai/parse-reservation') === 0 && reqCount(page, '/api/reservations') === 0,
      `parse=${reqCount(page, '/api/ai/parse-reservation')} reservations=${reqCount(page, '/api/reservations')}`);
    click(win, doc.querySelector('.modal-mask [data-act="ok"]'));
    const navOk = await waitFor(() => (navLogs.length > 0 ? true : null), 5000);
    record('匿名·登录引导', '确认「去登录」触发跳转 login.html', !!navOk, navOk ? '已触发 navigation' : '未触发');

    const errs = pageErrors(win, logs);
    record('匿名·页面', '智能助手页无 JS 异常', errs.length === 0, errs.join(' ;; '));
    await sleep(100);
    win.close();
  }

  /* ========== 2. 学生登录：解析 12 句 + 二次确认 + 冲突替代 + 推荐 + 问答 + 高峰 ========== */
  {
    const page = await loadPage('ai-assistant.html', stu1);
    const { win, doc, logs } = page;
    record('学生·页面', '登录后未登录提示条隐藏', (() => { const t = doc.querySelector('#ai-login-tip'); return !t || t.hidden; })(), '');

    /* ---- 2.1 解析 12 句（前 11 句只读；第 12 句用于确认提交） ---- */
    const parseCases = [
      {
        text: '明天上午图书馆自习室A 1个人',
        check: () => {
          const cs = candInfo(doc);
          return cs.length >= 1 && cs.every((c) => c.title.indexOf('图书馆自习室A') > -1) &&
            cs.every((c) => !/13:00|14:00|15:00|16:00/.test(c.time)) &&
            text(doc, '#parse-result .ai-understand').indexOf('1 人') > -1 &&
            text(doc, '#parse-result .ai-understand').indexOf('上午') > -1 &&
            text(doc, '#parse-result .ai-understand').indexOf(TOMORROW) > -1;
        },
        detail: () => candInfo(doc).map((c) => c.title + ' ' + c.time).join(' / ')
      },
      {
        text: '明天下午的教室 3个人',
        check: () => {
          const cs = candInfo(doc);
          return cs.length >= 1 && cs.every((c) => /教学楼/.test(c.title)) &&
            cs.every((c) => /13:00|14:00|15:00|16:00/.test(c.time)) &&
            text(doc, '#parse-result .ai-understand').indexOf('教室') > -1 &&
            text(doc, '#parse-result .ai-understand').indexOf('3 人') > -1;
        },
        detail: () => candInfo(doc).map((c) => c.title + ' ' + c.time).join(' / ')
      },
      {
        text: '明天下午2点到4点 教学楼202 1个人',
        check: () => {
          const cs = candInfo(doc);
          return cs.length >= 1 && cs.every((c) => c.title.indexOf('教学楼202') > -1) &&
            cs.every((c) => /14:00 - 15:00|15:00 - 16:00/.test(c.time)) &&
            text(doc, '#parse-result .ai-understand').indexOf('14:00') > -1;
        },
        detail: () => text(doc, '#parse-result .ai-understand').slice(0, 90) + ' || ' + candInfo(doc).map((c) => c.time).join(' / ')
      },
      {
        text: '周三下午的羽毛球场地 2个人',
        check: () => {
          const t = text(doc, '#parse-result');
          return t.indexOf('未识别（关键词「羽毛球」）') > -1 && t.indexOf('羽毛球') > -1 &&
            !!doc.querySelector('#ai-parse-options') &&
            text(doc, '#ai-parse-options').indexOf('自习室') > -1 &&
            !doc.querySelector('#ai-candidates') && !doc.querySelector('#btn-confirm-parse') &&
            (t.indexOf('还缺少') > -1 || !!doc.querySelector('#parse-result .ai-notice.is-info'));
        },
        detail: () => text(doc, '#parse-result').slice(0, 130)
      },
      {
        text: '后天下午的自习室 1个人',
        check: () => {
          const t = text(doc, '#parse-result');
          const cs = candInfo(doc);
          return /24|窗口/.test(t) && cs.every((c) => c.time.indexOf(DAY_AFTER) === -1) && cs.every((c) => c.time.indexOf(TODAY) > -1 || c.time.indexOf(TOMORROW) > -1);
        },
        detail: () => text(doc, '#parse-result .ai-notice').slice(0, 110) + ' || cands=' + candInfo(doc).map((c) => c.time).join('/')
      },
      {
        text: '明天晚上 自习室 1个人',
        check: () => {
          const t = text(doc, '#parse-result');
          return /晚上|13:00|17:00|08:00|暂无可用候选|仅开放/.test(t);
        },
        detail: () => text(doc, '#parse-result').slice(0, 130)
      },
      {
        text: '帮我约自习室',
        check: () => {
          const t = text(doc, '#parse-result');
          const cs = candInfo(doc);
          return t.indexOf('自习室') > -1 && (/还缺少/.test(t) || cs.length >= 1) && (!!doc.querySelector('#ai-parse-options') || cs.length >= 1) &&
            cs.every((c) => c.time.indexOf(TODAY) > -1 || c.time.indexOf(TOMORROW) > -1);
        },
        detail: () => text(doc, '#parse-result').slice(0, 130)
      },
      {
        text: '明天下午的自习室 200个人',
        check: () => {
          const cs = candInfo(doc);
          const t = text(doc, '#parse-result');
          return cs.length === 0 && !doc.querySelector('#btn-confirm-parse') && /容量|人数|暂无可用候选|200/.test(t);
        },
        detail: () => text(doc, '#parse-result').slice(0, 130)
      },
      {
        text: '明天下午的会议室 2个人',
        check: () => {
          const cs = candInfo(doc);
          return cs.length >= 1 && cs.every((c) => c.title.indexOf('会议室') > -1) &&
            text(doc, '#parse-result .ai-understand').indexOf('会议室') > -1 &&
            text(doc, '#parse-result .ai-understand').indexOf('2 人') > -1;
        },
        detail: () => candInfo(doc).map((c) => c.title + ' ' + c.time).join(' / ')
      },
      {
        text: '明天上午的研讨室 2个人',
        check: () => {
          const t = text(doc, '#parse-result');
          const cs = candInfo(doc);
          return t.indexOf('研讨室') > -1 && cs.length === 0 && !doc.querySelector('#btn-confirm-parse') &&
            !!doc.querySelector('#ai-parse-options') && /暂无可用候选|没有|未找到|无可用/.test(t);
        },
        detail: () => text(doc, '#parse-result').slice(0, 130)
      },
      {
        text: '明天上午 教学楼202 2个人',
        check: () => {
          const cs = candInfo(doc);
          return cs.length >= 1 && cs.every((c) => c.title.indexOf('教学楼202') > -1) &&
            cs.every((c) => !/13:00|14:00|15:00|16:00/.test(c.time));
        },
        detail: () => candInfo(doc).map((c) => c.title + ' ' + c.time).join(' / ')
      },
      {
        text: '帮我约明天下午的自习室，2个人',
        check: () => {
          const cs = candInfo(doc);
          return cs.length >= 1 && cs.every((c) => /自习室/.test(c.title)) &&
            text(doc, '#parse-result .ai-understand').indexOf('自习室') > -1 &&
            text(doc, '#parse-result .ai-understand').indexOf('2 人') > -1 &&
            text(doc, '#parse-result .ai-understand').indexOf('下午') > -1;
        },
        detail: () => candInfo(doc).slice(0, 3).map((c) => c.title + ' ' + c.time).join(' / ')
      }
    ];
    let parsePass = 0;
    for (let i = 0; i < parseCases.length; i++) {
      const c = parseCases[i];
      await runParse(page, c.text);
      const ok = c.check();
      if (ok) parsePass++;
      record('学生·解析', `解析句 ${i + 1}/12：${c.text}`, ok, c.detail());
    }
    record('学生·解析', '12 句解析全部符合预期（含缺项/追问/超窗/晚上/无候选）', parsePass === parseCases.length, `${parsePass}/${parseCases.length}`);
    record('学生·解析', '解析后绝不自动提交预约（未点确认前 POST /api/reservations 为 0）', reqCount(page, '/api/reservations', 'POST') === 0,
      `reservations POST=${reqCount(page, '/api/reservations', 'POST')}`);

    /* ---- 2.2 二次确认 → 提交 → 刷新候选 ---- */
    const candsBefore = candInfo(doc);
    const firstCand = candsBefore[0];
    record('学生·确认', '第 12 句给出候选并默认选中第一条', !!firstCand && doc.querySelector('input[name="ai-candidate"]:checked') !== null && doc.querySelector('#btn-confirm-parse').disabled === false,
      firstCand ? firstCand.title + ' ' + firstCand.time : '无候选');
    click(win, doc.querySelector('#btn-confirm-parse'));
    const modal = await waitFor(() => (text(doc, '.modal-header').indexOf('确认预约') > -1 ? doc.querySelector('.modal-mask') : null), 5000);
    const modalBody = modal ? text(doc, '.modal-body') : '';
    record('学生·确认', '点「确认预约」先弹确认框（场地/日期/时段/人数）',
      !!modal && modalBody.indexOf('明天') > -1 && /2 人/.test(modalBody) && /13:00 - 14:00|14:00 - 15:00|15:00 - 16:00|16:00 - 17:00/.test(modalBody) && /自习室/.test(modalBody),
      modalBody.slice(0, 120));
    record('学生·确认', '弹确认框阶段仍未提交预约', reqCount(page, '/api/reservations', 'POST') === 0, `POST=${reqCount(page, '/api/reservations', 'POST')}`);
    click(win, doc.querySelector('.modal-mask [data-act="ok"]'));
    const submitted = await waitFor(() => (reqCount(page, '/api/reservations', 'POST') === 1 ? true : null), 9000);
    const okToast = await waitFor(() => (hasToast(doc, '预约已提交') ? true : null), 9000);
    record('学生·确认', '确认后才调用 POST /api/reservations 并 toast 成功', !!submitted && !!okToast, toasts(doc).join(' / '));
    let mine1 = await mineList(stu1.token);
    let newRec = mine1.filter((r) => !baseline.s1.has(r.id)).sort((a, b) => b.id - a.id)[0];
    record('学生·确认', '后端落库 PENDING 且与候选一致', !!newRec && newRec.status === 'PENDING' && newRec.room_name.indexOf('自习室') > -1 && newRec.slot_date === TOMORROW,
      newRec ? `id=${newRec.id} ${newRec.room_name} ${newRec.slot_date} slot=${newRec.slot_id}` : '未查到新预约');
    const refreshAfterBook = await waitFor(() => (reqCount(page, '/api/ai/parse-reservation', 'POST') >= 13 ? true : null), 9000);
    record('学生·确认', '提交成功后自动刷新候选（重新调用 parse-reservation）', !!refreshAfterBook,
      `parse POST=${reqCount(page, '/api/ai/parse-reservation', 'POST')}`);

    /* ---- 2.3 冲突 1004 → alternatives → 改约这个 → 二次确认 → 提交 ---- */
    await waitFor(() => {
      const host = doc.querySelector('#parse-result');
      return host && !host.querySelector('.ai-loading') && host.querySelector('#btn-confirm-parse');
    }, 9000);
    /* 页面已自动刷新候选；再调一次解析接口取候选第一条，确保与页面默认选中项一致（同一文本/同一时点） */
    await sleep(150);
    const reinterpret = await apiData('POST', '/api/ai/parse-reservation', { text: '帮我约明天下午的自习室，2个人' }, stu1.token);
    const targetCand = reinterpret.ok && reinterpret.data.candidates && reinterpret.data.candidates[0] ? reinterpret.data.candidates[0] : null;
    let targetBookedBy2 = false;
    if (targetCand) {
      /* student02 抢先占用该候选格，模拟并发冲突 */
      const clash = await apiData('POST', '/api/reservations', { room_id: targetCand.room_id, slot_date: targetCand.date, slot_id: targetCand.slot_id }, stu2.token);
      targetBookedBy2 = clash.ok;
    }
    record('学生·冲突', '模拟并发：student02 抢先占用候选第一条', targetBookedBy2, targetCand ? `${targetCand.room_name} ${targetCand.date} slot=${targetCand.slot_id}` : '无候选');
    click(win, doc.querySelector('#btn-confirm-parse'));
    await waitFor(() => (text(doc, '.modal-header').indexOf('确认预约') > -1 ? true : null), 5000);
    const resBeforeConflict = reqCount(page, '/api/reservations', 'POST');
    click(win, doc.querySelector('.modal-mask [data-act="ok"]'));
    const altHost = await waitFor(() => {
      const el = doc.querySelector('#parse-alternatives');
      return el && !el.hidden && el.querySelector('[data-book-room]') ? el : null;
    }, 14000);
    record('学生·冲突', '提交冲突（1004「已被预约」）→ 调用 /api/ai/alternatives 并展示替代方案',
      !!altHost && reqCount(page, '/api/ai/alternatives', 'POST') >= 1,
      `alternatives=${reqCount(page, '/api/ai/alternatives', 'POST')} toast=${toasts(doc).join('/')}`);
    record('学生·冲突', '替代区含冲突说明/同场地相邻空档/其他场地同时段/改约按钮',
      !!altHost && altHost.textContent.indexOf('该时段已被预约') > -1 && altHost.textContent.indexOf('同场地相邻空档') > -1 &&
      altHost.querySelectorAll('[data-book-room]').length >= 2 && altHost.textContent.indexOf('改约这个') > -1,
      altHost ? altHost.textContent.replace(/\s+/g, ' ').slice(0, 130) : '');
    record('学生·冲突', '冲突提交未新增预约（仍仅 1 条新预约）', (await mineList(stu1.token)).filter((r) => !baseline.s1.has(r.id)).length === 1, '');
    const altBtn = altHost ? altHost.querySelector('[data-book-room]') : null;
    const altSlot = altBtn ? { room: altBtn.getAttribute('data-book-room'), date: altBtn.getAttribute('data-book-date'), slot: altBtn.getAttribute('data-book-slot'), name: altBtn.getAttribute('data-book-name') } : null;
    record('学生·冲突', '已定位首条替代方案（同场地相邻空档优先）', !!altSlot && altSlot.name.indexOf('自习室') > -1, altSlot ? `${altSlot.name} ${altSlot.date} slot=${altSlot.slot}` : '');
    click(win, altBtn);
    const altModal = await waitFor(() => {
      const h = doc.querySelector('.modal-mask .modal-header');
      return h && h.textContent.indexOf('确认预约') > -1 ? doc.querySelector('.modal-mask') : null;
    }, 6000);
    record('学生·冲突', '点「改约这个」再走确认弹窗（摘要含替代场地与时段）',
      !!altModal && text(doc, '.modal-body').indexOf(altSlot ? altSlot.name : '') > -1 && text(doc, '.modal-body').indexOf('2 人') > -1,
      altModal ? text(doc, '.modal-body').slice(0, 110) : '');
    const beforeAltSubmit = reqCount(page, '/api/reservations', 'POST');
    click(win, doc.querySelector('.modal-mask [data-act="ok"]'));
    const altSubmitted = await waitFor(() => (reqCount(page, '/api/reservations', 'POST') >= beforeAltSubmit + 1 ? true : null), 9000);
    await sleep(700);
    mine1 = await mineList(stu1.token);
    const altNew = mine1.filter((r) => !baseline.s1.has(r.id));
    record('学生·冲突', '改约提交成功（新增第 2 条新预约）', !!altSubmitted && altNew.length === 2,
      altNew.map((r) => `#${r.id}:${r.room_name}/${r.slot_date}/s${r.slot_id}/${r.status}`).join(' '));
    const altCleared = await waitFor(() => {
      const el = doc.querySelector('#parse-alternatives');
      return el && el.hidden ? true : null;
    }, 9000);
    record('学生·冲突', '改约成功后替代区收起、候选刷新', !!altCleared, '');

    /* ---- 2.4 智能推荐 ---- */
    doc.querySelector('#rec-date').value = TOMORROW;
    doc.querySelector('#rec-room-type').value = '教室';
    fill(doc.querySelector('#rec-people'), '2');
    doc.querySelector('#rec-period').value = '下午';
    await runRecommend(page);
    let recEls = Array.from(doc.querySelectorAll('#recommend-result .ai-rec'));
    const recText = text(doc, '#recommend-result');
    record('学生·推荐', '推荐卡片：场地/日期/时段/评分/理由列表/高峰标签',
      recEls.length >= 1 && recEls.every((el) => /教学楼/.test(el.textContent) && /评分/.test(el.textContent) &&
        el.querySelectorAll('.ai-reasons li').length >= 1 && /空闲|较忙|紧张/.test(el.textContent)) &&
      recText.indexOf('为你推荐') > -1 && recText.indexOf(TOMORROW) > -1 &&
      text(doc, '#recommend-result .ai-badges').indexOf(mode === 'llm' ? '大模型增强' : '本地规则') > -1,
      `recs=${recEls.length} first=${recEls[0] ? recEls[0].textContent.replace(/\s+/g, ' ').slice(0, 90) : '无'}`);
    record('学生·推荐', '推荐后不自动提交（仍 2 条新预约 + student02 并发 1 条）', reqCount(page, '/api/reservations', 'POST') === 3,
      `POST=${reqCount(page, '/api/reservations', 'POST')}`);
    const recCountBefore = recEls.length;
    const recBtn = recEls[0] ? recEls[0].querySelector('[data-book-room]') : null;
    click(win, recBtn);
    const recModal = await waitFor(() => {
      const h = doc.querySelector('.modal-mask .modal-header');
      return h && h.textContent.indexOf('确认预约') > -1 ? doc.querySelector('.modal-mask') : null;
    }, 6000);
    record('学生·推荐', '「预约这个」走确认弹窗（摘要含场地/时段/人数）',
      !!recModal && /教学楼/.test(text(doc, '.modal-body')) && /2 人/.test(text(doc, '.modal-body')) && /下午|13:00|14:00|15:00|16:00/.test(text(doc, '.modal-body')),
      recModal ? text(doc, '.modal-body').slice(0, 110) : '');
    const recReqBeforeBook = reqCount(page, '/api/ai/recommend', 'POST');
    const bookedName = recEls[0] ? text(recEls[0], '.ai-rec-name') : '';
    const bookedTime = recEls[0] ? text(recEls[0], '.ai-rec-time') : '';
    click(win, doc.querySelector('.modal-mask [data-act="ok"]'));
    const recSubmitted = await waitFor(() => (reqCount(page, '/api/reservations', 'POST') >= 4 ? true : null), 9000);
    await sleep(600);
    mine1 = await mineList(stu1.token);
    record('学生·推荐', '确认后提交成功（student01 新预约 3 条）', !!recSubmitted && mine1.filter((r) => !baseline.s1.has(r.id)).length === 3,
      mine1.filter((r) => !baseline.s1.has(r.id)).map((r) => `#${r.id}:${r.room_name}/s${r.slot_id}`).join(' '));
    const recRefreshed = await waitFor(() => {
      if (reqCount(page, '/api/ai/recommend', 'POST') <= recReqBeforeBook) return null;
      const els = Array.from(doc.querySelectorAll('#recommend-result .ai-rec'));
      if (!els.length) return null;
      const stillThere = els.some((el) => text(el, '.ai-rec-name') === bookedName && text(el, '.ai-rec-time') === bookedTime);
      return stillThere ? null : els;
    }, 12000);
    record('学生·推荐', '提交成功后自动刷新推荐（已占用项被剔除）', !!recRefreshed,
      `before=${recCountBefore} after=${doc.querySelectorAll('#recommend-result .ai-rec').length} booked=${bookedName} ${bookedTime}`);

    /* 推荐空态 + warnings */
    fill(doc.querySelector('#rec-people'), '999');
    await runRecommend(page);
    record('学生·推荐', '无推荐：空态 + warnings，不自动提交',
      text(doc, '#recommend-result').indexOf('当前条件下没有可推荐的时段') > -1 &&
      doc.querySelectorAll('#recommend-result .ai-rec').length === 0 &&
      /超过最大容量|人数/.test(text(doc, '#recommend-result')),
      text(doc, '#recommend-result').slice(0, 110));

    /* ---- 2.5 规则问答（登录态） ---- */
    await askQa(page, '取消预约后，时段会释放吗？', false);
    const qaA = text(doc, '#qa-result .ai-answer');
    record('学生·问答', '输入问题命中 FAQ：答案 + 出处 + matched + suggestions',
      /释放|占用|重新/.test(qaA) && doc.querySelectorAll('#qa-result .ai-matched li').length >= 1 &&
      text(doc, '#qa-result .ai-matched').indexOf('出处：') > -1 && doc.querySelectorAll('#qa-result .ai-suggest .chip').length >= 1,
      qaA.slice(0, 70));

    /* ---- 2.6 高峰提醒（登录态） ---- */
    await waitFor(() => doc.querySelectorAll('#peak-result .ai-peak-row:not(.ai-peak-row-head)').length === 8, 10000);
    const peakSel2 = doc.querySelector('#peak-date');
    peakSel2.value = TOMORROW;
    peakSel2.dispatchEvent(new win.Event('change', { bubbles: true }));
    const peakRowsT = await waitFor(() => {
      const rows = doc.querySelectorAll('#peak-result .ai-peak-row:not(.ai-peak-row-head)');
      return rows.length === 8 && text(doc, '#peak-result .ai-result-title').indexOf(TOMORROW) > -1 ? Array.from(rows) : null;
    }, 10000);
    const peakApiT = await apiData('GET', '/api/ai/peak?date=' + TOMORROW);
    const peakMapT = parsePeakApi(peakApiT.ok ? peakApiT.data : null);
    record('学生·高峰', '登录态高峰提醒与接口一致（8 时段、label/占用率、disclaimer、tips）',
      !!peakRowsT && Array.from(peakRowsT).every((r) => {
        const sid = Number(r.getAttribute('data-peak-slot'));
        return peakMapT[sid] && r.getAttribute('data-peak-label') === peakMapT[sid].label && r.textContent.indexOf(`${peakMapT[sid].occupied} / ${peakMapT[sid].rooms}`) > -1;
      }) && text(doc, '#peak-result').indexOf('错峰建议') > -1 && /样本/.test(text(doc, '#peak-result')),
      peakRowsT ? 'labels=' + Array.from(peakRowsT).map((r) => r.getAttribute('data-peak-label')).join(',') : '未加载');

    const errs = pageErrors(win, logs);
    record('学生·页面', '智能助手页（登录态）无 JS 异常', errs.length === 0, errs.join(' ;; '));
    await sleep(100);
    win.close();
  }

  /* ========== 3. 场地详情页：高峰提醒 + 冲突替代 + 带参跳转 + 匿名 ========== */
  {
    /* 3.1 高峰标签：与 /api/ai/peak?date=明天 一致；若全是空闲则补充占用制造「较忙」标签 */
    let peakInfo = await apiData('GET', '/api/ai/peak?date=' + TOMORROW);
    let peakMap = parsePeakApi(peakInfo.ok ? peakInfo.data : null);
    let busySlots = Object.keys(peakMap).filter((id) => peakMap[id].label && peakMap[id].label !== '空闲');
    if (!busySlots.length && stu2 && stu3) {
      /* 挑一个 room1/room2 都空闲的时段，各占一条 → 2/5=较忙 */
      for (const sid of [8, 7, 6, 3, 2, 1]) {
        const m1 = await apiData('GET', `/api/rooms/1/matrix?date=${TOMORROW}`, null, stu2.token);
        const m2 = await apiData('GET', `/api/rooms/2/matrix?date=${TOMORROW}`, null, stu2.token);
        const free1 = m1.ok && m1.data.some((i) => i.slot.id === sid && i.state === 'free');
        const free2 = m2.ok && m2.data.some((i) => i.slot.id === sid && i.state === 'free');
        if (free1 && free2) {
          await apiData('POST', '/api/reservations', { room_id: 1, slot_date: TOMORROW, slot_id: sid }, stu2.token);
          await apiData('POST', '/api/reservations', { room_id: 2, slot_date: TOMORROW, slot_id: sid }, stu3.token);
          break;
        }
      }
      peakInfo = await apiData('GET', '/api/ai/peak?date=' + TOMORROW);
      peakMap = parsePeakApi(peakInfo.ok ? peakInfo.data : null);
      busySlots = Object.keys(peakMap).filter((id) => peakMap[id].label && peakMap[id].label !== '空闲');
      log('详情页高峰准备：补充占用以制造非空闲标签 → busySlots=' + busySlots.map((id) => id + ':' + peakMap[id].label).join(','));
    }

    const page = await loadPage('detail.html?id=1', stu1);
    const { win, doc, logs, navLogs } = page;
    const cells = await waitFor(() => {
      const els = doc.querySelectorAll('#slot-matrix [data-slot]');
      return els.length === 8 ? els : null;
    }, 12000);
    record('详情页', '矩阵 8 格正常渲染（原行为不回归）', !!cells && cells.length === 8, `cells=${cells ? cells.length : 0}`);
    const ALLOWED = ['free', 'taken', 'mine', 'expired', 'unavailable'];
    const states = cells ? Array.from(cells).map((b) => b.getAttribute('data-state')) : [];
    record('详情页', '矩阵状态仍为契约枚举值', states.every((s) => ALLOWED.indexOf(s) > -1), Array.from(new Set(states)).join(','));

    const banner = doc.querySelector('#peak-banner');
    const busyLabels = busySlots.map((id) => peakMap[id].label);
    record('详情页', '矩阵上方显示高峰提醒（含样本数 + 非空闲时段标签 + 提示/声明）',
      !!banner && !banner.hidden && banner.textContent.indexOf('高峰提醒') > -1 &&
      bubblePeakBannerOk(banner, peakMap, busySlots),
      banner ? banner.textContent.replace(/\s+/g, ' ').slice(0, 140) : '未显示');
    record('详情页', '格子显示高峰标签，逐个与 /api/ai/peak 一致（data-peak）',
      !!cells && Array.from(cells).every((b) => {
        const sid = Number(b.getAttribute('data-slot'));
        return b.getAttribute('data-peak') === (peakMap[sid] ? peakMap[sid].label : '');
      }),
      cells ? Array.from(cells).map((b) => b.getAttribute('data-slot') + ':' + b.getAttribute('data-peak')).join(',') : '');
    record('详情页', '非空闲时段格子渲染 .slot-peak-tag 文案', busySlots.every((sid) => {
      const b = doc.querySelector(`#slot-matrix [data-slot="${sid}"]`);
      return b && b.querySelector('.slot-peak-tag') && b.querySelector('.slot-peak-tag').textContent.trim() === peakMap[sid].label;
    }), 'busy=' + busySlots.map((id) => `${peakMap[id].start_time.slice(0, 5)} ${peakMap[id].label}`).join(' / '));

    /* 3.2 冲突替代：选一个「空闲且存在相邻空闲格」的时段，student02 抢先占用，再点击确认 */
    const freeSet = new Set(states.map((s, i) => (s === 'free' ? i + 1 : null)).filter(Boolean));
    let pickSlot = null;
    for (let s = 1; s <= 8; s++) {
      if (freeSet.has(s) && (freeSet.has(s - 1) || freeSet.has(s + 1))) { pickSlot = s; break; }
    }
    if (pickSlot === null) {
      freeSet.forEach((s) => { if (pickSlot === null) pickSlot = s; });
    }
    record('详情页', '找到可预约空闲格用于冲突验证', pickSlot !== null, `slot=${pickSlot} free=[${Array.from(freeSet).join(',')}]`);
    if (pickSlot !== null) {
      const grab = await apiData('POST', '/api/reservations', { room_id: 1, slot_date: TOMORROW, slot_id: pickSlot }, stu2.token);
      record('详情页', '模拟并发：student02 抢先占用该空闲格', grab.ok, grab.ok ? `id=${grab.data.id}` : grab.msg);
      click(win, doc.querySelector(`#slot-matrix [data-slot="${pickSlot}"][data-state="free"]`));
      const confirmModal = await waitFor(() => {
        const h = doc.querySelector('.modal-mask .modal-header');
        return h && h.textContent.indexOf('确认预约') > -1 ? true : null;
      }, 6000);
      record('详情页', '点击空闲格弹出确认框（原行为）', !!confirmModal, '');
      click(win, doc.querySelector('.modal-mask [data-act="ok"]'));
      const altModal = await waitFor(() => {
        const headers = Array.from(doc.querySelectorAll('.modal-mask .modal-header')).map((h) => h.textContent);
        return headers.some((t) => t.indexOf('可替代方案') > -1) ? true : null;
      }, 14000);
      record('详情页', '1004「已被预约」→ 调用 /api/ai/alternatives 并弹替代方案弹窗',
        !!altModal && reqCount(page, '/api/ai/alternatives', 'POST') >= 1, `alternatives=${reqCount(page, '/api/ai/alternatives', 'POST')}`);
      const altBody = text(doc, '.modal-body');
      record('详情页', '替代弹窗含冲突原因 + 同场地相邻空档 + 其他场地同时段 + 改约按钮',
        altBody.indexOf('同场地相邻空档') > -1 && altBody.indexOf('其他场地同时段') > -1 &&
        doc.querySelectorAll('.modal-mask [data-alt-pick]').length >= 2,
        altBody.slice(0, 130));
      const samePick = doc.querySelector('.modal-mask [data-alt-pick][data-alt-room="1"]');
      record('详情页', '替代项含同场地相邻空档（可点击改约）', !!samePick && Number(samePick.getAttribute('data-alt-slot')) !== pickSlot,
        samePick ? `slot=${samePick.getAttribute('data-alt-slot')} date=${samePick.getAttribute('data-alt-date')}` : '无同场地替代');
      if (samePick) {
        const altStart = (samePick.getAttribute('data-book-start') || '').slice(0, 5);
        const altEnd = (samePick.getAttribute('data-book-end') || '').slice(0, 5);
        const altRange = altStart + ' - ' + altEnd;
        click(win, samePick);
        const reConfirm = await waitFor(() => {
          const h = doc.querySelector('.modal-mask .modal-header');
          return h && h.textContent.indexOf('确认预约') > -1 ? doc.querySelector('.modal-mask') : null;
        }, 7000);
        record('详情页', '「改约这个」回到确认流程（替代时段摘要）',
          !!reConfirm && text(doc, '.modal-body').indexOf('图书馆自习室A') > -1 && text(doc, '.modal-body').indexOf(altRange) > -1,
          reConfirm ? text(doc, '.modal-body').slice(0, 110) : `期望时段 ${altRange}`);
        const before = reqCount(page, '/api/reservations', 'POST');
        click(win, doc.querySelector('.modal-mask [data-act="ok"]'));
        const altOk = await waitFor(() => (reqCount(page, '/api/reservations', 'POST') >= before + 1 ? true : null), 10000);
        await sleep(700);
        const altSlot = samePick.getAttribute('data-alt-slot');
        const cellAfter = await waitFor(() => {
          const el = doc.querySelector(`#slot-matrix [data-slot="${altSlot}"]`);
          return el && el.getAttribute('data-state') !== 'free' ? el : null;
        }, 10000);
        record('详情页', '改约提交成功并刷新矩阵（新时段变为占用）', !!altOk && !!cellAfter,
          `altSlot=${altSlot} state=${cellAfter ? cellAfter.getAttribute('data-state') : '?'}`);
      }
      record('详情页', '详情页无 JS 异常、无意外跳转', pageErrors(win, logs).length === 0 && navLogs.length === 0,
        `errors=${pageErrors(win, logs).join(' ;; ')} nav=${navLogs.length}`);
    }
    await sleep(120);
    win.close();

    /* 3.3 带参跳转：其他场地替代 → detail.html?id=&date=&slot= 自动弹确认 */
    let jumpRoom = null;
    let jumpSlot = null;
    for (const rid of [2, 4, 5, 3]) {
      const m = await apiData('GET', `/api/rooms/${rid}/matrix?date=${TOMORROW}`, null, stu1.token);
      const roomInfo = await apiData('GET', '/api/rooms/' + rid);
      if (!m.ok || !roomInfo.ok) continue;
      const free = m.data.find((i) => i.state === 'free');
      if (free) {
        jumpRoom = roomInfo.data;
        jumpSlot = free.slot.id;
        break;
      }
    }
    if (jumpRoom && jumpSlot) {
      const jp = await loadPage(`detail.html?id=${jumpRoom.id}&date=${TOMORROW}&slot=${jumpSlot}`, stu1);
      const autoModal = await waitFor(() => {
        const h = jp.doc.querySelector('.modal-mask .modal-header');
        return h && h.textContent.indexOf('确认预约') > -1 ? jp.doc.querySelector('.modal-mask') : null;
      }, 12000);
      const jt = autoModal ? text(jp.doc, '.modal-body') : '';
      record('详情页', '带参跳转（?date=&slot=）自动定位并弹确认框',
        !!autoModal && jt.indexOf(jumpRoom.name) > -1 && jt.indexOf('明天') > -1,
        autoModal ? jt.slice(0, 110) : '未自动弹窗');
      const cancelBtn = jp.doc.querySelector('.modal-mask [data-act="cancel"]');
      if (cancelBtn) click(jp.win, cancelBtn);
      await sleep(150);
      record('详情页', '带参跳转取消后无残留弹窗、无异常',
        !jp.doc.querySelector('.modal-mask') && pageErrors(jp.win, jp.logs).length === 0,
        `room=${jumpRoom.name} slot=${jumpSlot}`);
      jp.win.close();
    } else {
      record('详情页', '带参跳转：找到空闲场地/时段', false, '无可用空闲格（跳过）');
    }

    /* 3.4 匿名详情页：高峰可看、不跳登录、点空闲格提示登录 */
    const anon = await loadPage('detail.html?id=1', null);
    {
      const { win, doc, logs, navLogs } = anon;
      const acells = await waitFor(() => {
        const els = doc.querySelectorAll('#slot-matrix [data-slot]');
        return els.length === 8 ? els : null;
      }, 12000);
      const abanner = doc.querySelector('#peak-banner');
      record('详情页·匿名', '未登录可看高峰提醒（匿名接口）且无跳转',
        !!acells && !!abanner && !abanner.hidden && abanner.textContent.indexOf('高峰提醒') > -1 && navLogs.length === 0,
        `cells=${acells ? acells.length : 0} nav=${navLogs.length} peak=${abanner ? abanner.textContent.replace(/\s+/g, ' ').slice(0, 60) : '无'}`);
      const freeBtn = doc.querySelector('#slot-matrix [data-slot="1"][data-state="free"]');
      if (freeBtn) click(win, freeBtn);
      const loginModal = await waitFor(() => (text(doc, '.modal-header').indexOf('请先登录') > -1 ? true : null), 6000);
      record('详情页·匿名', '未登录点空闲格提示登录（原行为）', !!loginModal, text(doc, '.modal-header'));
      record('详情页·匿名', '匿名详情页无 JS 异常', pageErrors(win, logs).length === 0, pageErrors(win, logs).join(' ;; '));
      await sleep(100);
      win.close();
    }
  }

  return 'full';
}

function bubblePeakBannerOk(banner, peakMap, busySlots) {
  const t = banner.textContent;
  if (!/样本 \d+ 条/.test(t) || t.indexOf('参考') === -1) return false;
  if (busySlots.length) {
    return busySlots.every((id) => t.indexOf(peakMap[id].label) > -1) && t.indexOf('高峰提醒') > -1;
  }
  return t.indexOf('整体空闲') > -1;
}

function finish(mode) {
  const failed = results.filter((r) => !r.ok);
  const summary = {
    mode,
    time: new Date().toISOString(),
    web: WEB,
    api: API,
    today: TODAY,
    tomorrow: TOMORROW,
    total: results.length,
    passed: results.length - failed.length,
    failed: failed.length,
    results
  };
  try {
    fs.mkdirSync(DOCS_DIR, { recursive: true });
    fs.writeFileSync(path.join(DOCS_DIR, OUT_PREFIX + '-result.json'), JSON.stringify(summary, null, 2), 'utf8');
    fs.writeFileSync(path.join(DOCS_DIR, OUT_PREFIX + '.log'), consoleLines.join('\n'), 'utf8');
  } catch (e) { /* ignore */ }
  log('==================== 汇总 ====================');
  log(`total=${summary.total} passed=${summary.passed} failed=${summary.failed}`);
  failed.forEach((f) => log(`FAILED: ${f.area} | ${f.name} | ${f.detail}`));
  process.exitCode = failed.length ? 1 : 0;
}

process.on('unhandledRejection', (reason) => {
  console.error('[harness] unhandledRejection:', reason && (reason.stack || reason.message || String(reason)));
});
process.on('uncaughtException', (err) => {
  console.error('[harness] uncaughtException:', err && (err.stack || err.message || String(err)));
});

main()
  .then(async (mode) => {
    if (mode === 'full') {
      try {
        const left = await cleanupReservations();
        if (left.length) log('WARN: 仍有未释放的新预约，请手动清理: ' + left.join(','));
      } catch (e) {
        log('cleanup error: ' + (e && e.message));
      }
    }
    finish(mode || 'full');
  })
  .catch(async (e) => {
    log('FATAL: ' + (e && (e.stack || e.message)));
    try { await cleanupReservations(); } catch (err) { log('cleanup error: ' + (err && err.message)); }
    finish('fatal');
  });
