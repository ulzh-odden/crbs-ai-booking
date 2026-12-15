package com.campus.booking.common;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Component;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;

/**
 * 无状态 token 工具：HMAC-SHA256 签名，格式 {@code userId.expire.signature}（契约 §0.2）。
 *
 * <ul>
 *   <li>{@code userId}：登录用户主键；</li>
 *   <li>{@code expire}：过期时间戳（毫秒）；</li>
 *   <li>{@code signature}：{@code HMAC-SHA256(userId + "." + expire, secret)} 的小写十六进制；</li>
 *   <li>有效期 2 小时（{@code app.token.expire-hours}，SRS 表 25 严格规定）；无状态，服务端不存库，退出登录由前端丢弃 token。</li>
 * </ul>
 */
@Component
public class JwtUtil {

    private static final String HMAC_SHA256 = "HmacSHA256";

    @Value("${app.token.secret}")
    private String secret;

    @Value("${app.token.expire-hours:2}")
    private long expireHours;

    /**
     * 生成 token。
     *
     * @param userId 用户主键
     * @return {@code userId.expire.signature}
     */
    public String generate(long userId) {
        long expire = System.currentTimeMillis() + expireHours * 3600L * 1000L;
        String payload = userId + "." + expire;
        return payload + "." + sign(payload);
    }

    /**
     * 校验并解析 token。
     *
     * @param token 前端 {@code Authorization: Bearer <token>} 中的 token 部分
     * @return 用户主键
     * @throws BizException code=1002：token 缺失 / 格式错误 / 签名不合法 / 已过期
     */
    public long parse(String token) {
        if (token == null || token.isBlank()) {
            throw BizException.unauthorized("未登录或登录已失效，请重新登录");
        }
        String[] parts = token.trim().split("\\.");
        if (parts.length != 3) {
            throw BizException.unauthorized("登录凭证格式不正确，请重新登录");
        }
        long userId;
        long expire;
        try {
            userId = Long.parseLong(parts[0]);
            expire = Long.parseLong(parts[1]);
        } catch (NumberFormatException e) {
            throw BizException.unauthorized("登录凭证格式不正确，请重新登录");
        }
        String expected = sign(parts[0] + "." + parts[1]);
        boolean match = MessageDigest.isEqual(
                expected.getBytes(StandardCharsets.UTF_8),
                parts[2].getBytes(StandardCharsets.UTF_8));
        if (!match) {
            throw BizException.unauthorized("登录凭证无效，请重新登录");
        }
        if (System.currentTimeMillis() > expire) {
            throw BizException.unauthorized("登录已过期，请重新登录");
        }
        return userId;
    }

    /** HMAC-SHA256 签名，返回小写十六进制。 */
    private String sign(String payload) {
        try {
            Mac mac = Mac.getInstance(HMAC_SHA256);
            mac.init(new SecretKeySpec(secret.getBytes(StandardCharsets.UTF_8), HMAC_SHA256));
            byte[] digest = mac.doFinal(payload.getBytes(StandardCharsets.UTF_8));
            StringBuilder sb = new StringBuilder(digest.length * 2);
            for (byte b : digest) {
                sb.append(Character.forDigit((b >> 4) & 0xF, 16));
                sb.append(Character.forDigit(b & 0xF, 16));
            }
            return sb.toString();
        } catch (Exception e) {
            throw new IllegalStateException("token 签名失败：HMAC-SHA256 不可用", e);
        }
    }
}
