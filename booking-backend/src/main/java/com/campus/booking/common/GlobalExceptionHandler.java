package com.campus.booking.common;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.validation.BindException;
import org.springframework.validation.FieldError;
import org.springframework.web.HttpMediaTypeNotSupportedException;
import org.springframework.web.HttpRequestMethodNotSupportedException;
import org.springframework.web.bind.MethodArgumentNotValidException;
import org.springframework.web.bind.MissingServletRequestParameterException;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;
import org.springframework.web.method.annotation.MethodArgumentTypeMismatchException;
import org.springframework.web.servlet.NoHandlerFoundException;

import javax.validation.ConstraintViolation;
import javax.validation.ConstraintViolationException;
import java.util.List;
import java.util.stream.Collectors;

/**
 * 全局异常处理：所有异常统一转成 {@code Result{code,msg,data}}，
 * HTTP 状态码按契约 §0.1 映射。
 *
 * <p>约定：业务校验抛 {@link BizException}；参数校验失败由 Spring 的 Validator 抛出，这里统一转 1001；
 * 兜底异常转 5000，并打印完整堆栈到后端控制台（联调分层定位用）。</p>
 */
@RestControllerAdvice
public class GlobalExceptionHandler {

    private static final Logger log = LoggerFactory.getLogger(GlobalExceptionHandler.class);

    /** 业务异常：文案已经是给用户看的提示，原样返回。 */
    @ExceptionHandler(BizException.class)
    public ResponseEntity<Result<Void>> handleBizException(BizException e) {
        log.warn("[业务异常] code={} http={} msg={}", e.getCode(), e.getHttpStatus(), e.getMessage());
        int httpStatus = e.getHttpStatus() > 0
                ? e.getHttpStatus()
                : ResultCode.httpStatusOf(e.getCode());
        return ResponseEntity.status(httpStatus).body(Result.error(e.getCode(), e.getMessage()));
    }

    /** @RequestBody + @Valid 校验失败。 */
    @ExceptionHandler(MethodArgumentNotValidException.class)
    public ResponseEntity<Result<Void>> handleMethodArgumentNotValid(MethodArgumentNotValidException e) {
        String msg = fieldMessage(e.getBindingResult().getFieldErrors());
        log.warn("[参数校验失败] {}", msg);
        return build(ResultCode.PARAM_ERROR.getCode(), msg);
    }

    /** 表单 / Query 对象绑定校验失败。 */
    @ExceptionHandler(BindException.class)
    public ResponseEntity<Result<Void>> handleBindException(BindException e) {
        String msg = fieldMessage(e.getBindingResult().getFieldErrors());
        log.warn("[参数校验失败] {}", msg);
        return build(ResultCode.PARAM_ERROR.getCode(), msg);
    }

    /** 方法参数级校验（@Validated + @NotBlank 等）失败。 */
    @ExceptionHandler(ConstraintViolationException.class)
    public ResponseEntity<Result<Void>> handleConstraintViolation(ConstraintViolationException e) {
        String msg = e.getConstraintViolations().stream()
                .map(ConstraintViolation::getMessage)
                .collect(Collectors.joining("；"));
        log.warn("[参数校验失败] {}", msg);
        return build(ResultCode.PARAM_ERROR.getCode(), msg);
    }

    /** 缺少必填 Query 参数。 */
    @ExceptionHandler(MissingServletRequestParameterException.class)
    public ResponseEntity<Result<Void>> handleMissingParam(MissingServletRequestParameterException e) {
        String msg = toSnakeCase(e.getParameterName()) + "：缺少必填参数";
        log.warn("[参数校验失败] {}", msg);
        return build(ResultCode.PARAM_ERROR.getCode(), msg);
    }

    /** 参数类型不匹配（如 id 传了非数字）。 */
    @ExceptionHandler(MethodArgumentTypeMismatchException.class)
    public ResponseEntity<Result<Void>> handleTypeMismatch(MethodArgumentTypeMismatchException e) {
        String msg = toSnakeCase(e.getName()) + "：参数类型不正确";
        log.warn("[参数校验失败] {}", msg);
        return build(ResultCode.PARAM_ERROR.getCode(), msg);
    }

    /** 请求体不是合法 JSON / 字段类型不匹配。 */
    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ResponseEntity<Result<Void>> handleNotReadable(HttpMessageNotReadableException e) {
        log.warn("[参数校验失败] 请求体解析失败: {}", e.getMessage());
        return build(ResultCode.PARAM_ERROR.getCode(), "请求体格式不正确，应为合法的 JSON");
    }

    /** Content-Type 不支持。 */
    @ExceptionHandler(HttpMediaTypeNotSupportedException.class)
    public ResponseEntity<Result<Void>> handleMediaType(HttpMediaTypeNotSupportedException e) {
        return build(ResultCode.PARAM_ERROR.getCode(), "请求头 Content-Type 必须为 application/json");
    }

    /** 请求方法不支持（如把 POST 写成 GET）。 */
    @ExceptionHandler(HttpRequestMethodNotSupportedException.class)
    public ResponseEntity<Result<Void>> handleMethodNotSupported(HttpRequestMethodNotSupportedException e) {
        return build(ResultCode.PARAM_ERROR.getCode(), "请求方法不支持：" + e.getMethod());
    }

    /** 404（未匹配任何接口）。 */
    @ExceptionHandler(NoHandlerFoundException.class)
    public ResponseEntity<Result<Void>> handleNoHandler(NoHandlerFoundException e) {
        return build(ResultCode.PARAM_ERROR.getCode(), "接口不存在：" + e.getRequestURL());
    }

    /** 数据库唯一约束冲突兜底（预约冲突/用户名重复等，Service 内一般已提前捕获并给出精确文案）。 */
    @ExceptionHandler(DuplicateKeyException.class)
    public ResponseEntity<Result<Void>> handleDuplicateKey(DuplicateKeyException e) {
        log.warn("[唯一约束冲突] {}", e.getMostSpecificCause().getMessage());
        return build(ResultCode.BIZ_ERROR.getCode(), "数据已存在，请勿重复提交");
    }

    /** 兜底：未知异常 → 5000，前端 toast「系统繁忙，请稍后重试」。 */
    @ExceptionHandler(Exception.class)
    public ResponseEntity<Result<Void>> handleException(Exception e) {
        log.error("[服务器内部错误] {}", e.getMessage(), e);
        return build(ResultCode.SERVER_ERROR.getCode(), ResultCode.SERVER_ERROR.getDefaultMsg());
    }

    // ------------------------------------------------------------------

    private ResponseEntity<Result<Void>> build(int code, String msg) {
        return ResponseEntity.status(ResultCode.httpStatusOf(code)).body(Result.error(code, msg));
    }

    /**
     * 取第一条字段错误，拼成「字段名：提示」，满足契约 §3 对 1001 的要求（msg 指明哪个字段）。
     */
    private String fieldMessage(List<FieldError> errors) {
        if (errors == null || errors.isEmpty()) {
            return ResultCode.PARAM_ERROR.getDefaultMsg();
        }
        FieldError first = errors.get(0);
        return toSnakeCase(first.getField()) + "：" + first.getDefaultMessage();
    }

    /** Java 属性名 -> JSON 字段名（realName -> real_name），与全局 SNAKE_CASE 保持一致。 */
    private String toSnakeCase(String name) {
        if (name == null || name.isEmpty()) {
            return "参数";
        }
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < name.length(); i++) {
            char c = name.charAt(i);
            if (Character.isUpperCase(c)) {
                if (i > 0) {
                    sb.append('_');
                }
                sb.append(Character.toLowerCase(c));
            } else {
                sb.append(c);
            }
        }
        return sb.toString();
    }
}
