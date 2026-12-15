/* =====================================================================
   我的预约页 my-reservations.js（实验十三：GET /api/reservations/mine）
   只展示当前登录学生的记录（SRS 3.2：不能通过改 URL 看到别人的记录；
   后端按 token 判定当前用户，前端无法越权）。
   取消操作：POST /api/reservations/{id}/cancel → 状态 CANCELLED、时段释放。
   ===================================================================== */

(function () {
  'use strict';

  var $ = UI.$;
  var user = null;
  var filter = 'ALL';
  /* GET /api/reservations/mine 结果缓存（筛选/统计在浏览器完成） */
  var mine = [];

  var FILTERS = [
    { key: 'ALL', text: '全部' },
    { key: 'PENDING', text: '待审批' },
    { key: 'APPROVED', text: '已通过' },
    { key: 'REJECTED', text: '已拒绝' },
    { key: 'CANCELLED', text: '已取消' }
  ];

  function roomName(id) {
    var room = Store.rooms.getCached(id);
    return room ? room.name : '场地已下线（id=' + id + '）';
  }

  function slotText(id) {
    var slot = Store.slots.getCached(id);
    return slot ? UI.slotRange(slot.start_time, slot.end_time) : '—';
  }

  function records() {
    var list = mine.slice();
    if (filter !== 'ALL') {
      list = list.filter(function (r) {
        return r.status === filter;
      });
    }
    return list;
  }

  function renderChips() {
    var host = $('#status-chips');
    var all = mine;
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
    if (record.status === 'PENDING' || record.status === 'APPROVED') {
      return '<div class="table-actions">' +
        '<button class="btn btn-sm btn-danger" type="button" data-cancel="' + record.id + '">取消预约</button>' +
        '<a class="btn btn-sm btn-outline" href="detail.html?id=' + record.room_id + '">查看场地</a>' +
        '</div>';
    }
    return '<div class="table-actions">' +
      '<a class="btn btn-sm btn-outline" href="detail.html?id=' + record.room_id + '">查看场地</a>' +
      '</div>';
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
    var body = $('#reservation-body');
    var emptyBox = $('#empty-box');
    var table = $('#reservation-table');

    if (list.length === 0) {
      table.style.display = 'none';
      emptyBox.innerHTML =
        '<div class="empty">' +
          '<div class="empty-icon">◎</div>' +
          '<p>' + (filter === 'ALL' ? '你还没有预约记录，去场地列表挑一间吧' : '当前筛选条件下没有记录') + '</p>' +
          '<a class="btn btn-primary mt-4" href="index.html">去预约</a>' +
        '</div>';
      return;
    }

    table.style.display = '';
    emptyBox.innerHTML = '';
    body.innerHTML = list.map(function (r) {
      return '<tr>' +
        '<td data-label="场地">' + UI.escapeHtml(roomName(r.room_id)) + '</td>' +
        '<td data-label="日期">' + r.slot_date + ' <span class="text-xs text-muted">' +
          UI.dayLabel(r.slot_date) + '</span></td>' +
        '<td data-label="时段">' + slotText(r.slot_id) + '</td>' +
        '<td data-label="状态">' + UI.statusBadge(r.status) + reasonHtml(r) + '</td>' +
        '<td data-label="提交时间">' + UI.formatDateTime(r.create_time) + '</td>' +
        '<td data-label="操作">' + actionHtml(r) + '</td>' +
      '</tr>';
    }).join('');

    UI.$all('[data-cancel]', body).forEach(function (btn) {
      btn.addEventListener('click', function () {
        openCancel(parseInt(btn.getAttribute('data-cancel'), 10));
      });
    });
  }

  function openCancel(id) {
    var record = null;
    mine.forEach(function (r) {
      if (r.id === id) {
        record = r;
      }
    });
    if (!record) {
      UI.toast('预约记录不存在', 'error');
      return;
    }

    UI.openReasonModal({
      title: '取消预约',
      message: '确认取消「' + roomName(record.room_id) + '」' +
        record.slot_date + ' ' + slotText(record.slot_id) + ' 的预约？取消后时段立即释放，可被他人预约。',
      reasonLabel: '取消原因',
      okText: '确认取消',
      placeholder: '如：课程冲突 / 临时有事',
      onConfirm: async function (reason) {
        /* POST /api/reservations/{id}/cancel（契约 API-15） */
        var result = await Store.reservations.cancel(id, reason);
        UI.toast(result.message, result.ok ? 'success' : 'error');
        if (result.ok) {
          await load();
        }
        return result.ok;
      }
    });
  }

  function renderSummary() {
    var all = mine;
    var active = all.filter(function (r) {
      return r.status === 'PENDING' || r.status === 'APPROVED';
    }).length;
    var pending = all.filter(function (r) {
      return r.status === 'PENDING';
    }).length;
    $('#list-summary').textContent = '共 ' + all.length + ' 条记录 · 进行中 ' + active +
      ' 条 · 待审批 ' + pending + ' 条';
  }

  function render() {
    renderChips();
    renderTable();
    renderSummary();
  }

  /* ---------------- 数据装载 ---------------- */
  async function load() {
    /* GET /api/reservations/mine */
    mine = await Store.reservations.byUser(user.id);
    /* 预取场地 / 时段缓存，供渲染辅助函数同步取名字（失败也不影响主流程） */
    try {
      await Promise.all([Store.rooms.all(), Store.slots.all()]);
    } catch (err) {
      /* ignore */
    }
    render();
  }

  document.addEventListener('DOMContentLoaded', async function () {
    /* 预取时段字典 + 校验登录态，再渲染顶栏 */
    try {
      await Store.init();
    } catch (err) {
      UI.toast((err && err.message) || '后端服务暂不可用', 'error');
    }
    UI.renderHeader('mine');
    UI.renderFooter();
    user = UI.requireLogin();
    if (!user) {
      return;
    }
    if (user.role === 'ADMIN') {
      UI.toast('管理员账号请使用审批列表', 'error');
      window.setTimeout(function () {
        window.location.href = 'admin-approvals.html';
      }, 700);
      return;
    }
    try {
      await load();
    } catch (err) {
      UI.toast((err && err.message) || '预约记录加载失败', 'error');
      render();
    }
  });
})();
