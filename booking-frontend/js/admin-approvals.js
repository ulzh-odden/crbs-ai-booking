/* =====================================================================
   管理端 · 审批列表 admin-approvals.js（实验十三）
   数据来源：GET /api/reservations（ADMIN）、GET /api/users、GET /api/rooms、GET /api/slots。
   通过 → 保持占用；拒绝 → 释放时段；强制取消 → 释放时段。
   所有写操作走真实接口，成功后重新拉取列表（以服务端状态为准）。
   ===================================================================== */

(function () {
  'use strict';

  var $ = UI.$;
  var user = null;
  var filter = 'PENDING';
  /* GET /api/reservations（含 user_real_name / user_student_no 等增强字段） */
  var allReservations = [];

  var FILTERS = [
    { key: 'PENDING', text: '待审批' },
    { key: 'APPROVED', text: '已通过' },
    { key: 'REJECTED', text: '已拒绝' },
    { key: 'CANCELLED', text: '已取消' },
    { key: 'ALL', text: '全部' }
  ];

  function roomName(id) {
    var room = Store.rooms.getCached(id);
    return room ? room.name : '场地已下线（id=' + id + '）';
  }

  function userName(id) {
    var u = Store.users.getCached(id);
    return u ? (u.real_name + '（' + u.username + '）') : '未知用户';
  }

  function slotText(id) {
    var slot = Store.slots.getCached(id);
    return slot ? UI.slotRange(slot.start_time, slot.end_time) : '—';
  }

  function records() {
    var all = allReservations.slice().sort(function (a, b) {
      if (a.slot_date === b.slot_date) {
        return a.slot_id - b.slot_id;
      }
      return a.slot_date < b.slot_date ? -1 : 1;
    });
    if (filter === 'ALL') {
      return all;
    }
    return all.filter(function (r) {
      return r.status === filter;
    });
  }

  function renderChips() {
    var host = $('#status-chips');
    var all = allReservations;
    host.innerHTML = FILTERS.map(function (item) {
      var count = item.key === 'ALL' ? all.length : all.filter(function (r) {
        return r.status === item.key;
      }).length;
      return '<button class="chip' + (filter === item.key ? ' is-active' : '') +
        '" type="button" data-filter="' + item.key + '">' +
        item.text + '（' + count + '）</button>';
    }).join('');

    UI.$all('[data-filter]', host).forEach(function (btn) {
      btn.addEventListener('click', function () {
        filter = btn.getAttribute('data-filter');
        render();
      });
    });
  }

  function actionHtml(record) {
    if (record.status === 'PENDING') {
      return '<div class="table-actions">' +
        '<button class="btn btn-sm btn-primary" type="button" data-approve="' + record.id + '">通过</button>' +
        '<button class="btn btn-sm btn-outline" type="button" data-reject="' + record.id + '">拒绝</button>' +
        '</div>';
    }
    if (record.status === 'APPROVED') {
      return '<div class="table-actions">' +
        '<button class="btn btn-sm btn-danger" type="button" data-cancel="' + record.id + '">强制取消</button>' +
        '</div>';
    }
    return '<span class="text-xs text-muted">已结束</span>';
  }

  function reasonHtml(record) {
    if (record.status === 'REJECTED' && record.reject_reason) {
      return '<span class="text-xs text-muted">（' + UI.escapeHtml(record.reject_reason) + '）</span>';
    }
    if (record.status === 'CANCELLED' && record.cancel_reason) {
      return '<span class="text-xs text-muted">（' + UI.escapeHtml(record.cancel_reason) + '）</span>';
    }
    return '';
  }

  function renderTable() {
    var list = records();
    var body = $('#approval-body');
    var emptyBox = $('#empty-box');
    var table = $('#approval-table');

    if (list.length === 0) {
      table.style.display = 'none';
      emptyBox.innerHTML =
        '<div class="empty">' +
          '<div class="empty-icon">◎</div>' +
          '<p>' + (filter === 'PENDING' ? '暂时没有待审批的预约，喝口水吧' : '当前分类下没有记录') + '</p>' +
        '</div>';
      return;
    }

    table.style.display = '';
    emptyBox.innerHTML = '';
    body.innerHTML = list.map(function (r) {
      return '<tr>' +
        '<td data-label="编号">#' + r.id + '</td>' +
        '<td data-label="申请人">' + UI.escapeHtml(userName(r.user_id)) + '</td>' +
        '<td data-label="场地">' + UI.escapeHtml(roomName(r.room_id)) + '</td>' +
        '<td data-label="日期 / 时段">' + r.slot_date + ' <span class="text-xs text-muted">' +
          UI.dayLabel(r.slot_date) + '</span><br>' + slotText(r.slot_id) + '</td>' +
        '<td data-label="状态">' + UI.statusBadge(r.status) + reasonHtml(r) + '</td>' +
        '<td data-label="提交时间">' + UI.formatDateTime(r.create_time) + '</td>' +
        '<td data-label="操作">' + actionHtml(r) + '</td>' +
      '</tr>';
    }).join('');

    UI.$all('[data-approve]', body).forEach(function (btn) {
      btn.addEventListener('click', async function () {
        var id = parseInt(btn.getAttribute('data-approve'), 10);
        /* POST /api/reservations/{id}/approve（契约 API-16） */
        var result = await Store.reservations.approve(id);
        UI.toast(result.message, result.ok ? 'success' : 'error');
        await refresh();
      });
    });

    UI.$all('[data-reject]', body).forEach(function (btn) {
      btn.addEventListener('click', function () {
        openReject(parseInt(btn.getAttribute('data-reject'), 10));
      });
    });

    UI.$all('[data-cancel]', body).forEach(function (btn) {
      btn.addEventListener('click', function () {
        openForceCancel(parseInt(btn.getAttribute('data-cancel'), 10));
      });
    });
  }

  function findRecord(id) {
    var found = null;
    allReservations.forEach(function (r) {
      if (r.id === id) {
        found = r;
      }
    });
    return found;
  }

  function openReject(id) {
    var record = findRecord(id);
    if (!record) {
      UI.toast('预约记录不存在', 'error');
      return;
    }
    UI.openReasonModal({
      title: '拒绝预约',
      message: '拒绝「' + userName(record.user_id) + '」对「' + roomName(record.room_id) + '」' +
        record.slot_date + ' ' + slotText(record.slot_id) + ' 的预约？拒绝后该时段立即释放。',
      reasonLabel: '拒绝原因',
      okText: '确认拒绝',
      placeholder: '如：场地临时维护 / 超出开放时间',
      onConfirm: async function (reason) {
        /* POST /api/reservations/{id}/reject（契约 API-17） */
        var result = await Store.reservations.reject(id, reason);
        UI.toast(result.message, result.ok ? 'success' : 'error');
        if (result.ok) {
          await refresh();
        }
        return result.ok;
      }
    });
  }

  function openForceCancel(id) {
    var record = findRecord(id);
    if (!record) {
      UI.toast('预约记录不存在', 'error');
      return;
    }
    UI.openReasonModal({
      title: '强制取消预约',
      message: '管理员取消「' + userName(record.user_id) + '」在「' + roomName(record.room_id) + '」' +
        record.slot_date + ' ' + slotText(record.slot_id) + ' 的预约，时段将立即释放。',
      reasonLabel: '取消原因',
      okText: '确认取消',
      placeholder: '如：场地临时征用',
      onConfirm: async function (reason) {
        /* 管理员取消即强制取消，同一接口 API-15 */
        var result = await Store.reservations.cancel(id, reason);
        UI.toast(result.message, result.ok ? 'success' : 'error');
        if (result.ok) {
          await refresh();
        }
        return result.ok;
      }
    });
  }

  function renderSummary() {
    var all = allReservations;
    var pending = all.filter(function (r) { return r.status === 'PENDING'; }).length;
    var approved = all.filter(function (r) { return r.status === 'APPROVED'; }).length;
    var rejected = all.filter(function (r) { return r.status === 'REJECTED'; }).length;
    $('#approval-summary').textContent = '共 ' + all.length + ' 条预约 · 待审批 ' + pending +
      ' 条 · 已通过 ' + approved + ' 条 · 已拒绝 ' + rejected + ' 条';
  }

  function render() {
    renderChips();
    renderTable();
    renderSummary();
  }

  /* ---------------- 数据装载 ---------------- */
  async function load() {
    /* GET /api/reservations（ADMIN，契约 API-14） */
    allReservations = await Store.reservations.all();
    /* 渲染辅助函数需要场地 / 时段 / 用户字典（失败也不影响表格主体） */
    try {
      await Promise.all([
        Store.rooms.all({ includeDeleted: true }),
        Store.slots.all(),
        Store.users.all()
      ]);
    } catch (err) {
      /* ignore */
    }
    render();
  }

  async function refresh() {
    try {
      await load();
    } catch (err) {
      UI.toast((err && err.message) || '审批列表刷新失败', 'error');
    }
  }

  document.addEventListener('DOMContentLoaded', async function () {
    /* 预取时段字典 + 校验登录态，再渲染顶栏 */
    try {
      await Store.init();
    } catch (err) {
      UI.toast((err && err.message) || '后端服务暂不可用', 'error');
    }
    UI.renderHeader('approvals');
    UI.renderFooter();
    user = UI.requireRole('ADMIN');
    if (!user) {
      return;
    }
    try {
      await load();
    } catch (err) {
      UI.toast((err && err.message) || '审批列表加载失败', 'error');
      render();
    }
  });
})();
