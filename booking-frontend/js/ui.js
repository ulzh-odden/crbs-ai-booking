/* =====================================================================
   公共 UI 层 ui.js —— 顶栏、提示、弹窗、状态徽章、格式化
   所有页面共用，避免每个页面各写一套顶栏导致风格漂移。
   ===================================================================== */

(function (global) {
  'use strict';

  /* ---------------- 小工具 ---------------- */
  function $(selector, scope) {
    return (scope || document).querySelector(selector);
  }

  function $all(selector, scope) {
    return Array.prototype.slice.call((scope || document).querySelectorAll(selector));
  }

  function escapeHtml(str) {
    if (str === null || str === undefined) {
      return '';
    }
    return String(str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function param(name, fallback) {
    var m = new RegExp('[?&]' + name + '=([^&#]*)').exec(global.location.search);
    if (!m) {
      return fallback === undefined ? null : fallback;
    }
    return decodeURIComponent(m[1].replace(/\+/g, ' '));
  }

  function pad(n) {
    return n < 10 ? '0' + n : '' + n;
  }

  /* '2026-12-03' + '08:00:00' → '12-03 08:00-09:00' 之外的单一时段展示 */
  function slotRange(start, end) {
    if (!start || !end) {
      return '';
    }
    return start.slice(0, 5) + ' - ' + end.slice(0, 5);
  }

  function shortDate(dateStr) {
    if (!dateStr) {
      return '';
    }
    var parts = dateStr.split('-');
    return parts[1] + '-' + parts[2];
  }

  function dayLabel(dateStr) {
    if (dateStr === Store.dates.today()) {
      return '今天';
    }
    if (dateStr === Store.dates.tomorrow()) {
      return '明天';
    }
    return '';
  }

  function formatDateTime(value) {
    if (!value) {
      return '—';
    }
    return String(value).slice(0, 16);
  }

  var STATUS_TEXT = {
    PENDING: '待审批',
    APPROVED: '已通过',
    REJECTED: '已拒绝',
    CANCELLED: '已取消'
  };

  var STATUS_CLASS = {
    PENDING: 'badge badge-pending',
    APPROVED: 'badge badge-approved',
    REJECTED: 'badge badge-rejected',
    CANCELLED: 'badge badge-cancelled'
  };

  function statusBadge(status) {
    return '<span class="' + (STATUS_CLASS[status] || 'badge') + '">' +
      escapeHtml(STATUS_TEXT[status] || status) + '</span>';
  }

  /* ---------------- 顶栏 ---------------- */
  function renderHeader(active) {
    var host = $('#app-header');
    if (!host) {
      return;
    }
    var user = Store.session.get();
    var links = [
      { key: 'home', href: 'index.html', text: '场地列表' },
      /* 比赛版：智能助手入口（所有角色、含未登录均可见） */
      { key: 'ai', href: 'ai-assistant.html', text: '智能助手' }
    ];

    if (user && user.role === 'STUDENT') {
      links.push({ key: 'mine', href: 'my-reservations.html', text: '我的预约' });
    }
    if (user && user.role === 'ADMIN') {
      links.push({ key: 'rooms', href: 'admin-rooms.html', text: '场地管理' });
      links.push({ key: 'approvals', href: 'admin-approvals.html', text: '审批列表' });
    }

    var navHtml = links.map(function (link) {
      var cls = 'nav-link' + (link.key === active ? ' is-active' : '');
      return '<a class="' + cls + '" href="' + link.href + '">' + link.text + '</a>';
    }).join('');

    var userHtml;
    if (user) {
      var roleText = user.role === 'ADMIN' ? '管理员' : '学生';
      var initial = user.real_name ? user.real_name.charAt(0) : 'U';
      userHtml =
        '<div class="user-area">' +
          '<span class="user-chip">' +
            '<span class="user-avatar">' + escapeHtml(initial) + '</span>' +
            escapeHtml(user.real_name) +
            '<span class="text-muted text-xs">· ' + roleText + '</span>' +
          '</span>' +
          '<button class="btn btn-sm btn-outline" type="button" id="btn-logout">退出</button>' +
        '</div>';
    } else {
      userHtml =
        '<div class="user-area">' +
          '<a class="btn btn-sm btn-outline" href="login.html">登录</a>' +
          '<a class="btn btn-sm btn-primary" href="register.html">注册</a>' +
        '</div>';
    }

    host.className = 'site-header';
    host.innerHTML =
      '<div class="container">' +
        '<a class="brand" href="index.html">' +
          '<span class="brand-mark">预</span>' +
          '<span>自习室预约<span class="brand-sub"> · 校园场地</span></span>' +
        '</a>' +
        '<nav class="nav">' + navHtml + '</nav>' +
        userHtml +
      '</div>';

    var logoutBtn = $('#btn-logout');
    if (logoutBtn) {
      logoutBtn.addEventListener('click', function () {
        Store.session.logout();
        toast('已退出登录', 'success');
        global.setTimeout(function () {
          global.location.href = 'index.html';
        }, 400);
      });
    }
  }

  function renderFooter() {
    var host = $('#app-footer');
    if (!host) {
      return;
    }
    host.className = 'site-footer';
    host.innerHTML =
      '<div class="container">校园自习室/场地分时段预约系统 · 已接入 SpringBoot 后端（实验十三） · ' +
      '前端 8081 / 后端 8080</div>';
  }

  /* ---------------- Toast ---------------- */
  function toastLayer() {
    var layer = $('#toast-layer');
    if (!layer) {
      layer = document.createElement('div');
      layer.id = 'toast-layer';
      layer.className = 'toast-layer';
      document.body.appendChild(layer);
    }
    return layer;
  }

  function toast(message, type) {
    var layer = toastLayer();
    var el = document.createElement('div');
    el.className = 'toast' + (type ? ' toast-' + type : '');
    el.textContent = message;
    layer.appendChild(el);
    global.setTimeout(function () {
      el.classList.add('is-show');
    }, 10);
    global.setTimeout(function () {
      el.classList.remove('is-show');
      global.setTimeout(function () {
        if (el.parentNode) {
          el.parentNode.removeChild(el);
        }
      }, 220);
    }, 2400);
  }

  /* ---------------- 弹窗 ---------------- */
  function openModal(options) {
    var opt = options || {};
    var mask = document.createElement('div');
    mask.className = 'modal-mask';

    var footerHtml = '<button class="btn btn-outline" type="button" data-act="cancel">' +
      escapeHtml(opt.cancelText || '取消') + '</button>' +
      '<button class="btn ' + (opt.danger ? 'btn-danger' : 'btn-primary') + '" type="button" data-act="ok">' +
      escapeHtml(opt.okText || '确定') + '</button>';

    mask.innerHTML =
      '<div class="modal" role="dialog" aria-modal="true">' +
        '<div class="modal-header">' + escapeHtml(opt.title || '提示') + '</div>' +
        '<div class="modal-body">' + (opt.bodyHtml || '') + '</div>' +
        '<div class="modal-footer">' + footerHtml + '</div>' +
      '</div>';

    document.body.appendChild(mask);

    function close() {
      if (mask.parentNode) {
        mask.parentNode.removeChild(mask);
      }
      document.removeEventListener('keydown', onKey);
    }

    function onKey(e) {
      if (e.key === 'Escape') {
        close();
      }
    }

    mask.addEventListener('click', function (e) {
      if (e.target === mask) {
        close();
      }
    });

    $('[data-act="cancel"]', mask).addEventListener('click', function () {
      close();
      if (typeof opt.onCancel === 'function') {
        opt.onCancel();
      }
    });

    var okBtn = $('[data-act="ok"]', mask);
    var cancelBtn = $('[data-act="cancel"]', mask);

    function setBusy(busy) {
      okBtn.disabled = busy;
      cancelBtn.disabled = busy;
      okBtn.textContent = busy ? '处理中…' : (opt.okText || '确定');
    }

    /* 实验十三：onConfirm 支持返回 Promise（真实接口往返期间禁用按钮，
       返回 false 表示校验未通过、保持弹窗打开；异步 reject 也保持弹窗） */
    okBtn.addEventListener('click', function () {
      var extra = $('[data-role="extra"]', mask);
      var value = extra ? extra.value.trim() : null;
      if (typeof opt.onConfirm !== 'function') {
        close();
        return;
      }
      var outcome = opt.onConfirm(value, mask);
      if (outcome && typeof outcome.then === 'function') {
        setBusy(true);
        outcome.then(function (keepOpen) {
          setBusy(false);
          if (keepOpen !== false) {
            close();
          }
        }, function () {
          setBusy(false);
        });
        return;
      }
      if (outcome !== false) {
        close();
      }
    });

    document.addEventListener('keydown', onKey);
    var focusTarget = $('[data-role="extra"]', mask) || $('[data-act="ok"]', mask);
    if (focusTarget) {
      focusTarget.focus();
    }
    return { close: close };
  }

  /* 需要填写理由的确认弹窗（拒绝 / 取消预约） */
  function openReasonModal(options) {
    var opt = options || {};
    var body =
      '<p class="mb-4">' + escapeHtml(opt.message || '') + '</p>' +
      '<label class="field-label" for="reason-input">' + escapeHtml(opt.reasonLabel || '原因') +
        '<span class="required">*</span></label>' +
      '<textarea class="textarea" id="reason-input" data-role="extra" rows="3" ' +
        'maxlength="200" placeholder="' + escapeHtml(opt.placeholder || '请简要说明原因（不超过 200 字）') + '"></textarea>' +
      '<span class="field-error" data-role="reason-error"></span>';
    return openModal({
      title: opt.title || '请填写原因',
      bodyHtml: body,
      okText: opt.okText || '确认',
      danger: opt.danger !== false,
      onConfirm: function (value) {
        if (!value) {
          var err = $('[data-role="reason-error"]');
          if (err) {
            err.textContent = '原因不能为空';
          }
          return false;
        }
        if (typeof opt.onConfirm === 'function') {
          /* 真实接口往返：把 Promise 交给 openModal 处理（期间禁用按钮） */
          return opt.onConfirm(value);
        }
        return true;
      }
    });
  }

  /* 未登录访问受限页 → 跳登录并带回跳地址 */
  function requireLogin() {
    var user = Store.session.get();
    if (user) {
      return user;
    }
    var back = global.location.pathname.split('/').pop() + global.location.search;
    global.location.replace('login.html?redirect=' + encodeURIComponent(back));
    return null;
  }

  function requireRole(role) {
    var user = requireLogin();
    if (!user) {
      return null;
    }
    if (user.role !== role) {
      toast('无权限访问该页面，已返回场地列表', 'error');
      global.setTimeout(function () {
        global.location.href = 'index.html';
      }, 800);
      return null;
    }
    return user;
  }

  global.UI = {
    $: $,
    $all: $all,
    escapeHtml: escapeHtml,
    param: param,
    slotRange: slotRange,
    shortDate: shortDate,
    dayLabel: dayLabel,
    formatDateTime: formatDateTime,
    statusBadge: statusBadge,
    statusText: function (status) {
      return STATUS_TEXT[status] || status;
    },
    renderHeader: renderHeader,
    renderFooter: renderFooter,
    toast: toast,
    openModal: openModal,
    openReasonModal: openReasonModal,
    requireLogin: requireLogin,
    requireRole: requireRole
  };
})(window);
