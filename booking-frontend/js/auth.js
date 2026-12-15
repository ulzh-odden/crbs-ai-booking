/* =====================================================================
   登录 / 注册页脚本 auth.js（实验十三：走 /api/auth/login、/api/auth/register）
   校验规则：非空、长度、长度一致性；错误提示逐字段显示，不弹 alert。
   ===================================================================== */

(function () {
  'use strict';

  var $ = UI.$;
  var $$ = UI.$all;

  /* ---------------- 通用校验工具 ---------------- */
  function setError(input, message) {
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

  function trimValue(input) {
    return input.value.replace(/^\s+|\s+$/g, '');
  }

  /* ---------------- 登录 ---------------- */
  function initLogin() {
    var form = $('#login-form');
    if (!form) {
      return;
    }

    var usernameEl = $('#login-username');
    var passwordEl = $('#login-password');
    var submitBtn = $('#login-submit');

    /* 演示账号快捷填充（口令仍为 123456） */
    $$('.demo-account').forEach(function (btn) {
      btn.addEventListener('click', function () {
        usernameEl.value = btn.getAttribute('data-username');
        passwordEl.value = Store.DEMO_PASSWORD;
        setError(usernameEl, '');
        setError(passwordEl, '');
        UI.toast('已填入演示账号，点击登录即可', 'success');
      });
    });

    form.addEventListener('submit', async function (e) {
      e.preventDefault();
      var username = trimValue(usernameEl);
      var password = passwordEl.value;

      var ok = true;
      ok = setError(usernameEl, username ? '' : '请输入学号或工号') && ok;
      if (username && username.length < 4) {
        ok = setError(usernameEl, '账号至少 4 个字符') && ok;
      }
      ok = setError(passwordEl, password ? '' : '请输入密码') && ok;
      if (password && password.length < 6) {
        ok = setError(passwordEl, '密码至少 6 位') && ok;
      }
      if (!ok) {
        return;
      }

      submitBtn.disabled = true;
      submitBtn.textContent = '登录中…';

      /* 真实接口：POST /api/auth/login（契约 API-01） */
      var result = await Store.session.login(username, password);
      submitBtn.disabled = false;
      submitBtn.textContent = '登录';

      if (!result.ok) {
        setError(passwordEl, result.message);
        UI.toast(result.message, 'error');
        return;
      }

      UI.toast('欢迎回来，' + result.user.real_name, 'success');
      var redirect = UI.param('redirect', '');
      var target = redirect && redirect.indexOf('.html') > -1 ? redirect : 'index.html';
      window.setTimeout(function () {
        window.location.href = target;
      }, 400);
    });
  }

  /* ---------------- 注册（走真实接口，契约 API-02） ---------------- */
  function initRegister() {
    var form = $('#register-form');
    if (!form) {
      return;
    }

    var nameEl = $('#reg-name');
    var noEl = $('#reg-student-no');
    var usernameEl = $('#reg-username');
    var passwordEl = $('#reg-password');
    var confirmEl = $('#reg-confirm');
    var submitBtn = $('#register-submit');

    form.addEventListener('submit', async function (e) {
      e.preventDefault();
      var name = trimValue(nameEl);
      var studentNo = trimValue(noEl);
      var username = trimValue(usernameEl);
      var password = passwordEl.value;
      var confirm = confirmEl.value;

      var ok = true;
      ok = setError(nameEl, name ? '' : '请输入真实姓名') && ok;
      if (name && name.length < 2) {
        ok = setError(nameEl, '姓名至少 2 个字') && ok;
      }
      ok = setError(noEl, /^\d{8,12}$/.test(studentNo) ? '' : '学号为 8-12 位数字') && ok;
      ok = setError(usernameEl, /^[a-zA-Z][a-zA-Z0-9_]{3,19}$/.test(username)
        ? '' : '账号以字母开头，4-20 位字母、数字或下划线') && ok;
      ok = setError(passwordEl, password.length >= 6 ? '' : '密码至少 6 位') && ok;
      ok = setError(confirmEl, confirm === password ? '' : '两次输入的密码不一致') && ok;
      if (!ok) {
        return;
      }

      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.textContent = '注册中…';
      }

      /* 真实接口：POST /api/auth/register（契约 API-02） */
      var result = await Store.session.register({
        real_name: name,
        student_no: studentNo,
        username: username,
        password: password
      });

      if (submitBtn) {
        submitBtn.disabled = false;
        submitBtn.textContent = '注册';
      }

      if (!result.ok) {
        var target = result.field === 'student_no' ? noEl : usernameEl;
        setError(target, result.message);
        UI.toast(result.message, 'error');
        return;
      }

      UI.toast(result.message, 'success');
      window.setTimeout(function () {
        window.location.href = 'login.html?username=' + encodeURIComponent(username);
      }, 700);
    });
  }

  /* ---------------- 已登录时直接回首页 ---------------- */
  function guardLoggedIn() {
    var user = Store.session.get();
    if (user && $('#login-form')) {
      var tip = $('#login-tip');
      if (tip) {
        tip.innerHTML = '当前已登录：' + UI.escapeHtml(user.real_name) +
          '（' + UI.escapeHtml(user.username) + '），' +
          '<a href="index.html">直接进入场地列表</a>';
      }
    }
    var prefill = UI.param('username', '');
    if (prefill && $('#login-username')) {
      $('#login-username').value = prefill;
    }
  }

  document.addEventListener('DOMContentLoaded', async function () {
    /* 先校验 token 快照（GET /api/auth/me），再渲染顶栏 */
    try {
      await Store.init();
    } catch (err) {
      UI.toast((err && err.message) || '后端服务暂不可用，登录可能失败', 'error');
    }
    UI.renderHeader('login');
    UI.renderFooter();
    initLogin();
    initRegister();
    guardLoggedIn();
  });
})();
