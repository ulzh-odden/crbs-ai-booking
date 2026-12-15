/* =====================================================================
   store.js —— 数据访问层（实验十三：由 localStorage/mock 切换为真实接口）
   ---------------------------------------------------------------------
   对外 API 名与实验四原型保持一致，页面渲染函数不用改；变化只有两点：
     1) 除 session.get() / dates.* 之外的读取与写操作都返回 Promise；
     2) 内部实现改为调用 js/api.js（SpringBoot 后端，端口 8080）。
   ---------------------------------------------------------------------
   本地缓存说明（因此部分“查询单条”提供同步版本）：
     · Store.init() 会预取 GET /api/slots 并校验登录态 GET /api/auth/me；
     · 列表接口返回后会把结果写入内存缓存；
     · 渲染辅助函数（roomName / slotText / userName）用 getCached() 读缓存，
       避免在渲染字符串时再次发请求；页面初始化时先 await 对应列表接口。
   ===================================================================== */

(function (global) {
  'use strict';

  var DEMO_PASSWORD = '123456';

  /* 实验四遗留的本地存储键：接入后端后不再使用，init() 时清理一次 */
  var LEGACY_KEYS = ['crbs_db_v1', 'crbs_session_v1', 'crbs_reg_users_v1'];

  /* 内存缓存 */
  var cache = {
    rooms: null,
    slots: [],
    users: null
  };

  /* ---------------- 日期工具（同步，使用浏览器本地日期） ---------------- */
  function pad(n) {
    return n < 10 ? '0' + n : '' + n;
  }

  function toDateStr(d) {
    return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate());
  }

  function today() {
    return toDateStr(new Date());
  }

  function tomorrow() {
    var d = new Date();
    d.setDate(d.getDate() + 1);
    return toDateStr(d);
  }

  /* “未来一天”= 今天与明天两天内可选（与契约 API-11 / API-12 一致） */
  function selectableDates() {
    return [today(), tomorrow()];
  }

  /* ---------------- 通用辅助 ---------------- */
  function asArray(value) {
    return Array.isArray(value) ? value : [];
  }

  function findById(list, id) {
    if (!list) {
      return null;
    }
    var target = Number(id);
    for (var i = 0; i < list.length; i++) {
      if (Number(list[i].id) === target) {
        return list[i];
      }
    }
    return null;
  }

  function cacheUpsert(room) {
    if (!room || !cache.rooms) {
      return;
    }
    for (var i = 0; i < cache.rooms.length; i++) {
      if (Number(cache.rooms[i].id) === Number(room.id)) {
        cache.rooms[i] = room;
        return;
      }
    }
    cache.rooms.push(room);
  }

  function cacheRemove(roomId) {
    if (!cache.rooms) {
      return;
    }
    cache.rooms = cache.rooms.filter(function (r) {
      return Number(r.id) !== Number(roomId);
    });
  }

  /* 统一把后端失败转成页面熟悉的 { ok:false, message } 结构 */
  function failResult(err) {
    return {
      ok: false,
      code: err && typeof err.code === 'number' ? err.code : -1,
      message: (err && err.message) || '请求失败，请稍后重试'
    };
  }

  /* ---------------- 登录态（同步快照：顶栏 / 权限拦截使用） ---------------- */
  var session = {
    /* 同步读取本地用户快照（契约 §0.2 的 crbs_user_v1），页面顶栏用它同步渲染 */
    get: function () {
      return Api.user();
    },

    /* 登录：POST /api/auth/login，成功写入 token + 用户快照 */
    login: function (username, password) {
      return Api.post('/api/auth/login', {
        username: username,
        password: password
      }).then(function (data) {
        if (!data || !data.token || !data.user) {
          throw new Api.ApiError(-1, '登录响应缺少 token 或用户信息', 200);
        }
        Api.setAuth(data.token, data.user);
        return { ok: true, user: data.user };
      }).catch(function (err) {
        return failResult(err);
      });
    },

    /* 注册：POST /api/auth/register（role 固定 STUDENT） */
    register: function (payload) {
      return Api.post('/api/auth/register', {
        username: payload.username,
        password: payload.password,
        real_name: payload.real_name,
        student_no: payload.student_no
      }).then(function (user) {
        return {
          ok: true,
          user: user,
          message: '注册成功，请使用新账号登录（演示环境口令统一为 123456）'
        };
      }).catch(function (err) {
        var msg = (err && err.message) || '注册失败，请稍后重试';
        /* 契约 API-02 的 1001 文案里带字段名，这里映射到表单字段做行内提示 */
        var field = 'username';
        if (msg.indexOf('学号') > -1) {
          field = 'student_no';
        } else if (msg.indexOf('密码') > -1) {
          field = 'password';
        } else if (msg.indexOf('姓名') > -1) {
          field = 'real_name';
        }
        var result = failResult(err);
        result.field = field;
        return result;
      });
    },

    /* 退出：后端 POST /api/auth/logout 仅为语义占位，前端丢弃 token 即完成 */
    logout: function () {
      Api.post('/api/auth/logout', null, { skipAuthRedirect: true }).catch(function () {
        /* token 可能已过期：退出语义由前端删除本地登录态完成，忽略接口错误 */
      });
      Api.clearAuth();
    }
  };

  /* ---------------- 场地 ---------------- */
  var rooms = {
    /* GET /api/rooms；ADMIN 场地管理页传 { includeDeleted: true } 查看已下线场地 */
    all: function (options) {
      var opt = options || {};
      var path = '/api/rooms' + (opt.includeDeleted ? '?include_deleted=true' : '');
      return Api.get(path).then(function (list) {
        cache.rooms = asArray(list);
        return cache.rooms.slice();
      });
    },

    /* GET /api/rooms/{id}；已下线 / 不存在（1004）返回 null，由页面渲染 404 区块 */
    get: function (id) {
      return Api.get('/api/rooms/' + encodeURIComponent(id)).then(function (room) {
        cacheUpsert(room);
        return room;
      }).catch(function (err) {
        if (err && err.code === 1004) {
          return null;
        }
        throw err;
      });
    },

    /* 同步读缓存：渲染辅助函数用（页面已 await rooms.all() / rooms.get()） */
    getCached: function (id) {
      return findById(cache.rooms, id);
    },

    add: function (payload) {
      return Api.post('/api/rooms', payload).then(function (room) {
        cacheUpsert(room);
        return room;
      });
    },

    update: function (id, payload) {
      return Api.put('/api/rooms/' + encodeURIComponent(id), payload).then(function (room) {
        cacheUpsert(room);
        return room;
      });
    },

    /* 逻辑删除（deleted = 1），历史预约仍可追溯 */
    remove: function (id) {
      return Api.del('/api/rooms/' + encodeURIComponent(id)).then(function () {
        cacheRemove(id);
        return true;
      });
    },

    /* 实验四遗留接口：接入后端后由数据库/后端负责数据重置，此处仅清空前端缓存 */
    reset: function () {
      cache.rooms = null;
      return Promise.resolve(true);
    }
  };

  /* ---------------- 时段字典 ---------------- */
  var slots = {
    /* GET /api/slots，按 sort_order 升序，且只含 enabled = 1 */
    all: function () {
      return Api.get('/api/slots').then(function (list) {
        cache.slots = asArray(list);
        return cache.slots.slice();
      });
    },

    /* 同步读缓存（Store.init() 已预取；渲染辅助函数用） */
    cached: function () {
      return cache.slots.slice();
    },

    getCached: function (id) {
      return findById(cache.slots, id);
    },

    /* 契约里没有单条时段接口，这里以缓存兜底，缓存为空时现取列表再匹配 */
    get: function (id) {
      var hit = findById(cache.slots, id);
      if (hit) {
        return Promise.resolve(hit);
      }
      return slots.all().then(function () {
        return findById(cache.slots, id);
      });
    }
  };

  /* ---------------- 预约 ---------------- */
  var reservations = {
    /* GET /api/reservations（ADMIN）；options.status 可选筛选 */
    all: function (options) {
      var opt = options || {};
      var path = '/api/reservations';
      if (opt.status) {
        path += '?status=' + encodeURIComponent(opt.status);
      }
      return Api.get(path).then(function (list) {
        return asArray(list);
      });
    },

    /* GET /api/reservations/mine（当前登录用户，含自己的姓名等增强字段） */
    byUser: function (userId) {
      /* userId 仅为兼容实验四签名，后端按 token 判定当前用户 */
      return Api.get('/api/reservations/mine').then(function (list) {
        return asArray(list);
      });
    },

    /* GET /api/rooms/{roomId}/matrix?date=...（free / taken / mine / expired 由后端算好） */
    matrix: function (roomId, slotDate, userId) {
      var path = '/api/rooms/' + encodeURIComponent(roomId) +
        '/matrix?date=' + encodeURIComponent(slotDate);
      return Api.get(path).then(function (list) {
        return asArray(list);
      });
    },

    /* POST /api/reservations；业务校验全部由后端完成（含唯一索引兜底） */
    create: function (payload) {
      return Api.post('/api/reservations', {
        room_id: Number(payload.roomId),
        slot_date: payload.slotDate,
        slot_id: Number(payload.slotId)
      }).then(function (record) {
        return { ok: true, data: record, message: '预约已提交，等待管理员审批' };
      }).catch(function (err) {
        return failResult(err);
      });
    },

    /* POST /api/reservations/{id}/cancel：学生取消本人 / 管理员强制取消 */
    cancel: function (id, reason) {
      return Api.post('/api/reservations/' + encodeURIComponent(id) + '/cancel', {
        reason: reason || null
      }).then(function () {
        return { ok: true, message: '已取消预约，该时段已释放' };
      }).catch(function (err) {
        return failResult(err);
      });
    },

    /* POST /api/reservations/{id}/approve（ADMIN） */
    approve: function (id) {
      return Api.post('/api/reservations/' + encodeURIComponent(id) + '/approve', null)
        .then(function () {
          return { ok: true, message: '已通过，该时段保持占用' };
        }).catch(function (err) {
          return failResult(err);
        });
    },

    /* POST /api/reservations/{id}/reject（ADMIN）；reason 为空时后端用默认文案 */
    reject: function (id, reason) {
      return Api.post('/api/reservations/' + encodeURIComponent(id) + '/reject', {
        reason: reason || null
      }).then(function () {
        return { ok: true, message: '已拒绝，该时段已释放' };
      }).catch(function (err) {
        return failResult(err);
      });
    },

    reset: function () {
      return Promise.resolve(true);
    }
  };

  /* ---------------- 用户（ADMIN 审批页显示姓名/学号） ---------------- */
  var users = {
    /* GET /api/users（ADMIN） */
    all: function () {
      return Api.get('/api/users').then(function (list) {
        cache.users = asArray(list);
        return cache.users.slice();
      });
    },

    getCached: function (id) {
      return findById(cache.users, id);
    },

    get: function (id) {
      var hit = findById(cache.users, id);
      if (hit) {
        return Promise.resolve(hit);
      }
      return users.all().then(function () {
        return findById(cache.users, id);
      });
    }
  };

  /* ---------------- 首屏统计：GET /api/stats（返回驼峰，兼容实验四渲染代码） ---------------- */
  function stats() {
    return Api.get('/api/stats').then(function (s) {
      var data = s || {};
      return {
        roomCount: data.room_count,
        openRoomCount: data.open_room_count,
        slotCount: data.slot_count,
        reservationCount: data.reservation_count,
        pendingCount: data.pending_count,
        raw: data
      };
    });
  }

  /* ---------------- 页面初始化：预取时段字典 + 校验登录态 ---------------- */
  function init() {
    /* 清理实验四遗留的本地 mock / 本地注册账号 / 本地 session */
    LEGACY_KEYS.forEach(function (key) {
      try {
        global.localStorage.removeItem(key);
      } catch (e) {
        /* ignore */
      }
    });

    var jobs = [
      slots.all()
    ];

    var token = Api.token();
    if (token) {
      /* 刷新页面时用 GET /api/auth/me 校验 token 并刷新用户快照；
         1002 → 清掉本地登录态（不在这里强制跳转，受限页面由 UI.requireLogin 处理） */
      jobs.push(Api.get('/api/auth/me', { skipAuthRedirect: true }).then(function (user) {
        Api.setUser(user);
      }).catch(function (err) {
        if (err && err.code === 1002) {
          Api.clearAuth();
        }
        /* 后端暂不可用等其它错误：保留本地快照，不影响公开页面浏览 */
      }));
    } else {
      /* 没有 token 时清掉可能残留的用户快照 */
      Api.clearAuth();
    }

    return Promise.all(jobs).then(function () {
      return true;
    });
  }

  global.Store = {
    init: init,
    session: session,
    users: users,
    rooms: rooms,
    slots: slots,
    reservations: reservations,
    stats: stats,
    dates: {
      today: today,
      tomorrow: tomorrow,
      selectable: selectableDates
    },
    DEMO_PASSWORD: DEMO_PASSWORD
  };
})(window);
