package com.campus.booking.common;

/**
 * 统一错误码（契约 §0.1）。
 *
 * <table>
 *   <tr><th>code</th><th>HTTP</th><th>含义</th></tr>
 *   <tr><td>0</td><td>200</td><td>成功</td></tr>
 *   <tr><td>1001</td><td>200</td><td>参数校验失败</td></tr>
 *   <tr><td>1002</td><td>401</td><td>未登录 / token 失效</td></tr>
 *   <tr><td>1003</td><td>403</td><td>无权限（角色不符）</td></tr>
 *   <tr><td>1004</td><td>200</td><td>业务规则不通过</td></tr>
 *   <tr><td>5000</td><td>500</td><td>服务器内部错误</td></tr>
 * </table>
 */
public enum ResultCode {

    /** 成功 */
    SUCCESS(0, "操作成功", 200),
    /** 参数校验失败（HTTP 仍是 200，前端按 code 判断） */
    PARAM_ERROR(1001, "参数校验失败", 200),
    /** 未登录 / token 失效（HTTP 401，前端清登录态跳登录页） */
    UNAUTHORIZED(1002, "登录已失效，请重新登录", 401),
    /** 无权限（HTTP 403） */
    FORBIDDEN(1003, "无权限执行该操作", 403),
    /** 业务规则不通过（HTTP 200，msg 即用户可见提示） */
    BIZ_ERROR(1004, "业务规则不通过", 200),
    /** 服务器内部错误（HTTP 500） */
    SERVER_ERROR(5000, "系统繁忙，请稍后重试", 500);

    private final int code;
    private final String defaultMsg;
    private final int httpStatus;

    ResultCode(int code, String defaultMsg, int httpStatus) {
        this.code = code;
        this.defaultMsg = defaultMsg;
        this.httpStatus = httpStatus;
    }

    public int getCode() {
        return code;
    }

    public String getDefaultMsg() {
        return defaultMsg;
    }

    public int getHttpStatus() {
        return httpStatus;
    }

    /**
     * 按业务错误码反查 HTTP 状态码（契约 §0.1 的固定映射）。
     */
    public static int httpStatusOf(int code) {
        for (ResultCode rc : values()) {
            if (rc.code == code) {
                return rc.httpStatus;
            }
        }
        return 200;
    }
}
