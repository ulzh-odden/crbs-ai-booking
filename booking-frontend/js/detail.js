/* =====================================================================
   场地详情页 detail.js（实验十三：矩阵改由后端计算）
   核心区块：日期切换 + 8 格时段矩阵 + 点击预约确认
   矩阵状态 free / taken / mine / expired 由 GET /api/rooms/{roomId}/matrix?date= 返回，
   前端不再拼占用规则；未登录时不请求矩阵（该接口要求登录），只提示先登录。
   ===================================================================== */

(function () {
  'use strict';

  var $ = UI.$;

  var roomId = parseInt(UI.param('id', ''), 10);
  var room = null;
  var currentDate = Store.dates.tomorrow();
  var user = null;
  /* 最近一次矩阵接口结果：确认预约弹窗里取时段信息用 */
  var lastMatrixItems = [];

  /* 比赛版：支持从冲突替代「改约这个」带参跳转（detail.html?id=&date=&slot=）后直接进入确认流程 */
  var jumpDate = UI.param('date', '');
  var jumpSlot = parseInt(UI.param('slot', ''), 10);
  if (isNaN(jumpSlot) || jumpSlot < 1) {
    jumpSlot = 0;
  }
  if (jumpDate && Store.dates.selectable().indexOf(jumpDate) > -1) {
    currentDate = jumpDate;
  }

  /* ---------------- 未找到场地 ---------------- */
  function renderNotFound() {
    document.querySelector('main').innerHTML =
      '<div class="container"><div class="empty">' +
        '<div class="empty-icon">◎</div>' +
        '<p>场地不存在或已下线（id=' + UI.escapeHtml(UI.param('id', '空')) + '）</p>' +
        '<a class="btn btn-primary mt-4" href="index.html">返回场地列表</a>' +
      '</div></div>';
  }

  /* ---------------- 头部信息 ---------------- */
  async function renderRoomInfo() {
    var freeCount = null;
    if (user) {
      try {
        var todayMatrix = await Store.reservations.matrix(room.id, Store.dates.today(), user.id);
        freeCount = todayMatrix.filter(function (item) {
          return item.state === 'free';
        }).length;
      } catch (err) {
        freeCount = null;
      }
    }

    $('#crumb-name').textContent = room.name;
    $('#detail-cover').textContent = room.name.replace(/[^A-Za-z0-9]/g, '') || '场';
    $('#detail-name').textContent = room.name;
    $('#detail-location').textContent = '位置：' + room.location;
    $('#detail-capacity').textContent = room.capacity + ' 人';
    $('#detail-slots').textContent = Store.slots.cached().length + ' 格';
    $('#detail-free').textContent = freeCount === null ? '登录查看' : (freeCount + ' 格');
    $('#detail-desc').textContent = room.description;

    var statusEl = $('#detail-status');
    if (room.status === 'OPEN') {
      statusEl.className = 'badge badge-approved';
      statusEl.textContent = '开放中';
    } else {
      statusEl.className = 'badge badge-cancelled';
      statusEl.textContent = '维护中';
    }
    document.title = room.name + ' · 校园自习室预约';
  }

  /* ---------------- 日期切换 ---------------- */
  function renderDateTabs() {
    var host = $('#date-tabs');
    host.innerHTML = Store.dates.selectable().map(function (date) {
      var active = date === currentDate ? ' is-active' : '';
      return '<button class="chip' + active + '" type="button" data-date="' + date + '">' +
        UI.dayLabel(date) + ' ' + UI.shortDate(date) + '</button>';
    }).join('');

    UI.$all('[data-date]', host).forEach(function (btn) {
      btn.addEventListener('click', function () {
        currentDate = btn.getAttribute('data-date');
        renderDateTabs();
        renderMatrix();
      });
    });
  }

  /* ---------------- 高峰提醒（AI-06：匿名可调；失败静默，不影响预约流程） ---------------- */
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

  async function fetchPeak(date) {
    try {
      /* skipAuthRedirect：高峰提醒是可选增强，即使接口异常也不能触发跳登录、影响旧页面 */
      var data = await Api.get('/api/ai/peak?date=' + encodeURIComponent(date), { skipAuthRedirect: true });
      if (data && Array.isArray(data.slots)) {
        var map = {};
        data.slots.forEach(function (s) {
          map[Number(s.slot_id)] = s;
        });
        return { data: data, map: map };
      }
    } catch (err) {
      /* 静默降级：不显示高峰标签即可 */
    }
    return null;
  }

  function renderPeakBanner(peakInfo, date) {
    var el = $('#peak-banner');
    if (!el) {
      return;
    }
    if (!peakInfo || !peakInfo.data) {
      el.hidden = true;
      el.innerHTML = '';
      return;
    }
    var d = peakInfo.data;
    var tips = Array.isArray(d.tips) ? d.tips : [];
    var slots = Array.isArray(d.slots) ? d.slots : [];
    var busy = slots.filter(function (s) {
      return s.label && s.label !== '空闲';
    });
    var html = '<span class="peak-banner-title">高峰提醒' +
      ' <span class="text-xs text-muted">' + UI.escapeHtml(date) + ' · 样本 ' +
      UI.escapeHtml(d.sample_size === null || d.sample_size === undefined ? '—' : d.sample_size) + ' 条</span></span>';
    if (busy.length) {
      html += '<span class="peak-banner-tags">' + busy.map(function (s) {
        return '<span class="peak-tag ' + peakClass(s.label) + '">' +
          UI.escapeHtml(UI.slotRange(s.start_time, s.end_time)) + ' ' + UI.escapeHtml(s.label) + '</span>';
      }).join('') + '</span>';
    } else {
      html += '<span class="peak-banner-text">当前时段整体空闲，可放心预约。</span>';
    }
    if (tips.length) {
      html += '<span class="peak-banner-tip">' + UI.escapeHtml(tips[0]) + '</span>';
    }
    if (d.disclaimer) {
      html += '<span class="peak-banner-disclaimer">' + UI.escapeHtml(d.disclaimer) + '</span>';
    }
    el.innerHTML = html;
    el.hidden = false;
  }

  /* ---------------- 时段矩阵 ---------------- */
  async function renderMatrix() {
    var host = $('#slot-matrix');
    var date = currentDate;
    var peakPromise = fetchPeak(date);
    var items = [];

    if (!user) {
      /* 契约 API-11 要求登录：未登录时用时段字典占位，点击后引导登录 */
      items = Store.slots.cached().map(function (slot) {
        return { slot: slot, state: 'free', reservation: null };
      });
    } else {
      try {
        items = await Store.reservations.matrix(room.id, date, user.id);
      } catch (err) {
        UI.toast((err && err.message) || '时段加载失败', 'error');
        items = [];
      }
    }
    lastMatrixItems = items;

    /* 高峰提醒与矩阵并行获取；获取失败/接口未就绪时静默忽略 */
    var peakInfo = await peakPromise;
    var peakMap = peakInfo ? peakInfo.map : {};

    host.innerHTML = items.map(function (item) {
      var slot = item.slot;
      var cls = 'slot';
      var stateText = '空闲';
      var title = '点击预约该时段';
      var peakSlot = peakMap[Number(slot.id)];
      var peakLabel = peakSlot && peakSlot.label ? peakSlot.label : '';
      var peakTag = '';

      if (peakLabel && peakLabel !== '空闲') {
        cls += ' has-peak';
        peakTag = '<span class="slot-peak-tag ' + peakClass(peakLabel) + '">' + UI.escapeHtml(peakLabel) + '</span>';
        title += ' · 高峰提醒：' + peakLabel + '（当前占用 ' +
          (peakSlot.occupied === null || peakSlot.occupied === undefined ? '—' : peakSlot.occupied) + '/' +
          (peakSlot.rooms === null || peakSlot.rooms === undefined ? '—' : peakSlot.rooms) + '）';
      }

      if (item.state === 'expired') {
        cls += ' is-expired';
        stateText = '已过期';
        title = '当天该时段已开始，不可预约';
      } else if (item.state === 'unavailable') {
        /* SRS：只能预约当前时间起 24 小时内的时段（非自然日） */
        cls += ' is-unavailable';
        stateText = '超 24 小时';
        title = '超出当前起 24 小时的可预约窗口，请选择更近的时段';
      } else if (item.state === 'taken') {
        cls += ' is-taken';
        stateText = '已被占用';
        title = '该时段已被预约';
      } else if (item.state === 'mine') {
        cls += ' is-mine';
        stateText = '我的预约';
        title = '你已预约该时段（' + UI.statusText(item.reservation.status) + '）';
      } else {
        cls += ' is-free';
      }

      return '<button class="' + cls + '" type="button" data-slot="' + slot.id + '"' +
        ' data-state="' + item.state + '" data-peak="' + UI.escapeHtml(peakLabel) + '"' +
        ' title="' + UI.escapeHtml(title) + '">' +
        '<span class="slot-time">' + UI.slotRange(slot.start_time, slot.end_time) + '</span>' +
        '<span class="slot-state">' + stateText + '</span>' +
        peakTag +
        '</button>';
    }).join('');

    renderPeakBanner(peakInfo, date);

    UI.$all('[data-slot]', host).forEach(function (btn) {
      btn.addEventListener('click', function () {
        var state = btn.getAttribute('data-state');
        if (state === 'free') {
          askConfirm(parseInt(btn.getAttribute('data-slot'), 10));
        } else if (state === 'expired') {
          UI.toast('该时段已开始，请选择后面的时段', 'error');
        } else if (state === 'unavailable') {
          UI.toast('只能预约当前起 24 小时内的时段，请选择更近的日期或时段', 'error');
        } else if (state === 'taken') {
          UI.toast('该时段已被预约，请换一个时段', 'error');
        } else {
          UI.toast('这是你自己的预约，可在「我的预约」中查看或取消', 'success');
        }
      });
    });

    var freeCount = items.filter(function (i) { return i.state === 'free'; }).length;
    var takenCount = items.filter(function (i) { return i.state === 'taken' || i.state === 'mine'; }).length;
    if (!user) {
      $('#matrix-hint').textContent = '未登录：可先查看时段，登录后显示实时占用状态（free / taken / mine / expired / unavailable 由后端计算）。';
    } else {
      $('#matrix-hint').textContent = UI.dayLabel(date) + '（' + date + '）：空闲 ' +
        freeCount + ' 格，已占用 ' + takenCount + ' 格。固定 1 小时一格，只能预约当前起 24 小时内的时段。';
    }
  }

  /* 从最近矩阵结果里找时段（缓存兜底） */
  function findSlot(slotId) {
    var slot = Store.slots.getCached(slotId);
    if (slot) {
      return slot;
    }
    for (var i = 0; i < lastMatrixItems.length; i++) {
      if (Number(lastMatrixItems[i].slot.id) === Number(slotId)) {
        return lastMatrixItems[i].slot;
      }
    }
    return null;
  }

  /* ---------------- 预约确认 ---------------- */
  function askConfirm(slotId) {
    if (!user) {
      UI.openModal({
        title: '请先登录',
        bodyHtml: '<p>预约需要学生身份，请先登录后再选择时段。</p>',
        okText: '去登录',
        cancelText: '再看看',
        onConfirm: function () {
          window.location.href = 'login.html?redirect=' +
            encodeURIComponent('detail.html?id=' + room.id);
        }
      });
      return;
    }

    if (user.role !== 'STUDENT') {
      UI.toast('管理员账号不参与预约，请使用学生账号', 'error');
      return;
    }

    var slot = findSlot(slotId);
    if (!slot) {
      UI.toast('时段不存在', 'error');
      return;
    }
    var confirmDate = currentDate;

    UI.openModal({
      title: '确认预约',
      okText: '确认预约',
      bodyHtml:
        '<dl>' +
          '<dt>场地</dt><dd>' + UI.escapeHtml(room.name) + '</dd>' +
          '<dt>位置</dt><dd>' + UI.escapeHtml(room.location) + '</dd>' +
          '<dt>日期</dt><dd>' + confirmDate + '（' + UI.dayLabel(confirmDate) + '）</dd>' +
          '<dt>时段</dt><dd>' + UI.slotRange(slot.start_time, slot.end_time) + '</dd>' +
          '<dt>预约人</dt><dd>' + UI.escapeHtml(user.real_name) + '（' + UI.escapeHtml(user.student_no || '') + '）</dd>' +
        '</dl>' +
        '<p class="text-xs text-muted mt-4">提交后状态为「待审批」，该时段立即被占用，管理员审批通过后生效。</p>',
      onConfirm: async function () {
        /* POST /api/reservations：角色、场地、日期、时段、占用校验全部由后端完成 */
        var result = await Store.reservations.create({
          roomId: room.id,
          slotDate: confirmDate,
          slotId: slotId
        });
        if (result.ok) {
          UI.toast(result.message, 'success');
          await renderMatrix();
          renderMySummary();
          renderRoomInfo();
          return true;
        }
        UI.toast(result.message, 'error');
        if (result.code === 1004 && /已被预约/.test(result.message || '')) {
          /* 比赛版：冲突（1004「已被预约」）→ AI-04 查询替代方案并弹窗展示 */
          var params = { roomId: room.id, slotDate: confirmDate, slotId: slotId };
          await renderMatrix();
          renderMySummary();
          window.setTimeout(function () {
            openAlternatives(params);
          }, 0);
          return true;
        }
        await renderMatrix();
        renderMySummary();
        return true;
      }
    });
  }

  /* ---------------- 冲突替代（AI-04；仅在 1004「已被预约」时调用） ---------------- */
  async function openAlternatives(params) {
    var data;
    try {
      data = await Api.post('/api/ai/alternatives', {
        room_id: Number(params.roomId),
        slot_date: params.slotDate,
        slot_id: Number(params.slotId)
      });
    } catch (err) {
      if (err && err.code !== 1002) {
        UI.toast((err && err.message) || '替代方案查询失败，请稍后重试', 'error');
      }
      return;
    }
    renderAlternativesModal(data || {});
  }

  function altItemHtml(item) {
    var date = item.slot_date || item.date || '';
    var sameRoom = Number(item.room_id) === Number(room.id);
    return '<div class="alt-item">' +
        '<div class="alt-info">' +
          '<div class="alt-name">' + UI.escapeHtml(item.room_name) +
            (item.room_type ? ' <span class="ai-tag">' + UI.escapeHtml(item.room_type) + '</span>' : '') +
            (sameRoom ? ' <span class="ai-tag is-free">当前场地</span>' : '') +
          '</div>' +
          '<div class="alt-meta">' + UI.escapeHtml(item.room_location || '—') + ' · 容量 ' +
            UI.escapeHtml(item.capacity === null || item.capacity === undefined ? '—' : item.capacity) + ' 人</div>' +
          '<div class="alt-meta">' + UI.escapeHtml(date) + ' ' +
            UI.escapeHtml(UI.slotRange(item.slot_start_time, item.slot_end_time)) +
            (item.reason ? ' · ' + UI.escapeHtml(item.reason) : '') + '</div>' +
        '</div>' +
        '<button class="btn btn-sm btn-primary" type="button" data-alt-pick="1"' +
          ' data-alt-room="' + UI.escapeHtml(item.room_id) + '"' +
          ' data-alt-date="' + UI.escapeHtml(date) + '"' +
          ' data-alt-slot="' + UI.escapeHtml(item.slot_id) + '"' +
          ' data-alt-name="' + UI.escapeHtml(item.room_name) + '">改约这个</button>' +
      '</div>';
  }

  function altGroupHtml(title, items) {
    if (!items || !items.length) {
      return '';
    }
    return '<div class="alt-group">' +
        '<div class="alt-group-title">' + UI.escapeHtml(title) +
          ' <span class="text-muted text-xs">（' + items.length + ' 个）</span></div>' +
        items.map(altItemHtml).join('') +
      '</div>';
  }

  function renderAlternativesModal(data) {
    var conflict = data.conflict || {};
    var same = Array.isArray(data.same_room_other_slots) ? data.same_room_other_slots : [];
    var otherSame = Array.isArray(data.other_rooms_same_slot) ? data.other_rooms_same_slot : [];
    var otherOther = Array.isArray(data.other_rooms_other_slots) ? data.other_rooms_other_slots : [];
    var warnings = Array.isArray(data.warnings) ? data.warnings : [];
    var total = same.length + otherSame.length + otherOther.length;

    var body = '<p class="mb-2"><strong>' +
        UI.escapeHtml(conflict.reason_text || '该时段已被预约，请换一个时段') + '</strong></p>' +
      '<p class="text-sm text-muted mb-2">原预约：' + UI.escapeHtml(conflict.room_name || room.name || '') + ' · ' +
        UI.escapeHtml(conflict.slot_date || '') + ' ' +
        UI.escapeHtml(UI.slotRange(conflict.slot_start_time, conflict.slot_end_time)) + '</p>';
    if (warnings.length) {
      body += '<ul class="alt-warnings">' + warnings.map(function (w) {
        return '<li>' + UI.escapeHtml(w) + '</li>';
      }).join('') + '</ul>';
    }
    if (data.summary) {
      body += '<p class="text-sm mb-2">' + UI.escapeHtml(data.summary) + '</p>';
    }
    if (!total) {
      body += '<p class="text-sm text-muted">暂无可用替代时段，请更换日期或场地；也可以到 ' +
        '<a href="ai-assistant.html">智能助手</a> 用一句话重新查找。</p>';
    } else {
      body += '<div class="alt-scroll">' +
        altGroupHtml('同场地相邻空档', same) +
        altGroupHtml('其他场地同时段', otherSame) +
        altGroupHtml('其他场地相邻时段', otherOther) +
        '</div>';
    }

    var modal = UI.openModal({
      title: '该时段已被预约 · 可替代方案',
      bodyHtml: body,
      okText: '知道了',
      cancelText: '关闭'
    });
    var masks = UI.$all('.modal-mask');
    var mask = masks[masks.length - 1];
    if (!mask) {
      return;
    }
    UI.$all('[data-alt-pick]', mask).forEach(function (btn) {
      btn.addEventListener('click', function () {
        var pick = {
          roomId: parseInt(btn.getAttribute('data-alt-room'), 10),
          slotDate: btn.getAttribute('data-alt-date') || '',
          slotId: parseInt(btn.getAttribute('data-alt-slot'), 10)
        };
        modal.close();
        applyAlternative(pick);
      });
    });
  }

  /* 点击「改约这个」：同场地 → 切日期/刷新矩阵后直接弹确认框；其他场地 → 带参跳到其详情页并自动弹确认 */
  async function applyAlternative(pick) {
    if (!pick || !pick.slotDate || !pick.slotId) {
      return;
    }
    if (Number(pick.roomId) === Number(room.id)) {
      currentDate = pick.slotDate;
      renderDateTabs();
      await renderMatrix();
      var cell = document.querySelector('#slot-matrix [data-slot="' + pick.slotId + '"]');
      if (cell && cell.getAttribute('data-state') === 'free') {
        askConfirm(pick.slotId);
      } else {
        UI.toast('该替代时段当前不可预约，请选择其他时段', 'error');
      }
    } else {
      window.location.href = 'detail.html?id=' + encodeURIComponent(pick.roomId) +
        '&date=' + encodeURIComponent(pick.slotDate) +
        '&slot=' + encodeURIComponent(pick.slotId);
    }
  }

  /* ---------------- 侧栏摘要 ---------------- */
  async function renderMySummary() {
    var el = $('#my-summary');
    if (!user) {
      el.textContent = '登录后可查看自己的预约记录。';
      return;
    }
    if (user.role === 'ADMIN') {
      el.textContent = '当前为管理员账号，可在「审批列表」处理待审批预约。';
      return;
    }
    var mine = [];
    try {
      mine = await Store.reservations.byUser(user.id);
    } catch (err) {
      el.textContent = '预约记录加载失败：' + ((err && err.message) || '请稍后重试');
      return;
    }
    var active = mine.filter(function (r) {
      return r.status === 'PENDING' || r.status === 'APPROVED';
    });
    el.textContent = '进行中的预约 ' + active.length + ' 条，历史记录 ' +
      (mine.length - active.length) + ' 条。';
  }

  document.addEventListener('DOMContentLoaded', async function () {
    /* 预取时段字典 + 校验登录态（GET /api/auth/me） */
    try {
      await Store.init();
    } catch (err) {
      UI.toast((err && err.message) || '后端服务暂不可用', 'error');
    }
    UI.renderHeader('home');
    UI.renderFooter();
    user = Store.session.get();

    /* GET /api/rooms/{id}（契约 API-06） */
    try {
      room = await Store.rooms.get(roomId);
    } catch (err) {
      UI.toast((err && err.message) || '场地详情加载失败', 'error');
      room = null;
    }

    if (!room) {
      renderNotFound();
      return;
    }

    await renderRoomInfo();
    renderDateTabs();
    await renderMatrix();
    renderMySummary();

    /* 从冲突替代「改约这个」带参跳转（?date=&slot=）：矩阵就绪后直接弹确认框（仅空闲格） */
    if (jumpSlot) {
      var jumpBtn = document.querySelector('#slot-matrix [data-slot="' + jumpSlot + '"]');
      if (jumpBtn && jumpBtn.getAttribute('data-state') === 'free') {
        askConfirm(jumpSlot);
      } else if (jumpBtn) {
        UI.toast('该替代时段当前不可预约，请选择其他时段', 'error');
      }
    }
  });
})();
