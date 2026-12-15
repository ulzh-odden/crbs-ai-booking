package com.campus.booking.common;

/**
 * 业务异常：Service 层校验不通过时抛出，由 {@link GlobalExceptionHandler} 统一转成 {@code Result}。
 *
 * <p>错误码见 {@link ResultCode}；HTTP 状态码按契约 §0.1 自动映射
 * （1002→401、1003→403、1004→200、1001→200、5000→500）。</p>
 */
public class BizException extends RuntimeException {

    private static final long serialVersionUID = 1L;

    private final int code;

    /** 自定义 HTTP 状态码；0 表示按错误码的固定映射（契约 §0.1）。 */
    private final int httpStatus;

    /** 默认按业务规则不通过（1004）处理。 */
    public BizException(String msg) {
        this(ResultCode.BIZ_ERROR.getCode(), msg, 0);
    }

    public BizException(int code, String msg) {
        this(code, msg, 0);
    }

    public BizException(ResultCode resultCode) {
        this(resultCode.getCode(), resultCode.getDefaultMsg(), 0);
    }

    public BizException(ResultCode resultCode, String msg) {
        this(resultCode.getCode(), msg, 0);
    }

    private BizException(int code, String msg, int httpStatus) {
        super(msg);
        this.code = code;
        this.httpStatus = httpStatus;
    }

    public int getCode() {
        return code;
    }

    /** 自定义 HTTP 状态码；0 表示按 code 固定映射。 */
    public int getHttpStatus() {
        return httpStatus;
    }

    /** 便捷构造：参数校验失败（1001）。 */
    public static BizException param(String msg) {
        return new BizException(ResultCode.PARAM_ERROR.getCode(), msg, 0);
    }

    /** 便捷构造：业务规则不通过（1004）。 */
    public static BizException biz(String msg) {
        return new BizException(ResultCode.BIZ_ERROR.getCode(), msg, 0);
    }

    /**
     * 便捷构造：业务规则不通过（code 仍为 1004），但按 SRS 要求使用指定 HTTP 状态码。
     *
     * <p>典型场景：SRS 表 21/表 20 要求"选择超 24 小时日期返回 400 错误"——
     * code 保持契约统一的 1004（前端只判 code），HTTP 状态码用 400 以满足 SRS 的接口约定。</p>
     */
    public static BizException bizWithHttp(String msg, int httpStatus) {
        return new BizException(ResultCode.BIZ_ERROR.getCode(), msg, httpStatus);
    }

    /** 便捷构造：未登录 / token 失效（1002）。 */
    public static BizException unauthorized(String msg) {
        return new BizException(ResultCode.UNAUTHORIZED.getCode(), msg, 0);
    }

    /** 便捷构造：无权限（1003）。 */
    public static BizException forbidden(String msg) {
        return new BizException(ResultCode.FORBIDDEN.getCode(), msg, 0);
    }
}
