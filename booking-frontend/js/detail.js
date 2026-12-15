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

  /* ---------------- 时段矩阵 ---------------- */
  async function renderMatrix() {
    var host = $('#slot-matrix');
    var items = [];

    if (!user) {
      /* 契约 API-11 要求登录：未登录时用时段字典占位，点击后引导登录 */
      items = Store.slots.cached().map(function (slot) {
        return { slot: slot, state: 'free', reservation: null };
      });
    } else {
      try {
        items = await Store.reservations.matrix(room.id, currentDate, user.id);
      } catch (err) {
        UI.toast((err && err.message) || '时段加载失败', 'error');
        items = [];
      }
    }
    lastMatrixItems = items;

    host.innerHTML = items.map(function (item) {
      var slot = item.slot;
      var cls = 'slot';
      var stateText = '空闲';
      var title = '点击预约该时段';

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
        ' data-state="' + item.state + '" title="' + UI.escapeHtml(title) + '">' +
        '<span class="slot-time">' + UI.slotRange(slot.start_time, slot.end_time) + '</span>' +
        '<span class="slot-state">' + stateText + '</span>' +
        '</button>';
    }).join('');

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
      $('#matrix-hint').textContent = UI.dayLabel(currentDate) + '（' + currentDate + '）：空闲 ' +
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

    UI.openModal({
      title: '确认预约',
      okText: '确认预约',
      bodyHtml:
        '<dl>' +
          '<dt>场地</dt><dd>' + UI.escapeHtml(room.name) + '</dd>' +
          '<dt>位置</dt><dd>' + UI.escapeHtml(room.location) + '</dd>' +
          '<dt>日期</dt><dd>' + currentDate + '（' + UI.dayLabel(currentDate) + '）</dd>' +
          '<dt>时段</dt><dd>' + UI.slotRange(slot.start_time, slot.end_time) + '</dd>' +
          '<dt>预约人</dt><dd>' + UI.escapeHtml(user.real_name) + '（' + UI.escapeHtml(user.student_no || '') + '）</dd>' +
        '</dl>' +
        '<p class="text-xs text-muted mt-4">提交后状态为「待审批」，该时段立即被占用，管理员审批通过后生效。</p>',
      onConfirm: async function () {
        /* POST /api/reservations：角色、场地、日期、时段、占用校验全部由后端完成 */
        var result = await Store.reservations.create({
          roomId: room.id,
          slotDate: currentDate,
          slotId: slotId
        });
        if (result.ok) {
          UI.toast(result.message, 'success');
        } else {
          UI.toast(result.message, 'error');
        }
        await renderMatrix();
        renderMySummary();
        renderRoomInfo();
        return true;
      }
    });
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
  });
})();
