/* =====================================================================
   管理端 · 场地管理 admin-rooms.js（实验十三）
   数据来源：GET /api/rooms?include_deleted=true；新增 / 编辑 / 下线走
   POST /api/rooms、PUT /api/rooms/{id}、DELETE /api/rooms/{id}（逻辑删除）。
   前端权限：非管理员进入即被拦回；真实校验由后端拦截器完成（1003）。
   ===================================================================== */

(function () {
  'use strict';

  var $ = UI.$;

  var user = null;
  var filter = 'VISIBLE';
  /* GET /api/rooms?include_deleted=true 结果缓存 */
  var allRooms = [];

  var FILTERS = [
    { key: 'VISIBLE', text: '在用场地' },
    { key: 'OPEN', text: '开放中' },
    { key: 'CLOSED', text: '维护中' },
    { key: 'DELETED', text: '已下线' }
  ];

  function rooms() {
    var all = allRooms;
    if (filter === 'DELETED') {
      return all.filter(function (r) { return r.deleted === 1; });
    }
    var visible = all.filter(function (r) { return r.deleted === 0; });
    if (filter === 'OPEN') {
      return visible.filter(function (r) { return r.status === 'OPEN'; });
    }
    if (filter === 'CLOSED') {
      return visible.filter(function (r) { return r.status === 'CLOSED'; });
    }
    return visible;
  }

  function renderChips() {
    var host = $('#status-chips');
    var all = allRooms;
    host.innerHTML = FILTERS.map(function (item) {
      var count;
      if (item.key === 'DELETED') {
        count = all.filter(function (r) { return r.deleted === 1; }).length;
      } else if (item.key === 'OPEN') {
        count = all.filter(function (r) { return r.deleted === 0 && r.status === 'OPEN'; }).length;
      } else if (item.key === 'CLOSED') {
        count = all.filter(function (r) { return r.deleted === 0 && r.status === 'CLOSED'; }).length;
      } else {
        count = all.filter(function (r) { return r.deleted === 0; }).length;
      }
      return '<button class="chip' + (filter === item.key ? ' is-active' : '') +
        '" type="button" data-filter="' + item.key + '">' + item.text + '（' + count + '）</button>';
    }).join('');

    UI.$all('[data-filter]', host).forEach(function (btn) {
      btn.addEventListener('click', function () {
        filter = btn.getAttribute('data-filter');
        render();
      });
    });
  }

  function statusHtml(room) {
    if (room.deleted === 1) {
      return '<span class="badge badge-cancelled">已下线</span>';
    }
    if (room.status === 'OPEN') {
      return '<span class="badge badge-approved">开放中</span>';
    }
    return '<span class="badge badge-pending">维护中</span>';
  }

  function actionHtml(room) {
    if (room.deleted === 1) {
      return '<span class="text-xs text-muted">仅保留历史数据</span>';
    }
    return '<div class="table-actions">' +
      '<button class="btn btn-sm btn-outline" type="button" data-edit="' + room.id + '">编辑</button>' +
      '<a class="btn btn-sm btn-outline" href="detail.html?id=' + room.id + '">查看</a>' +
      '<button class="btn btn-sm btn-danger" type="button" data-remove="' + room.id + '">下线</button>' +
      '</div>';
  }

  function renderTable() {
    var list = rooms();
    var body = $('#room-body');
    var emptyBox = $('#empty-box');
    var table = $('#room-table');

    if (list.length === 0) {
      table.style.display = 'none';
      emptyBox.innerHTML = '<div class="empty"><div class="empty-icon">◎</div><p>该分类下暂无场地</p></div>';
      return;
    }

    table.style.display = '';
    emptyBox.innerHTML = '';
    body.innerHTML = list.map(function (room) {
      return '<tr>' +
        '<td data-label="编号">' + room.id + '</td>' +
        '<td data-label="场地名称">' + UI.escapeHtml(room.name) + '</td>' +
        '<td data-label="位置">' + UI.escapeHtml(room.location) + '</td>' +
        '<td data-label="容量">' + room.capacity + ' 人</td>' +
        '<td data-label="状态">' + statusHtml(room) + '</td>' +
        '<td data-label="操作">' + actionHtml(room) + '</td>' +
      '</tr>';
    }).join('');

    UI.$all('[data-edit]', body).forEach(function (btn) {
      btn.addEventListener('click', function () {
        openForm(Store.rooms.getCached(parseInt(btn.getAttribute('data-edit'), 10)));
      });
    });

    UI.$all('[data-remove]', body).forEach(function (btn) {
      btn.addEventListener('click', function () {
        confirmRemove(parseInt(btn.getAttribute('data-remove'), 10));
      });
    });
  }

  /* ---------------- 新增 / 编辑表单 ---------------- */
  function openForm(room) {
    var isEdit = !!room;
    var data = room || { name: '', location: '', capacity: '', description: '', status: 'OPEN' };

    var body =
      '<label class="field-label" for="f-name">场地名称<span class="required">*</span></label>' +
      '<input class="input" id="f-name" value="' + UI.escapeHtml(data.name) + '" maxlength="100" placeholder="如 图书馆自习室C">' +
      '<span class="field-error" data-error-for="f-name"></span>' +

      '<label class="field-label" for="f-location">位置<span class="required">*</span></label>' +
      '<input class="input" id="f-location" value="' + UI.escapeHtml(data.location) + '" maxlength="200" placeholder="如 图书馆四层">' +
      '<span class="field-error" data-error-for="f-location"></span>' +

      '<label class="field-label" for="f-capacity">容量（人）<span class="required">*</span></label>' +
      '<input class="input" id="f-capacity" type="number" min="1" max="500" value="' + UI.escapeHtml(data.capacity) + '" placeholder="1-500">' +
      '<span class="field-error" data-error-for="f-capacity"></span>' +

      '<label class="field-label" for="f-status">开放状态</label>' +
      '<select class="select" id="f-status">' +
        '<option value="OPEN"' + (data.status === 'OPEN' ? ' selected' : '') + '>开放中</option>' +
        '<option value="CLOSED"' + (data.status === 'CLOSED' ? ' selected' : '') + '>维护中</option>' +
      '</select>' +

      '<label class="field-label mt-4" for="f-desc">场地说明</label>' +
      '<textarea class="textarea" id="f-desc" maxlength="500" rows="3" placeholder="不超过 500 字">' +
        UI.escapeHtml(data.description) + '</textarea>';

    UI.openModal({
      title: isEdit ? '编辑场地' : '新增场地',
      bodyHtml: body,
      okText: isEdit ? '保存修改' : '确认新增',
      cancelText: '取消',
      onConfirm: async function () {
        var nameEl = $('#f-name');
        var locEl = $('#f-location');
        var capEl = $('#f-capacity');
        var name = nameEl.value.replace(/^\s+|\s+$/g, '');
        var location = locEl.value.replace(/^\s+|\s+$/g, '');
        var capacity = parseInt(capEl.value, 10);

        var ok = true;
        ok = validateField(nameEl, name ? '' : '请输入场地名称') && ok;
        ok = validateField(locEl, location ? '' : '请输入场地位置（便于学生找场地）') && ok;
        ok = validateField(capEl, (capacity >= 1 && capacity <= 500) ? '' : '容量需为 1-500 的整数') && ok;
        if (!ok) {
          return false;
        }

        var payload = {
          name: name,
          location: location,
          capacity: capacity,
          description: $('#f-desc').value.replace(/^\s+|\s+$/g, ''),
          status: $('#f-status').value
        };

        /* 真实接口：POST /api/rooms 或 PUT /api/rooms/{id}（契约 API-07 / API-08） */
        try {
          if (isEdit) {
            await Store.rooms.update(room.id, payload);
            UI.toast('场地信息已更新', 'success');
          } else {
            await Store.rooms.add(payload);
            UI.toast('场地已新增，学生端立即可见', 'success');
          }
          await load();
          return true;
        } catch (err) {
          UI.toast((err && err.message) || '保存失败，请稍后重试', 'error');
          /* 保持弹窗打开，便于根据后端提示修改后重试 */
          return false;
        }
      }
    });
  }

  function validateField(input, message) {
    var box = document.querySelector('[data-error-for="' + input.id + '"]');
    if (box) {
      box.textContent = message || '';
    }
    if (message) {
      input.classList.add('is-invalid');
    } else {
      input.classList.remove('is-invalid');
    }
    return !message;
  }

  /* ---------------- 下线（逻辑删除） ---------------- */
  function confirmRemove(id) {
    var room = Store.rooms.getCached(id);
    if (!room) {
      UI.toast('场地不存在或已下线', 'error');
      return;
    }
    UI.openModal({
      title: '下线场地',
      danger: true,
      okText: '确认下线',
      bodyHtml: '<p>确认下线「' + UI.escapeHtml(room.name) + '」？</p>' +
        '<p class="text-sm text-muted mt-2">下线后学生端不再展示该场地，历史预约记录仍保留可追溯（逻辑删除）。</p>',
      onConfirm: async function () {
        /* DELETE /api/rooms/{id}（契约 API-09） */
        try {
          await Store.rooms.remove(id);
          UI.toast('场地已下线', 'success');
          await load();
          return true;
        } catch (err) {
          UI.toast((err && err.message) || '下线失败，请稍后重试', 'error');
          return false;
        }
      }
    });
  }

  function renderSummary() {
    var visible = allRooms.filter(function (r) { return r.deleted === 0; });
    var open = visible.filter(function (r) { return r.status === 'OPEN'; }).length;
    var closed = visible.filter(function (r) { return r.status === 'CLOSED'; }).length;
    $('#room-summary').textContent = '在用 ' + visible.length + ' 个 · 开放中 ' + open +
      ' 个 · 维护中 ' + closed + ' 个';
  }

  function render() {
    renderChips();
    renderTable();
    renderSummary();
  }

  /* ---------------- 数据装载 ---------------- */
  async function load() {
    /* ADMIN 场地管理页需要包含已下线场地（契约 API-05 include_deleted=true） */
    allRooms = await Store.rooms.all({ includeDeleted: true });
    /* 预取时段缓存（详情跳转不依赖，但保持数据层一致） */
    try {
      await Store.slots.all();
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
    UI.renderHeader('rooms');
    UI.renderFooter();
    user = UI.requireRole('ADMIN');
    if (!user) {
      return;
    }
    $('#btn-add-room').addEventListener('click', function () {
      openForm(null);
    });
    try {
      await load();
    } catch (err) {
      UI.toast((err && err.message) || '场地列表加载失败', 'error');
      render();
    }
  });
})();
