package com.campus.booking.common;

import com.campus.booking.entity.User;

/**
 * 当前登录用户上下文（ThreadLocal）。
 *
 * <p>由 {@link LoginInterceptor} 在请求进入时写入、请求结束时清理；
 * Controller / Service 通过它取当前用户，避免每个方法都传 {@code HttpServletRequest}。</p>
 */
public final class UserContext {

    private static final ThreadLocal<User> HOLDER = new ThreadLocal<>();

    private UserContext() {
    }

    public static void set(User user) {
        HOLDER.set(user);
    }

    /** 可能为 null（匿名接口，如 GET /api/rooms）。 */
    public static User get() {
        return HOLDER.get();
    }

    public static void clear() {
        HOLDER.remove();
    }

    /** 取当前用户，未登录直接抛 1002。 */
    public static User requireUser() {
        User user = HOLDER.get();
        if (user == null) {
            throw BizException.unauthorized("未登录或登录已失效，请重新登录");
        }
        return user;
    }

    /** 取当前用户并要求 ADMIN 角色，否则抛 1003。 */
    public static User requireAdmin() {
        return requireAdmin("无权限：仅管理员可执行该操作");
    }

    /** 取当前用户并要求 ADMIN 角色，否则抛 1003（自定义文案）。 */
    public static User requireAdmin(String msg) {
        User user = requireUser();
        if (!"ADMIN".equals(user.getRole())) {
            throw BizException.forbidden(msg);
        }
        return user;
    }

    public static boolean isAdmin() {
        User user = HOLDER.get();
        return user != null && "ADMIN".equals(user.getRole());
    }

    public static Long currentUserId() {
        User user = HOLDER.get();
        return user == null ? null : user.getId();
    }
}
