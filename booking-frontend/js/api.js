/* =====================================================================
   api.js —— 与 SpringBoot 后端通信的唯一出口（实验十三 · 前后端联调）
   ---------------------------------------------------------------------
   职责（对齐《实验十三 接口契约表》§0 / §5）：
     1) 统一请求入口 Api.request(method, path, body, options) → Promise<data>；
     2) 自动携带 Authorization: Bearer <token>（localStorage key crbs_token_v1）；
     3) 统一解析 {code, msg, data}：前端只判 code === 0，不看 HTTP 状态码；
     4) code !== 0 抛 ApiError { code, msg, httpStatus }；
     5) 遇到 1002（未登录 / token 失效）清空登录态并跳 login.html?redirect=...。
   ---------------------------------------------------------------------
   后端地址：http://localhost:8080，可在页面里用 window.CRBS_API_BASE 覆盖。
   ===================================================================== */

(function (global) {
  'use strict';

  var TOKEN_KEY = 'crbs_token_v1';
  var USER_KEY = 'crbs_user_v1';

  /* 后端地址解析：
     1) 页面显式设置 window.CRBS_API_BASE 时优先（如 jsdom 联调脚本注入）；
     2) 页面由后端同源提供（单 jar / 云平台，非 8081/5500 静态分离调试）时用 location.origin，
        避免硬编码 localhost:8080 在云平台/自定义端口下失效；
     3) 8081/5500 前端分离调试、file:// 与 jsdom 默认仍回退 http://localhost:8080。 */
  var API_BASE = (typeof global.CRBS_API_BASE === 'string' && global.CRBS_API_BASE)
    ? global.CRBS_API_BASE.replace(/\/+$/, '')
    : (global.location && /^https?:$/.test(global.location.protocol) &&
        ['8081', '5500'].indexOf(global.location.port) === -1)
      ? global.location.origin
      : 'http://localhost:8080';

  /* ---------------- 本地存储读写（隐私模式下静默降级） ---------------- */
  function readStorage(key) {
    try {
      return global.localStorage.getItem(key);
    } catch (e) {
      return null;
    }
  }

  function writeStorage(key, value) {
    try {
      global.localStorage.setItem(key, value);
    } catch (e) {
      /* 隐私模式或空间不足：本次会话仍可用内存中的 token（见 currentAuthToken） */
    }
  }

  function removeStorage(key) {
    try {
      global.localStorage.removeItem(key);
    } catch (e) {
      /* ignore */
    }
  }

  /* 浏览器存储不可写时的内存兜底，保证同一页面内联调不中断 */
  var memoryToken = null;

  function currentAuthToken() {
    var token = readStorage(TOKEN_KEY);
    return token || memoryToken;
  }

  function currentUser() {
    var raw = readStorage(USER_KEY);
    if (!raw) {
      return null;
    }
    try {
      return JSON.parse(raw);
    } catch (e) {
      return null;
    }
  }

  function setAuth(token, user) {
    memoryToken = token || null;
    if (token) {
      writeStorage(TOKEN_KEY, token);
    } else {
      removeStorage(TOKEN_KEY);
    }
    if (user) {
      writeStorage(USER_KEY, JSON.stringify(user));
    } else {
      removeStorage(USER_KEY);
    }
  }

  function setUser(user) {
    if (user) {
      writeStorage(USER_KEY, JSON.stringify(user));
    } else {
      removeStorage(USER_KEY);
    }
  }

  /* 清空登录态：token + 用户快照 */
  function clearAuth() {
    memoryToken = null;
    removeStorage(TOKEN_KEY);
    removeStorage(USER_KEY);
  }

  /* ---------------- 错误对象 ---------------- */
  function ApiError(code, message, httpStatus) {
    this.name = 'ApiError';
    this.code = code;
    this.message = message;
    this.httpStatus = httpStatus || 0;
    if (Error.captureStackTrace) {
      Error.captureStackTrace(this, ApiError);
    }
  }

  ApiError.prototype = Object.create(Error.prototype);
  ApiError.prototype.constructor = ApiError;

  /* ---------------- 1002 跳登录 ---------------- */
  function isLoginPage() {
    return /(^|\/)login\.html$/i.test(global.location.pathname);
  }

  function currentPath() {
    var file = global.location.pathname.split('/').pop() || 'index.html';
    return file + global.location.search;
  }

  function redirectToLogin() {
    if (isLoginPage()) {
      return;
    }
    var back = currentPath();
    global.location.replace('login.html?redirect=' + encodeURIComponent(back));
  }

  /* ---------------- 统一请求 ---------------- */
  function request(method, path, body, options) {
    var opt = options || {};
    var headers = { Accept: 'application/json' };
    var token = currentAuthToken();
    if (token) {
      headers.Authorization = 'Bearer ' + token;
    }

    var init = {
      method: method,
      headers: headers,
      cache: 'no-store',
      credentials: 'omit'
    };

    if (body !== undefined && body !== null) {
      headers['Content-Type'] = 'application/json; charset=UTF-8';
      init.body = JSON.stringify(body);
    }

    var timeoutMs = typeof opt.timeoutMs === 'number' ? opt.timeoutMs : 5000;
    var timer = null;
    var controller = null;
    if (typeof global.AbortController === 'function') {
      controller = new global.AbortController();
      init.signal = controller.signal;
      timer = global.setTimeout(function () {
        controller.abort();
      }, timeoutMs);
    }

    function done() {
      if (timer !== null) {
        global.clearTimeout(timer);
        timer = null;
      }
    }

    return global.fetch(API_BASE + path, init)
      .catch(function (err) {
        done();
        if (err && err.name === 'AbortError') {
          throw new ApiError(-1, '请求超时（' + timeoutMs + 'ms），请稍后重试', 0);
        }
        throw new ApiError(
          -1,
          '无法连接后端服务（' + API_BASE + '），请确认 SpringBoot 后端已启动、端口 8080 可访问',
          0
        );
      })
      .then(function (res) {
        return res.text().then(function (text) {
          done();
          var payload = null;
          if (text) {
            try {
              payload = JSON.parse(text);
            } catch (e) {
              payload = null;
            }
          }

          /* 后端异常时可能返回非统一响应体（如 Spring 默认错误页），按网络/服务异常处理 */
          if (!payload || typeof payload.code !== 'number') {
            if (res.status === 401) {
              clearAuth();
              if (!opt.skipAuthRedirect) {
                redirectToLogin();
              }
              throw new ApiError(1002, '登录状态已失效，请重新登录', res.status);
            }
            throw new ApiError(
              -1,
              '服务返回格式异常（HTTP ' + res.status + '），请检查后端日志',
              res.status
            );
          }

          if (payload.code === 0) {
            return payload.data;
          }

          /* 契约 §0.1：1002 = 未登录 / token 失效 → 清登录态并跳登录页 */
          var isAuthError = payload.code === 1002 || res.status === 401;
          if (isAuthError) {
            clearAuth();
            if (!opt.skipAuthRedirect) {
              redirectToLogin();
            }
          }
          throw new ApiError(payload.code, payload.msg || '请求失败', res.status);
        });
      });
  }

  global.Api = {
    base: API_BASE,
    request: request,
    get: function (path, options) {
      return request('GET', path, null, options);
    },
    post: function (path, body, options) {
      return request('POST', path, body === undefined ? null : body, options);
    },
    put: function (path, body, options) {
      return request('PUT', path, body === undefined ? null : body, options);
    },
    del: function (path, options) {
      return request('DELETE', path, null, options);
    },
    token: currentAuthToken,
    user: currentUser,
    setAuth: setAuth,
    setUser: setUser,
    clearAuth: clearAuth,
    redirectToLogin: redirectToLogin,
    ApiError: ApiError
  };
})(window);
