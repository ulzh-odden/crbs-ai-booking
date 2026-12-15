/* =====================================================================
   ai.js —— 智能助手页（比赛版 AI 原生增强）
   ---------------------------------------------------------------------
   4 个区块：
     ① 自然语言预约：POST /api/ai/parse-reservation → 候选单选 → UI.openModal 二次确认
                     → POST /api/reservations；1004 冲突 → POST /api/ai/alternatives
     ② 智能推荐：    POST /api/ai/recommend → 推荐卡片 → 二次确认后提交
     ③ 规则问答：    POST /api/ai/qa（匿名可用）
     ④ 高峰提醒：    GET  /api/ai/peak（匿名可用）
   顶部：GET /api/ai/status（匿名）显示「本地智能（规则）/ 大模型增强」。
   ---------------------------------------------------------------------
   安全约定：
     · 所有来自 AI / 后端的文本均经 UI.escapeHtml 转义后才拼入 innerHTML；
     · AI 解析结果绝不自动提交：必须点「确认预约 / 预约这个 / 改约这个」→ 弹窗确认 → 才 POST；
     · 未登录时允许浏览、问答、高峰；解析 / 推荐 / 预约前引导登录（login.html?redirect=ai-assistant.html）。
   ===================================================================== */

(function () {
  'use strict';

  var $ = function (selector, scope) {
    return UI.$(selector, scope);
  };
  var $$ = function (selector, scope) {
    return UI.$all(selector, scope);
  };

  var state = {
    user: null,
    parse: { text: '', data: null },
    recommend: { data: null },
    peak: { seq: 0, loaded: false }
  };

  var MISSING_TEXT = {
    date: '日期',
    room_type: '场地类型',
    people: '人数',
    period: '时段',
    slot: '时段'
  };

  var DEGRADED_TEXT = {
    no_api_key: '未配置 API Key',
    llm_timeout: '大模型超时',
    llm_error: '大模型调用失败',
    llm_invalid_output: '大模型输出不合法'
  };

  /* ---------------- 小工具 ---------------- */
  function esc(value) {
    return UI.escapeHtml(value);
  }

  function asArray(value) {
    return Array.isArray(value) ? value : [];
  }

  function text(value, fallback) {
    if (value === null || value === undefined || value === '') {
      return fallback === undefined ? '' : fallback;
    }
    return String(value);
  }

  function setBusy(btn, busy, idleText) {
    if (!btn) {
      return;
    }
    btn.disabled = !!busy;
    btn.textContent = busy ? '处理中…' : idleText;
  }

  function peakClass(label) {
    if (label === '紧张') {
      return 'is-tight';
    }
    if (label === '较忙') {
      return 'is-busy';
    }
    if (label === '空闲') {
      return 'is-free';
    }
    return '';
  }

  function degradedText(reason) {
    if (!reason) {
      return '本地规则';
    }
    return DEGRADED_TEXT[reason] || String(reason);
  }

  function sourceText(source, degraded, degradedReason) {
    var base = source === 'llm' ? '大模型增强（LLM）' : '本地规则（local）';
    if (degraded) {
      base += ' · 已降级：' + degradedText(degradedReason);
    }
    return esc(base);
  }

  function sourceBadge(source, degraded, degradedReason) {
    var html = '';
    if (source === 'llm') {
      html += '<span class="badge ai-badge-llm">大模型增强</span>';
    } else {
      html += '<span class="badge badge-role">本地规则</span>';
    }
    if (degraded) {
      html += '<span class="badge badge-pending">已降级：' + esc(degradedText(degradedReason)) + '</span>';
    }
    return html;
  }

  function dateText(date) {
    if (!date) {
      return '—';
    }
    var day = UI.dayLabel(date);
    return date + (day ? '（' + day + '）' : '');
  }

  function peopleText(people) {
    if (people === null || people === undefined || people === '') {
      return '未指定';
    }
    return esc(people) + ' 人';
  }

  function slotIdsText(ids) {
    var list = asArray(ids);
    if (!list.length) {
      return '';
    }
    return list.map(function (id) {
      var slot = Store.slots.getCached(id);
      return slot ? UI.slotRange(slot.start_time, slot.end_time) : ('#' + id);
    }).join('、');
  }

  function periodText(u) {
    var parts = [];
    if (u && u.period) {
      parts.push(String(u.period));
    }
    if (u && asArray(u.slot_ids).length) {
      parts.push(slotIdsText(u.slot_ids));
    }
    return parts.join(' · ');
  }

  function errorNotice(title, message) {
    return '<div class="ai-notice is-warn"><strong>' + esc(title) + '：</strong>' + esc(message) + '</div>';
  }

  function aiField(label, valueHtml) {
    return '<div class="ai-field"><dt>' + esc(label) + '</dt><dd>' + valueHtml + '</dd></div>';
  }

  function noticeList(title, list, kind) {
    var items = asArray(list);
    if (!items.length) {
      return '';
    }
    return '<div class="ai-notice ' + (kind || 'is-warn') + '"><strong>' + esc(title) + '：</strong><ul>' +
      items.map(function (item) {
        return '<li>' + esc(item) + '</li>';
      }).join('') + '</ul></div>';
  }

  /* ---------------- 登录引导 ---------------- */
  function ensureLogin(actionText) {
    var user = Store.session.get();
    if (user) {
      return user;
    }
    UI.openModal({
      title: '请先登录',
      okText: '去登录',
      cancelText: '再看看',
      bodyHtml: '<p>「' + esc(actionText) + '」需要登录后使用；规则问答与高峰提醒无需登录即可体验。</p>' +
        '<p class="text-xs text-muted mt-2">登录成功后会回到智能助手页；未登录时不会提交任何预约。</p>',
      onConfirm: function () {
        window.location.href = 'login.html?redirect=' + encodeURIComponent('ai-assistant.html');
        return true;
      }
    });
    return null;
  }

  function renderLoginTip() {
    var host = $('#ai-login-tip');
    if (!host) {
      return;
    }
    var user = Store.session.get();
    if (user) {
      host.hidden = true;
      host.innerHTML = '';
      return;
    }
    host.hidden = false;
    host.innerHTML =
      '<span class="ai-login-text">当前未登录：可浏览页面、规则问答与高峰提醒；自然语言预约与智能推荐需要登录。登录后自动回到本页。</span>' +
      '<a class="btn btn-sm btn-primary" href="login.html?redirect=' + encodeURIComponent('ai-assistant.html') + '">去登录</a>';
  }

  /* ---------------- 顶部：AI 模式状态（AI-01） ---------------- */
  async function loadStatus() {
    var badge = $('#ai-mode-badge');
    var note = $('#ai-mode-note');
    try {
      var data = await Api.get('/api/ai/status', { skipAuthRedirect: true });
      var llm = !!data && (data.mode === 'llm' || data.llm_enabled === true);
      if (llm) {
        if (badge) {
          badge.className = 'ai-mode-badge is-llm';
          badge.textContent = '大模型增强';
        }
        if (note) {
          note.textContent = '当前由大模型（' + text(data.provider, 'LLM') +
            (data.model ? ' · ' + data.model : '') +
            '）增强解析与问答；推荐 / 冲突替代 / 高峰提醒始终本地计算。无 API Key 时自动降级本地规则。';
        }
      } else {
        if (badge) {
          badge.className = 'ai-mode-badge is-local';
          badge.textContent = '本地智能（规则）';
        }
        if (note) {
          note.textContent = '当前使用本地规则智能（' + text(data && data.provider, 'local-rules') +
            '）；无 API Key 时自动降级本地规则，全部功能可用。';
        }
      }
    } catch (err) {
      if (badge) {
        badge.className = 'ai-mode-badge is-unknown';
        badge.textContent = '智能模式未知';
      }
      if (note) {
        note.textContent = '暂时无法获取 AI 状态（' + ((err && err.message) || '服务未就绪') +
          '）；无 API Key 时自动降级本地规则。';
      }
    }
  }

  /* =====================================================================
     ① 自然语言预约
     ===================================================================== */
  function fillParseExample(value) {
    var input = $('#ai-text');
    if (!input) {
      return;
    }
    input.value = value || '';
    input.focus();
  }

  async function handleParse() {
    if (!ensureLogin('自然语言预约')) {
      return;
    }
    var input = $('#ai-text');
    var value = input ? input.value.replace(/^\s+|\s+$/g, '') : '';
    if (!value) {
      UI.toast('请先输入你的预约需求，例如：帮我约今天下午的自习室，2个人', 'error');
      if (input) {
        input.focus();
      }
      return;
    }
    if (value.length > 300) {
      UI.toast('描述请控制在 300 字以内', 'error');
      return;
    }
    await runParse(value, { silent: false });
  }

  async function runParse(value, options) {
    var opt = options || {};
    var silent = opt.silent === true;
    var btn = $('#btn-parse');
    var host = $('#parse-result');
    if (!silent) {
      setBusy(btn, true, '解析需求');
      if (host) {
        host.innerHTML = '<div class="ai-loading">AI 正在理解你的需求并查找空闲时段…</div>';
      }
      var altHost = $('#parse-alternatives');
      if (altHost) {
        altHost.hidden = true;
        altHost.innerHTML = '';
      }
    }
    try {
      var data = await Api.post('/api/ai/parse-reservation', { text: value });
      state.parse.text = value;
      state.parse.data = data || null;
      renderParseResult(state.parse.data);
    } catch (err) {
      if (err && err.code === 1002) {
        return;
      }
      if (!silent) {
        state.parse.data = null;
        if (host) {
          host.innerHTML = errorNotice('解析失败', (err && err.message) || 'AI 解析服务暂不可用，请稍后重试。');
        }
        UI.toast((err && err.message) || '解析失败，请稍后重试', 'error');
      }
    } finally {
      if (!silent) {
        setBusy(btn, false, '解析需求');
      }
    }
  }

  function candidateHtml(c, index) {
    var cdate = c.date || c.slot_date || '';
    return '<label class="ai-cand" data-candidate-index="' + index + '">' +
        '<input type="radio" name="ai-candidate" value="' + index + '" data-candidate-index="' + index + '"' +
          (index === 0 ? ' checked' : '') + '>' +
        '<span class="ai-cand-main">' +
          '<span class="ai-cand-title">' + esc(c.room_name) +
            (c.room_type ? ' <span class="ai-tag">' + esc(c.room_type) + '</span>' : '') +
          '</span>' +
          '<span class="ai-cand-meta">' + esc(text(c.room_location, '—')) + ' · 容量 ' + esc(text(c.capacity, '—')) + ' 人</span>' +
          '<span class="ai-cand-time">' + esc(dateText(cdate)) + ' ' +
            esc(UI.slotRange(c.slot_start_time, c.slot_end_time)) + '</span>' +
          (c.reason ? '<span class="ai-cand-reason">' + esc(c.reason) + '</span>' : '') +
        '</span>' +
      '</label>';
  }

  function optionsHtml(options) {
    var opt = options || {};
    var groups = '';
    var roomTypes = asArray(opt.room_types);
    if (roomTypes.length) {
      groups += '<div class="ai-opt-group"><span class="ai-opt-label">场地类型</span><span class="ai-opt-chips">' +
        roomTypes.map(function (t) {
          return '<span class="ai-tag">' + esc(t) + '</span>';
        }).join('') + '</span></div>';
    }
    var dates = asArray(opt.dates);
    if (dates.length) {
      groups += '<div class="ai-opt-group"><span class="ai-opt-label">日期</span><span class="ai-opt-chips">' +
        dates.map(function (d) {
          return '<span class="ai-tag">' + esc(dateText(d)) + '</span>';
        }).join('') + '</span></div>';
    }
    var slots = asArray(opt.slots);
    if (slots.length) {
      groups += '<div class="ai-opt-group"><span class="ai-opt-label">时段</span><span class="ai-opt-chips">' +
        slots.map(function (s) {
          return '<span class="ai-tag">' + esc(UI.slotRange(s.start_time, s.end_time)) + '</span>';
        }).join('') + '</span></div>';
    }
    if (!groups) {
      return '';
    }
    return '<div class="ai-options" id="ai-parse-options"><div class="ai-subtitle">可选条件（可据此调整描述后重新解析）</div>' +
      groups + '</div>';
  }

  function syncCandidateSelection() {
    var checked = document.querySelector('input[name="ai-candidate"]:checked');
    var selectedLabel = checked && typeof checked.closest === 'function' ? checked.closest('.ai-cand') : null;
    $$('.ai-cand').forEach(function (label) {
      if (label === selectedLabel) {
        label.classList.add('is-selected');
      } else {
        label.classList.remove('is-selected');
      }
    });
  }

  function syncConfirmButton() {
    var btn = $('#btn-confirm-parse');
    if (!btn) {
      return;
    }
    btn.disabled = !document.querySelector('input[name="ai-candidate"]:checked');
  }

  function renderParseResult(data) {
    var host = $('#parse-result');
    if (!host) {
      return;
    }
    var altHost = $('#parse-alternatives');
    if (altHost) {
      altHost.hidden = true;
      altHost.innerHTML = '';
    }
    if (!data || typeof data !== 'object') {
      host.innerHTML = errorNotice('解析失败', '未获得有效的解析结果，请稍后重试。');
      return;
    }

    var u = data.understanding || {};
    var missing = asArray(data.missing);
    var warnings = asArray(data.warnings);
    var candidates = asArray(data.candidates);
    var html = '';

    html += '<div class="ai-result-head">' +
        '<div class="ai-result-title">AI 理解结果</div>' +
        '<div class="ai-badges">' + sourceBadge(data.source, data.degraded, data.degraded_reason) + '</div>' +
      '</div>';

    /* 理解结果：场地类型 / 人数 / 日期 / 时段 / 来源 */
    var roomTypeHtml;
    if (u.room_type) {
      roomTypeHtml = esc(u.room_type);
    } else if (u.room_keyword) {
      roomTypeHtml = '未识别（关键词「' + esc(u.room_keyword) + '」）';
    } else {
      roomTypeHtml = '未指定';
    }
    var day = u.date ? UI.dayLabel(u.date) : '';
    var dateHtml = u.date
      ? esc(dateText(u.date)) + (u.date_text && u.date_text !== day
          ? ' <span class="text-muted text-xs">（表述：' + esc(u.date_text) + '）</span>'
          : '')
      : '未指定';
    var periodHtml = periodText(u);
    var durationHtml = '';
    if (u.duration_hours !== null && u.duration_hours !== undefined && u.duration_hours !== '') {
      durationHtml = aiField('时长', esc(u.duration_hours) + ' 小时');
    }
    html += '<dl class="ai-understand">' +
        aiField('意图', u.intent && u.intent !== 'reserve' ? esc(u.intent) : '预约场地') +
        aiField('场地类型', roomTypeHtml) +
        aiField('人数', peopleText(u.people)) +
        aiField('日期', dateHtml) +
        aiField('时段', periodHtml ? esc(periodHtml) : '未指定') +
        durationHtml +
        aiField('来源', sourceText(data.source, data.degraded, data.degraded_reason)) +
      '</dl>';

    if (missing.length) {
      html += '<div class="ai-notice is-warn"><strong>还缺少：</strong>' +
        esc(missing.map(function (m) {
          return MISSING_TEXT[m] || m;
        }).join('、')) +
        '<span class="text-muted">。可补充描述后重新解析，或参考下方候选条件调整。</span></div>';
    }
    if (warnings.length) {
      html += noticeList('提醒', warnings, 'is-warn');
    }
    if (data.follow_up && candidates.length) {
      html += '<div class="ai-notice is-info"><strong>AI 追问：</strong>' + esc(data.follow_up) + '</div>';
    }

    var needOptions = candidates.length === 0 || missing.length > 0 || !!data.follow_up;
    if (needOptions) {
      html += optionsHtml(data.options);
    }

    if (candidates.length) {
      html += '<div class="ai-result-head">' +
          '<div class="ai-subtitle">候选方案 <span class="text-muted text-xs">（共 ' + candidates.length +
            ' 个，单选后点击「确认预约」）</span></div>' +
          '<span class="text-xs text-muted">候选仅来自库内真实空闲时段</span>' +
        '</div>' +
        '<div class="ai-candidates" id="ai-candidates">' +
          candidates.map(function (c, i) {
            return candidateHtml(c, i);
          }).join('') +
        '</div>' +
        '<div class="ai-confirm-bar">' +
          '<button class="btn btn-primary" type="button" id="btn-confirm-parse">确认预约</button>' +
          '<span class="text-xs text-muted">点击后会弹出确认框，确认后才调用 POST /api/reservations；AI 不会自动提交。</span>' +
        '</div>';
    } else {
      html += '<div class="ai-notice is-warn"><strong>暂无可用候选：</strong>' +
        esc(data.follow_up || '当前条件下没有可预约的空闲时段，请调整日期、时段或人数后重新解析。') +
        '</div>';
    }

    host.innerHTML = html;
    syncCandidateSelection();
    syncConfirmButton();
  }

  function handleCandidateConfirm() {
    var data = state.parse.data;
    var candidates = data ? asArray(data.candidates) : [];
    var checked = document.querySelector('input[name="ai-candidate"]:checked');
    var idx = checked ? parseInt(checked.value, 10) : -1;
    var c = idx >= 0 ? candidates[idx] : null;
    if (!c) {
      UI.toast('请先选择一个候选方案', 'error');
      return;
    }
    openBookingConfirm({
      room_id: c.room_id,
      room_name: c.room_name,
      room_type: c.room_type || '',
      room_location: c.room_location || '',
      capacity: c.capacity,
      slot_date: c.date || c.slot_date || '',
      slot_id: c.slot_id,
      slot_start_time: c.slot_start_time,
      slot_end_time: c.slot_end_time,
      people: data.understanding ? data.understanding.people : null,
      host: 'parse',
      origin: 'candidate'
    });
  }

  /* =====================================================================
     预约提交（二次确认后）：解析候选 / 推荐卡片 / 冲突替代 共用
     ===================================================================== */
  function bookAttrs(booking) {
    var attrs = {
      'data-book-room': booking.room_id,
      'data-book-date': booking.slot_date,
      'data-book-slot': booking.slot_id,
      'data-book-name': booking.room_name,
      'data-book-type': booking.room_type || '',
      'data-book-location': booking.room_location || '',
      'data-book-capacity': booking.capacity === null || booking.capacity === undefined ? '' : booking.capacity,
      'data-book-start': booking.slot_start_time || '',
      'data-book-end': booking.slot_end_time || '',
      'data-book-people': booking.people === null || booking.people === undefined ? '' : booking.people,
      'data-book-host': booking.host || 'parse',
      'data-book-origin': booking.origin || 'alt'
    };
    return Object.keys(attrs).map(function (key) {
      return ' ' + key + '="' + esc(attrs[key]) + '"';
    }).join('');
  }

  function readBooking(btn) {
    var room = Number(btn.getAttribute('data-book-room'));
    var slot = Number(btn.getAttribute('data-book-slot'));
    var date = btn.getAttribute('data-book-date') || '';
    if (!room || !slot || !date) {
      return null;
    }
    var capRaw = btn.getAttribute('data-book-capacity');
    var peopleRaw = btn.getAttribute('data-book-people');
    return {
      room_id: room,
      room_name: btn.getAttribute('data-book-name') || '',
      room_type: btn.getAttribute('data-book-type') || '',
      room_location: btn.getAttribute('data-book-location') || '',
      capacity: capRaw === null || capRaw === '' ? null : Number(capRaw),
      slot_date: date,
      slot_id: slot,
      slot_start_time: btn.getAttribute('data-book-start') || '',
      slot_end_time: btn.getAttribute('data-book-end') || '',
      people: peopleRaw === null || peopleRaw === '' ? null : Number(peopleRaw),
      host: btn.getAttribute('data-book-host') || 'parse',
      origin: btn.getAttribute('data-book-origin') || 'alt'
    };
  }

  function confirmBodyHtml(booking, user) {
    var peopleHtml = booking.people === null || booking.people === undefined || booking.people === ''
      ? '未指定（以场地容量为准）'
      : esc(booking.people) + ' 人';
    var capacityHtml = booking.capacity === null || booking.capacity === undefined || booking.capacity === ''
      ? ''
      : '<dt>容量</dt><dd>' + esc(booking.capacity) + ' 人</dd>';
    return '<dl>' +
        '<dt>场地</dt><dd>' + esc(booking.room_name || '') +
          (booking.room_type ? ' <span class="ai-tag">' + esc(booking.room_type) + '</span>' : '') + '</dd>' +
        '<dt>位置</dt><dd>' + esc(text(booking.room_location, '—')) + '</dd>' +
        '<dt>日期</dt><dd>' + esc(dateText(booking.slot_date)) + '</dd>' +
        '<dt>时段</dt><dd>' + esc(UI.slotRange(booking.slot_start_time, booking.slot_end_time)) + '</dd>' +
        '<dt>人数</dt><dd>' + peopleHtml + '</dd>' +
        capacityHtml +
        '<dt>预约人</dt><dd>' + esc(user.real_name) + '（' + esc(user.student_no || '') + '）</dd>' +
      '</dl>' +
      '<p class="text-xs text-muted mt-4">提交后状态为「待审批」，该时段立即被占用；管理员审批通过后生效。' +
      'AI 解析结果不会自动提交，需你在这里确认。</p>';
  }

  function openBookingConfirm(booking) {
    var user = ensureLogin('预约提交');
    if (!user) {
      return;
    }
    if (user.role !== 'STUDENT') {
      UI.toast('管理员账号不参与预约，请使用学生账号', 'error');
      return;
    }
    if (!booking || !booking.room_id || !booking.slot_date || !booking.slot_id) {
      UI.toast('预约信息不完整，请重新解析或推荐', 'error');
      return;
    }
    UI.openModal({
      title: '确认预约',
      okText: '确认预约',
      bodyHtml: confirmBodyHtml(booking, user),
      onConfirm: async function () {
        await submitBooking(booking);
        return true;
      }
    });
  }

  async function submitBooking(booking) {
    var user = Store.session.get();
    if (!user) {
      ensureLogin('预约提交');
      return;
    }
    if (user.role !== 'STUDENT') {
      UI.toast('管理员账号不参与预约，请使用学生账号', 'error');
      return;
    }
    var result;
    try {
      result = await Store.reservations.create({
        roomId: booking.room_id,
        slotDate: booking.slot_date,
        slotId: booking.slot_id
      });
    } catch (err) {
      UI.toast((err && err.message) || '预约提交失败，请稍后重试', 'error');
      return;
    }
    if (result && result.ok) {
      UI.toast(result.message || '预约已提交，等待管理员审批', 'success');
      await refreshAfterBooking(booking);
      return;
    }
    if (result && result.code === 1002) {
      return;
    }
    UI.toast((result && result.message) || '预约提交失败，请稍后重试', 'error');
    if (result && result.code === 1004) {
      await handleConflict(booking);
    }
  }

  async function refreshAfterBooking(booking) {
    var hostKey = booking.host === 'recommend' ? 'recommend' : 'parse';
    var altHost = hostKey === 'recommend' ? $('#recommend-alternatives') : $('#parse-alternatives');
    if (altHost) {
      altHost.hidden = true;
      altHost.innerHTML = '';
    }
    if (hostKey === 'recommend') {
      await runRecommend({ silent: true });
      return;
    }
    var input = $('#ai-text');
    var value = state.parse.text || (input ? input.value.replace(/^\s+|\s+$/g, '') : '');
    if (value) {
      await runParse(value, { silent: true });
    }
  }

  async function handleConflict(booking) {
    var hostKey = booking.host === 'recommend' ? 'recommend' : 'parse';
    var altHost = hostKey === 'recommend' ? $('#recommend-alternatives') : $('#parse-alternatives');
    if (!altHost) {
      return;
    }
    altHost.hidden = false;
    altHost.innerHTML = '<div class="ai-loading">正在查找可替代的空闲时段…</div>';
    var data;
    try {
      data = await Api.post('/api/ai/alternatives', {
        room_id: Number(booking.room_id),
        slot_date: booking.slot_date,
        slot_id: Number(booking.slot_id)
      });
    } catch (err) {
      if (err && err.code === 1002) {
        return;
      }
      altHost.innerHTML = errorNotice('替代方案查询失败', (err && err.message) || '请稍后重试。');
      return;
    }
    renderAlternatives(altHost, data, { host: hostKey, people: booking.people });
    if (typeof altHost.scrollIntoView === 'function') {
      try {
        altHost.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
      } catch (e) {
        /* 老浏览器忽略平滑滚动参数即可 */
      }
    }
  }

  function altItemHtml(item, ctx) {
    var date = item.slot_date || item.date || '';
    var booking = {
      room_id: item.room_id,
      room_name: item.room_name,
      room_type: item.room_type || '',
      room_location: item.room_location || '',
      capacity: item.capacity,
      slot_date: date,
      slot_id: item.slot_id,
      slot_start_time: item.slot_start_time,
      slot_end_time: item.slot_end_time,
      people: ctx.people,
      host: ctx.host,
      origin: 'alt'
    };
    return '<div class="ai-alt-item">' +
        '<div class="ai-alt-info">' +
          '<div class="ai-alt-name">' + esc(item.room_name) +
            (item.room_type ? ' <span class="ai-tag">' + esc(item.room_type) + '</span>' : '') +
          '</div>' +
          '<div class="ai-alt-meta">' + esc(text(item.room_location, '—')) + ' · 容量 ' + esc(text(item.capacity, '—')) + ' 人</div>' +
          '<div class="ai-alt-meta">' + esc(dateText(date)) + ' ' + esc(UI.slotRange(item.slot_start_time, item.slot_end_time)) + '</div>' +
          (item.reason ? '<div class="ai-alt-reason">' + esc(item.reason) + '</div>' : '') +
        '</div>' +
        '<button class="btn btn-sm btn-primary" type="button"' + bookAttrs(booking) + '>改约这个</button>' +
      '</div>';
  }

  function renderAlternatives(host, data, ctx) {
    var d = data || {};
    var conflict = d.conflict || {};
    var groups = [
      { title: '同场地相邻空档', items: asArray(d.same_room_other_slots) },
      { title: '其他场地同时段', items: asArray(d.other_rooms_same_slot) },
      { title: '其他场地相邻时段', items: asArray(d.other_rooms_other_slots) }
    ];
    var total = groups.reduce(function (n, g) {
      return n + g.items.length;
    }, 0);
    var warnings = asArray(d.warnings);
    var isNone = conflict.reason === 'NONE';
    var html = '<div class="ai-alt-head">' +
        '<div class="ai-result-title">冲突替代方案</div>' +
        '<span class="ai-tag ' + (isNone ? 'is-free' : 'is-tight') + '">' +
          esc(conflict.reason_text || (isNone ? '该时段当前可预约' : '该时段已被预约')) + '</span>' +
      '</div>';
    if (conflict.room_name || conflict.slot_date) {
      html += '<p class="ai-alt-summary">原预约：' + esc(conflict.room_name || '') + ' · ' +
        esc(dateText(conflict.slot_date || '')) + ' ' +
        esc(UI.slotRange(conflict.slot_start_time, conflict.slot_end_time)) + '</p>';
    }
    if (d.summary && (total > 0 || isNone)) {
      html += '<p class="ai-alt-summary">' + esc(d.summary) + '</p>';
    }
    if (warnings.length) {
      html += noticeList('提示', warnings, 'is-warn');
    }
    if (isNone && conflict.room_id) {
      html += '<div class="ai-notice is-info">该时段当前已可预约，可直接重试。</div>' +
        '<div class="ai-alt-item">' +
          '<div class="ai-alt-info">' +
            '<div class="ai-alt-name">' + esc(text(conflict.room_name, '原时段')) + '</div>' +
            '<div class="ai-alt-meta">' + esc(dateText(conflict.slot_date || '')) + ' ' +
              esc(UI.slotRange(conflict.slot_start_time, conflict.slot_end_time)) + '</div>' +
          '</div>' +
          '<button class="btn btn-sm btn-primary" type="button"' + bookAttrs({
            room_id: conflict.room_id,
            room_name: conflict.room_name,
            room_type: '',
            room_location: '',
            capacity: null,
            slot_date: conflict.slot_date,
            slot_id: conflict.slot_id,
            slot_start_time: conflict.slot_start_time,
            slot_end_time: conflict.slot_end_time,
            people: ctx.people,
            host: ctx.host,
            origin: 'alt'
          }) + '>重新预约原时段</button>' +
        '</div>';
    }
    if (!total && !isNone) {
      html += '<div class="ai-notice is-warn"><strong>暂无替代时段：</strong>' +
        esc(d.summary || '当前没有可替代的空闲时段，请更换日期或场地；也可用一句话重新解析需求。') + '</div>';
    }
    groups.forEach(function (group) {
      if (!group.items.length) {
        return;
      }
      html += '<div class="ai-alt-group">' +
          '<div class="ai-alt-group-title">' + esc(group.title) +
            ' <span class="text-muted text-xs">（' + group.items.length + ' 个）</span></div>' +
          group.items.map(function (item) {
            return altItemHtml(item, ctx);
          }).join('') +
        '</div>';
    });
    host.hidden = false;
    host.innerHTML = html;
  }

  /* =====================================================================
     ② 智能推荐
     ===================================================================== */
  function buildRecommendPayload() {
    var payload = {};
    var dateEl = $('#rec-date');
    var typeEl = $('#rec-room-type');
    var peopleEl = $('#rec-people');
    var periodEl = $('#rec-period');
    if (dateEl && dateEl.value) {
      payload.date = dateEl.value;
    }
    if (typeEl && typeEl.value) {
      payload.room_type = typeEl.value;
    }
    if (periodEl && periodEl.value) {
      payload.period = periodEl.value;
    }
    if (peopleEl) {
      var raw = String(peopleEl.value || '').replace(/^\s+|\s+$/g, '');
      if (raw !== '') {
        var n = Number(raw);
        if (!isFinite(n) || Math.floor(n) !== n || n < 1) {
          UI.toast('人数需为大于 0 的整数', 'error');
          return null;
        }
        payload.people = n;
      }
    }
    return payload;
  }

  async function handleRecommend() {
    if (!ensureLogin('智能推荐')) {
      return;
    }
    var payload = buildRecommendPayload();
    if (!payload) {
      return;
    }
    await runRecommend({ silent: false, payload: payload });
  }

  async function runRecommend(options) {
    var opt = options || {};
    var silent = opt.silent === true;
    if (!Store.session.get()) {
      return;
    }
    var payload = opt.payload || buildRecommendPayload();
    if (!payload) {
      return;
    }
    var btn = $('#btn-recommend');
    var host = $('#recommend-result');
    if (!silent) {
      setBusy(btn, true, '获取推荐');
      if (host) {
        host.innerHTML = '<div class="ai-loading">正在从真实空闲时段中筛选并评分…</div>';
      }
      var altHost = $('#recommend-alternatives');
      if (altHost) {
        altHost.hidden = true;
        altHost.innerHTML = '';
      }
    }
    try {
      var data = await Api.post('/api/ai/recommend', payload);
      state.recommend.data = data || null;
      renderRecommend(data);
    } catch (err) {
      if (err && err.code === 1002) {
        return;
      }
      if (!silent) {
        state.recommend.data = null;
        if (host) {
          host.innerHTML = errorNotice('推荐失败', (err && err.message) || '智能推荐服务暂不可用，请稍后重试。');
        }
        UI.toast((err && err.message) || '推荐失败，请稍后重试', 'error');
      }
    } finally {
      if (!silent) {
        setBusy(btn, false, '获取推荐');
      }
    }
  }

  function recCardHtml(r, index, data) {
    var reasons = asArray(r.reasons);
    var date = r.date || r.slot_date || (data && data.date) || (data && data.query && data.query.date) || '';
    var people = data && data.query && data.query.people !== undefined ? data.query.people : null;
    var booking = {
      room_id: r.room_id,
      room_name: r.room_name,
      room_type: r.room_type || '',
      room_location: r.room_location || '',
      capacity: r.capacity,
      slot_date: date,
      slot_id: r.slot_id,
      slot_start_time: r.slot_start_time,
      slot_end_time: r.slot_end_time,
      people: people,
      host: 'recommend',
      origin: 'rec'
    };
    var peak = r.peak_label || '';
    return '<div class="ai-rec" data-rec-room="' + esc(r.room_id) + '" data-rec-slot="' + esc(r.slot_id) + '">' +
        '<div class="ai-rec-head">' +
          '<span class="ai-rec-rank">#' + esc(r.rank || (index + 1)) + '</span>' +
          '<span class="ai-rec-name">' + esc(r.room_name) + '</span>' +
          (r.room_type ? '<span class="ai-tag">' + esc(r.room_type) + '</span>' : '') +
          (peak ? '<span class="ai-tag ' + peakClass(peak) + '">' + esc(peak) + '</span>' : '') +
          '<span class="ai-rec-score">评分 <strong>' + esc(text(r.score, '—')) + '</strong></span>' +
        '</div>' +
        '<div class="ai-rec-meta">' + esc(text(r.room_location, '—')) + ' · 容量 ' + esc(text(r.capacity, '—')) + ' 人</div>' +
        '<div class="ai-rec-time">' + esc(dateText(date)) + ' ' +
          esc(UI.slotRange(r.slot_start_time, r.slot_end_time)) + '</div>' +
        (reasons.length
          ? '<ul class="ai-reasons">' + reasons.map(function (x) {
              return '<li>' + esc(x) + '</li>';
            }).join('') + '</ul>'
          : '') +
        '<div class="ai-rec-foot">' +
          '<span class="text-xs text-muted">推荐仅供参考，提交时后端会再次校验占用</span>' +
          '<button class="btn btn-sm btn-primary" type="button"' + bookAttrs(booking) + '>预约这个</button>' +
        '</div>' +
      '</div>';
  }

  function renderRecommend(data) {
    var host = $('#recommend-result');
    if (!host) {
      return;
    }
    var altHost = $('#recommend-alternatives');
    if (altHost) {
      altHost.hidden = true;
      altHost.innerHTML = '';
    }
    if (!data || typeof data !== 'object') {
      host.innerHTML = errorNotice('推荐失败', '未获得有效的推荐结果，请稍后重试。');
      return;
    }
    var recs = asArray(data.recommendations);
    var warnings = asArray(data.warnings);
    var html = '<div class="ai-result-head">' +
        '<div class="ai-result-title">推荐结果</div>' +
        '<div class="ai-badges">' + sourceBadge(data.source, data.degraded, data.degraded_reason) + '</div>' +
      '</div>';
    if (data.summary) {
      html += '<p class="ai-summary">' + esc(data.summary) + '</p>';
    }
    html += noticeList('提醒', warnings, 'is-warn');
    if (!recs.length) {
      html += '<div class="empty ai-empty">' +
          '<div class="empty-icon">◎</div>' +
          '<p>当前条件下没有可推荐的时段</p>' +
          '<p class="text-sm text-muted mt-2">可以放宽场地类型、人数或时段后重试；也可以查看下方高峰提醒，选择占用率较低的时段错峰预约。</p>' +
        '</div>';
    } else {
      html += '<div class="ai-recs">' + recs.map(function (r, i) {
        return recCardHtml(r, i, data);
      }).join('') + '</div>';
    }
    host.innerHTML = html;
  }

  /* =====================================================================
     ③ 规则问答
     ===================================================================== */
  function scoreText(score) {
    if (typeof score !== 'number' || !isFinite(score)) {
      return '';
    }
    return score.toFixed(2);
  }

  function renderQa(question, data) {
    var host = $('#qa-result');
    if (!host) {
      return;
    }
    var d = data || {};
    var matched = asArray(d.matched);
    var suggestions = asArray(d.suggestions);
    var answer = text(d.answer, '暂无回答');
    var html = '<div class="ai-qa-card">' +
        '<div class="ai-qa-q"><span class="ai-qa-q-label">你问：</span>' + esc(question) + '</div>' +
        '<div class="ai-result-head">' +
          '<div class="ai-result-title">回答</div>' +
          '<div class="ai-badges">' + sourceBadge(d.source, d.degraded, d.degraded_reason) + '</div>' +
        '</div>' +
        '<div class="ai-answer">' + esc(answer).replace(/\n/g, '<br>') + '</div>';

    if (matched.length) {
      html += '<div class="ai-matched">' +
          '<div class="ai-subtitle">依据 / 出处</div>' +
          '<ul>' + matched.map(function (m) {
            var score = scoreText(m.score);
            return '<li>' +
                '<span class="ai-matched-q">' + esc(text(m.question, m.id || 'FAQ 条目')) + '</span>' +
                (m.source ? '<span class="ai-matched-src">出处：' + esc(m.source) + '</span>' : '') +
                (score ? '<span class="ai-matched-score">相关度 ' + esc(score) + '</span>' : '') +
              '</li>';
          }).join('') + '</ul>' +
        '</div>';
    } else {
      html += '<p class="text-xs text-muted mt-2">未在规则问答库中匹配到相关条目，可点击下方推荐问题或换个说法再问。</p>';
    }

    if (suggestions.length) {
      html += '<div class="ai-suggest">' +
          '<div class="ai-subtitle">' + (matched.length ? '还可以问' : '推荐问题') + '</div>' +
          '<div class="ai-examples">' + suggestions.map(function (s) {
            return '<button class="chip" type="button" data-qa-suggest="' + esc(s) + '">' + esc(s) + '</button>';
          }).join('') + '</div>' +
        '</div>';
    }
    html += '</div>';
    host.innerHTML = html;
  }

  async function askQuestion(question) {
    var q = (question || '').replace(/^\s+|\s+$/g, '');
    if (!q) {
      UI.toast('请输入你想问的问题', 'error');
      var input = $('#qa-question');
      if (input) {
        input.focus();
      }
      return;
    }
    if (q.length > 300) {
      UI.toast('问题请控制在 300 字以内', 'error');
      return;
    }
    var btn = $('#btn-qa');
    var host = $('#qa-result');
    setBusy(btn, true, '提问');
    if (host) {
      host.innerHTML = '<div class="ai-loading">正在检索规则问答库…</div>';
    }
    try {
      var data = await Api.post('/api/ai/qa', { question: q }, { skipAuthRedirect: true });
      renderQa(q, data);
    } catch (err) {
      if (host) {
        host.innerHTML = errorNotice('问答失败', (err && err.message) || '问答服务暂不可用，请稍后重试。');
      }
      UI.toast((err && err.message) || '问答失败，请稍后重试', 'error');
    } finally {
      setBusy(btn, false, '提问');
    }
  }

  /* =====================================================================
     ④ 高峰提醒
     ===================================================================== */
  function populateDateSelects() {
    var today = Store.dates.today();
    var tomorrow = Store.dates.tomorrow();
    var recDate = $('#rec-date');
    if (recDate) {
      recDate.innerHTML =
        '<option value="">自动（今天优先，无可约再看明天）</option>' +
        '<option value="' + esc(today) + '">今天 ' + esc(UI.shortDate(today)) + '</option>' +
        '<option value="' + esc(tomorrow) + '">明天 ' + esc(UI.shortDate(tomorrow)) + '</option>';
    }
    var peakDate = $('#peak-date');
    if (peakDate) {
      peakDate.innerHTML =
        '<option value="' + esc(today) + '">今天 ' + esc(UI.shortDate(today)) + '</option>' +
        '<option value="' + esc(tomorrow) + '">明天 ' + esc(UI.shortDate(tomorrow)) + '</option>';
      peakDate.value = today;
    }
  }

  function peakRowHtml(s) {
    var rate = typeof s.rate === 'number' && isFinite(s.rate) ? s.rate : 0;
    var pct = Math.max(0, Math.min(100, Math.round(rate * 100)));
    var label = s.label || '空闲';
    return '<div class="ai-peak-row" data-peak-slot="' + esc(s.slot_id) + '" data-peak-label="' + esc(label) + '">' +
        '<span class="ai-peak-time">' + esc(UI.slotRange(s.start_time, s.end_time)) + '</span>' +
        '<span class="ai-peak-bar"><span class="ai-peak-fill ' + peakClass(label) + '" style="width:' + pct + '%"></span></span>' +
        '<span class="ai-peak-num">' + esc(text(s.occupied, '—')) + ' / ' + esc(text(s.rooms, '—')) + ' · ' + pct + '%</span>' +
        '<span class="ai-peak-state"><span class="ai-tag ' + peakClass(label) + '">' + esc(label) + '</span></span>' +
        '<span class="ai-peak-tip">' + esc(s.tip || '') + '</span>' +
      '</div>';
  }

  function renderPeak(data) {
    var host = $('#peak-result');
    if (!host) {
      return;
    }
    var d = data || {};
    var slots = asArray(d.slots);
    var tips = asArray(d.tips);
    var html = '<div class="ai-result-head">' +
        '<div class="ai-result-title">' + esc(dateText(d.date || '')) + ' 高峰统计</div>' +
        '<div class="ai-badges"><span class="ai-tag">样本 ' +
          esc(d.sample_size === null || d.sample_size === undefined ? '—' : d.sample_size) + ' 条</span></div>' +
      '</div>';
    if (d.disclaimer) {
      html += '<div class="ai-notice is-info"><strong>样本说明：</strong>' + esc(d.disclaimer) + '</div>';
    }
    if (d.weekday_hint) {
      html += '<p class="ai-summary">' + esc(d.weekday_hint) + '</p>';
    }
    if (tips.length) {
      html += '<div class="ai-tips"><div class="ai-subtitle">错峰建议</div><ul>' +
        tips.map(function (t) {
          return '<li>' + esc(t) + '</li>';
        }).join('') + '</ul></div>';
    }
    if (slots.length) {
      html += '<div class="ai-peak-list">' +
          '<div class="ai-peak-row ai-peak-row-head">' +
            '<span>时段</span><span>占用率</span><span>占用 / 场地</span><span>状态</span><span>说明</span>' +
          '</div>' +
          slots.map(peakRowHtml).join('') +
        '</div>';
    } else {
      html += '<div class="empty ai-empty"><p>暂无高峰统计数据</p></div>';
    }
    host.innerHTML = html;
  }

  async function loadPeak(silent) {
    var dateEl = $('#peak-date');
    var date = dateEl && dateEl.value ? dateEl.value : Store.dates.today();
    var seq = ++state.peak.seq;
    var host = $('#peak-result');
    if (host && !state.peak.loaded) {
      host.innerHTML = '<div class="ai-loading">正在加载高峰统计…</div>';
    }
    try {
      var data = await Api.get('/api/ai/peak?date=' + encodeURIComponent(date), { skipAuthRedirect: true });
      if (seq !== state.peak.seq) {
        return;
      }
      state.peak.loaded = true;
      renderPeak(data);
    } catch (err) {
      if (seq !== state.peak.seq) {
        return;
      }
      if (host) {
        host.innerHTML = errorNotice('高峰提醒暂不可用', (err && err.message) || '无法获取高峰统计，请稍后重试。');
      }
      if (!silent) {
        UI.toast((err && err.message) || '高峰提醒加载失败', 'error');
      }
    }
  }

  /* =====================================================================
     事件绑定与初始化
     ===================================================================== */
  function bindEvents() {
    var parseBtn = $('#btn-parse');
    if (parseBtn) {
      parseBtn.addEventListener('click', handleParse);
    }
    var textEl = $('#ai-text');
    if (textEl) {
      textEl.addEventListener('keydown', function (e) {
        if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
          e.preventDefault();
          handleParse();
        }
      });
    }
    var recBtn = $('#btn-recommend');
    if (recBtn) {
      recBtn.addEventListener('click', handleRecommend);
    }
    var recPeople = $('#rec-people');
    if (recPeople) {
      recPeople.addEventListener('keydown', function (e) {
        if (e.key === 'Enter') {
          e.preventDefault();
          handleRecommend();
        }
      });
    }
    var qaForm = $('#qa-form');
    if (qaForm) {
      qaForm.addEventListener('submit', function (e) {
        e.preventDefault();
        var input = $('#qa-question');
        askQuestion(input ? input.value : '');
      });
    }
    var peakDate = $('#peak-date');
    if (peakDate) {
      peakDate.addEventListener('change', function () {
        loadPeak(false);
      });
    }
    var peakBtn = $('#btn-peak-refresh');
    if (peakBtn) {
      peakBtn.addEventListener('click', function () {
        loadPeak(false);
      });
    }

    document.addEventListener('change', function (e) {
      var t = e.target;
      if (t && t.name === 'ai-candidate') {
        syncCandidateSelection();
        syncConfirmButton();
      }
    });

    /* 结果区内容均为动态渲染，统一用事件委托（含冲突替代里的「改约这个」） */
    document.addEventListener('click', function (e) {
      var t = e.target;
      if (!t || typeof t.closest !== 'function') {
        return;
      }
      var example = t.closest('[data-example]');
      if (example) {
        fillParseExample(example.getAttribute('data-example') || '');
        return;
      }
      var qaExample = t.closest('[data-qa-example], [data-qa-suggest]');
      if (qaExample) {
        var q = qaExample.getAttribute('data-qa-example') || qaExample.getAttribute('data-qa-suggest') || '';
        var qInput = $('#qa-question');
        if (qInput) {
          qInput.value = q;
        }
        askQuestion(q);
        return;
      }
      var cand = t.closest('.ai-cand');
      if (cand) {
        var radio = cand.querySelector('input[name="ai-candidate"]');
        if (radio) {
          radio.checked = true;
          syncCandidateSelection();
          syncConfirmButton();
        }
        return;
      }
      var confirmBtn = t.closest('#btn-confirm-parse');
      if (confirmBtn) {
        handleCandidateConfirm();
        return;
      }
      var bookBtn = t.closest('[data-book-room]');
      if (bookBtn) {
        var booking = readBooking(bookBtn);
        if (booking) {
          openBookingConfirm(booking);
        }
      }
    });
  }

  document.addEventListener('DOMContentLoaded', async function () {
    try {
      await Store.init();
    } catch (err) {
      UI.toast((err && err.message) || '后端服务暂不可用', 'error');
    }
    UI.renderHeader('ai');
    UI.renderFooter();
    state.user = Store.session.get();
    renderLoginTip();
    populateDateSelects();
    bindEvents();
    await Promise.all([loadStatus(), loadPeak(true)]);
  });
})();
