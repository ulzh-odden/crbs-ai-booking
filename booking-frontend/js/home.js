/* =====================================================================
   场地列表页 home.js（实验十三：数据来自 GET /api/rooms、GET /api/stats）
   渲染与筛选仍在本文件完成；后端返回的字段名与实验四 mock 完全一致。
   ===================================================================== */

(function () {
  'use strict';

  var $ = UI.$;

  var state = {
    keyword: '',
    minCapacity: 0,
    sort: 'default',
    page: 1,
    pageSize: 6
  };

  var gridEl, pagerEl, summaryEl;
  /* 列表接口结果缓存：渲染/筛选在浏览器完成（契约 §0：MVP 阶段不分页） */
  var allRooms = [];

  /* ---------------- 筛选 + 排序 ---------------- */
  function query() {
    var list = allRooms.filter(function (room) {
      var hitKeyword = !state.keyword ||
        room.name.indexOf(state.keyword) > -1 ||
        room.location.indexOf(state.keyword) > -1;
      var hitCapacity = room.capacity >= state.minCapacity;
      return hitKeyword && hitCapacity;
    });

    if (state.sort === 'capacity-desc') {
      list.sort(function (a, b) { return b.capacity - a.capacity; });
    } else if (state.sort === 'capacity-asc') {
      list.sort(function (a, b) { return a.capacity - b.capacity; });
    } else {
      list.sort(function (a, b) { return a.id - b.id; });
    }
    return list;
  }

  /* ---------------- 卡片模板 ---------------- */
  function coverLabel(room) {
    var match = /([A-Za-z0-9]+)$/.exec(room.name);
    return match ? match[1] : room.name.charAt(0);
  }

  function coverClass(index) {
    if (index % 3 === 1) {
      return 'room-cover is-alt';
    }
    if (index % 3 === 2) {
      return 'room-cover is-third';
    }
    return 'room-cover';
  }

  function cardHtml(room, index) {
    var statusText = room.status === 'OPEN' ? '开放中' : '维护中';
    return '' +
      '<a class="room-card" href="detail.html?id=' + room.id + '">' +
        '<div class="' + coverClass(index) + '">' +
          UI.escapeHtml(coverLabel(room)) +
          '<span class="room-cover-tag">' + statusText + '</span>' +
        '</div>' +
        '<div class="room-body">' +
          '<h3 class="room-name">' + UI.escapeHtml(room.name) + '</h3>' +
          '<div class="room-meta">' +
            '<span>位置：' + UI.escapeHtml(room.location) + '</span>' +
          '</div>' +
          '<p class="room-desc">' + UI.escapeHtml(room.description) + '</p>' +
          '<div class="room-foot">' +
            '<span class="text-sm text-muted">可容纳 ' + room.capacity + ' 人</span>' +
            '<span class="btn btn-sm btn-primary">查看时段</span>' +
          '</div>' +
        '</div>' +
      '</a>';
  }

  function emptyHtml() {
    return '' +
      '<div class="empty span-all">' +
        '<div class="empty-icon">◎</div>' +
        '<p>没有符合条件的场地，试试清空关键词或降低容量要求</p>' +
        '<button class="btn btn-outline mt-4" type="button" id="empty-reset">重置筛选</button>' +
      '</div>';
  }

  /* ---------------- 分页 ---------------- */
  function renderPager(total) {
    var pageCount = Math.max(1, Math.ceil(total / state.pageSize));
    if (state.page > pageCount) {
      state.page = pageCount;
    }
    var start = (state.page - 1) * state.pageSize + 1;
    var end = Math.min(total, state.page * state.pageSize);

    var buttons = '';
    buttons += '<button class="pager-btn" type="button" data-page="' + (state.page - 1) + '"' +
      (state.page === 1 ? ' disabled' : '') + '>上一页</button>';
    for (var i = 1; i <= pageCount; i++) {
      buttons += '<button class="pager-btn' + (i === state.page ? ' is-current' : '') +
        '" type="button" data-page="' + i + '">' + i + '</button>';
    }
    buttons += '<button class="pager-btn" type="button" data-page="' + (state.page + 1) + '"' +
      (state.page === pageCount ? ' disabled' : '') + '>下一页</button>';

    pagerEl.innerHTML =
      '<span>' + (total === 0 ? '共 0 个场地' : '第 ' + start + '-' + end + ' 个，共 ' + total + ' 个场地') +
        ' · 每页 ' +
        '<select class="select select-inline" id="page-size" aria-label="每页条数">' +
          '<option value="6"' + (state.pageSize === 6 ? ' selected' : '') + '>6</option>' +
          '<option value="3"' + (state.pageSize === 3 ? ' selected' : '') + '>3</option>' +
        '</select> 个</span>' +
      '<div class="pager-buttons">' + buttons + '</div>';

    var sizeEl = $('#page-size', pagerEl);
    if (sizeEl) {
      sizeEl.addEventListener('change', function () {
        state.pageSize = parseInt(sizeEl.value, 10);
        state.page = 1;
        render();
      });
    }

    UI.$all('[data-page]', pagerEl).forEach(function (btn) {
      btn.addEventListener('click', function () {
        var next = parseInt(btn.getAttribute('data-page'), 10);
        if (next >= 1 && next <= pageCount && next !== state.page) {
          state.page = next;
          render();
          window.scrollTo({ top: 0, behavior: 'smooth' });
        }
      });
    });
  }

  /* ---------------- 渲染 ---------------- */
  function render() {
    var list = query();
    var total = list.length;
    var startIndex = (state.page - 1) * state.pageSize;
    var pageItems = list.slice(startIndex, startIndex + state.pageSize);

    gridEl.innerHTML = total === 0 ? emptyHtml() : pageItems.map(function (room, i) {
      return cardHtml(room, startIndex + i);
    }).join('');

    summaryEl.textContent = total === 0
      ? '没有匹配的场地'
      : '共 ' + total + ' 个场地，点击卡片查看未来 24 小时的空闲时段';

    renderPager(total);

    var emptyReset = $('#empty-reset');
    if (emptyReset) {
      emptyReset.addEventListener('click', resetFilters);
    }
  }

  function renderStats() {
    var boxes = {
      rooms: $('#stat-rooms'),
      slots: $('#stat-slots'),
      reservations: $('#stat-reservations'),
      pending: $('#stat-pending')
    };
    function fill(texts) {
      if (boxes.rooms) { boxes.rooms.textContent = texts[0]; }
      if (boxes.slots) { boxes.slots.textContent = texts[1]; }
      if (boxes.reservations) { boxes.reservations.textContent = texts[2]; }
      if (boxes.pending) { boxes.pending.textContent = texts[3]; }
    }
    /* GET /api/stats：后端返回 snake_case，Store.stats 适配为页面用的驼峰 */
    return Store.stats().then(function (s) {
      fill([
        s.openRoomCount + ' 个',
        s.slotCount + ' 格',
        s.reservationCount + ' 条',
        s.pendingCount + ' 条'
      ]);
    }).catch(function (err) {
      fill(['—', '—', '—', '—']);
      UI.toast((err && err.message) || '统计加载失败', 'error');
    });
  }

  /* ---------------- 事件 ---------------- */
  function resetFilters() {
    state.keyword = '';
    state.minCapacity = 0;
    state.sort = 'default';
    state.page = 1;
    $('#filter-keyword').value = '';
    $('#filter-capacity').value = '0';
    $('#filter-sort').value = 'default';
    render();
  }

  function bindEvents() {
    var keywordEl = $('#filter-keyword');
    var capacityEl = $('#filter-capacity');
    var sortEl = $('#filter-sort');

    keywordEl.addEventListener('input', function () {
      state.keyword = keywordEl.value.replace(/^\s+|\s+$/g, '');
      state.page = 1;
      render();
    });

    capacityEl.addEventListener('change', function () {
      state.minCapacity = parseInt(capacityEl.value, 10);
      state.page = 1;
      render();
    });

    sortEl.addEventListener('change', function () {
      state.sort = sortEl.value;
      state.page = 1;
      render();
    });

    $('#filter-reset').addEventListener('click', resetFilters);
  }

  document.addEventListener('DOMContentLoaded', async function () {
    /* 预取时段字典 + 校验登录态，再渲染顶栏 */
    try {
      await Store.init();
    } catch (err) {
      UI.toast((err && err.message) || '后端服务暂不可用', 'error');
    }
    UI.renderHeader('home');
    UI.renderFooter();

    gridEl = $('#room-grid');
    pagerEl = $('#pager');
    summaryEl = $('#result-summary');

    bindEvents();
    renderStats();

    /* GET /api/rooms（匿名可访问，契约 API-05） */
    try {
      allRooms = await Store.rooms.all();
    } catch (err) {
      allRooms = [];
      UI.toast((err && err.message) || '场地列表加载失败', 'error');
    }
    render();
  });
})();
