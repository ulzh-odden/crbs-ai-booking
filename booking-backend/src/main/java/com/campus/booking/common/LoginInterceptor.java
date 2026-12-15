package com.campus.booking.common;

import com.campus.booking.entity.User;
import com.campus.booking.mapper.UserMapper;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.HttpMethod;
import org.springframework.stereotype.Component;
import org.springframework.util.AntPathMatcher;
import org.springframework.web.servlet.HandlerInterceptor;

import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.List;

/**
 * 登录拦截器：解析 {@code Authorization: Bearer <token>}，把当前用户放进 {@link UserContext}。
 *
 * <p>放行规则（契约 §1 权限列）：</p>
 * <ul>
 *   <li>匿名：POST /api/auth/login、POST /api/auth/register、GET /api/rooms、GET /api/rooms/{id}、
 *       GET /api/slots、GET /api/stats、GET /api/ai/status、POST /api/ai/qa、GET /api/ai/peak；</li>
 *   <li>其余 /api/** 必须携带有效 token，否则返回 1002（HTTP 401）——
 *       AI 接口中 /api/ai/parse-reservation、/api/ai/recommend、/api/ai/alternatives 必须登录；</li>
 *   <li>角色（ADMIN/STUDENT）校验放在 Controller/Service，通过 {@link UserContext#requireAdmin()} 抛 1003。</li>
 * </ul>
 *
 * <p>为什么不直接抛异常：拦截器里直接写响应，能保证 1002/1003 的 HTTP 状态码与契约 §0.1 完全一致。</p>
 */
@Component
public class LoginInterceptor implements HandlerInterceptor {

    private static final Logger log = LoggerFactory.getLogger(LoginInterceptor.class);

    private static final String AUTH_HEADER = "Authorization";
    private static final String BEARER_PREFIX = "Bearer ";

    /** 完全匿名（与请求方法无关）的路径；/api/ai/qa 为匿名 POST 问答（契约 §1 AI-05） */
    private static final List<String> ANONYMOUS_ANY = Arrays.asList(
            "/api/auth/login",
            "/api/auth/register",
            "/api/slots",
            "/api/stats",
            "/api/ai/qa"
    );

    /** 匿名 GET 路径（场地列表/详情未登录可浏览；AI 状态与高峰提醒为匿名 GET） */
    private static final List<String> ANONYMOUS_GET = Arrays.asList(
            "/api/rooms",
            "/api/rooms/*",
            "/api/ai/status",
            "/api/ai/peak"
    );

    private final AntPathMatcher matcher = new AntPathMatcher();

    private final JwtUtil jwtUtil;
    private final UserMapper userMapper;
    private final ObjectMapper objectMapper;

    public LoginInterceptor(JwtUtil jwtUtil, UserMapper userMapper, ObjectMapper objectMapper) {
        this.jwtUtil = jwtUtil;
        this.userMapper = userMapper;
        this.objectMapper = objectMapper;
    }

    @Override
    public boolean preHandle(HttpServletRequest request, HttpServletResponse response, Object handler)
            throws IOException {
        // CORS 预检请求直接放行（真正的放行配置在 WebMvcConfig#addCorsMappings）
        if (HttpMethod.OPTIONS.matches(request.getMethod())) {
            return true;
        }

        String path = request.getRequestURI();
        String method = request.getMethod();
        boolean anonymous = isAnonymous(path, method);

        // 1) 尝试解析 token（匿名接口也解析，便于 GET /api/rooms?include_deleted=true 判断管理员）
        String token = extractToken(request);
        boolean tokenResolved = false;
        if (token != null) {
            try {
                long userId = jwtUtil.parse(token);
                User user = userMapper.selectById(userId);
                if (user != null && "ACTIVE".equals(user.getAccountStatus())) {
                    UserContext.set(user);
                    tokenResolved = true;
                }
            } catch (BizException e) {
                // 匿名接口容忍过期/非法 token（按未登录处理）；受保护接口直接返回 1002
                if (!anonymous) {
                    return reject(response, e.getCode(), e.getMessage());
                }
                log.debug("[拦截器] 匿名接口忽略无效 token：{} {}", method, path);
            }
        }

        // 2) 匿名接口放行
        if (anonymous) {
            return true;
        }

        // 3) 受保护接口必须有有效登录态
        if (!tokenResolved || UserContext.get() == null) {
            return reject(response, ResultCode.UNAUTHORIZED.getCode(),
                    "未登录或登录已失效，请重新登录");
        }
        return true;
    }

    @Override
    public void afterCompletion(HttpServletRequest request, HttpServletResponse response, Object handler,
                                Exception ex) {
        UserContext.clear();
    }

    // ------------------------------------------------------------------

    private boolean isAnonymous(String path, String method) {
        if (ANONYMOUS_ANY.contains(path)) {
            return true;
        }
        if (HttpMethod.GET.matches(method)) {
            for (String pattern : ANONYMOUS_GET) {
                if (matcher.match(pattern, path)) {
                    return true;
                }
            }
        }
        return false;
    }

    private String extractToken(HttpServletRequest request) {
        String header = request.getHeader(AUTH_HEADER);
        if (header == null || header.isBlank()) {
            return null;
        }
        String value = header.trim();
        if (value.regionMatches(true, 0, BEARER_PREFIX, 0, BEARER_PREFIX.length())) {
            value = value.substring(BEARER_PREFIX.length()).trim();
        }
        return value.isEmpty() ? null : value;
    }

    /** 直接写 JSON 响应，保证 HTTP 状态码与契约一致（1002→401、1003→403）。 */
    private boolean reject(HttpServletResponse response, int code, String msg) throws IOException {
        int status = ResultCode.httpStatusOf(code);
        response.setStatus(status);
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());
        response.setContentType("application/json;charset=UTF-8");
        response.getWriter().write(objectMapper.writeValueAsString(Result.error(code, msg)));
        return false;
    }
}
