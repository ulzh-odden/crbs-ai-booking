package com.campus.booking.common;

import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.InterceptorRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

/**
 * Spring MVC 配置：注册登录拦截器 + CORS（契约 §4 末尾）。
 *
 * <p>两种部署形态都要兼容：</p>
 * <ul>
 *   <li>本地前后端分离：前端 8081/5500 访问后端 8080，需要放行跨域；</li>
 *   <li>云端单 jar（Railway/Render/Sealos/cloudflared）：浏览器访问的是公网域名，同源 POST/PUT/DELETE
 *       仍会携带 {@code Origin: https://公网域名}；请求经反向代理到达容器时内部地址是
 *       {@code http://localhost:8080}，Spring 会按“Origin 与请求 host 不一致”判为跨域并校验白名单，
 *       原白名单只有 localhost:8081/5500 → 直接返回纯文本 403 "Invalid CORS request"
 *       （前端表现为“服务返回格式异常（HTTP 403）”）。</li>
 * </ul>
 *
 * <p>因此改用 {@code allowedOriginPatterns("*")}：允许任意来源的浏览器请求（含被反代改写的同源请求）。
 * 认证使用 Authorization: Bearer Token（不依赖 Cookie，allowCredentials=false），
 * 演示环境公开访问无 Cookie 泄露风险；若未来需要收紧，可改为具体域名列表或开启
 * {@code server.forward-headers-strategy} 并用转发头还原外部地址。</p>
 */
@Configuration
public class WebMvcConfig implements WebMvcConfigurer {

    private final LoginInterceptor loginInterceptor;

    public WebMvcConfig(LoginInterceptor loginInterceptor) {
        this.loginInterceptor = loginInterceptor;
    }

    @Override
    public void addInterceptors(InterceptorRegistry registry) {
        registry.addInterceptor(loginInterceptor)
                .addPathPatterns("/api/**")
                .order(1);
    }

    @Override
    public void addCorsMappings(CorsRegistry registry) {
        registry.addMapping("/**")
                .allowedOriginPatterns("*")
                .allowedMethods("GET", "POST", "PUT", "DELETE", "OPTIONS")
                .allowedHeaders("Authorization", "Content-Type", "Accept", "Origin", "X-Requested-With")
                .exposedHeaders("Authorization")
                .allowCredentials(false)
                .maxAge(3600);
    }
}
