package com.campus.booking.ai;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.stereotype.Component;

import java.net.URI;

/**
 * AI 能力配置（契约 §3）：前缀 {@code app.ai}。
 *
 * <p>字段均带安全默认值：即使 application.yml 未配置 {@code app.ai.*} 也能正常启动；
 * {@code api-key} 为空即纯本地规则模式（不发起任何外部请求）。</p>
 *
 * <p>禁止硬编码真实 Key：值来自环境变量 {@code AI_API_KEY / AI_API_BASE / AI_MODEL / AI_TIMEOUT_MS}。</p>
 */
@Component
@ConfigurationProperties(prefix = "app.ai")
public class AiProperties {

    /** LLM API Key；空 = 关闭 LLM（本地规则模式） */
    private String apiKey = "";
    /** OpenAI 兼容 API 基址（默认 DeepSeek） */
    private String apiBase = "https://api.deepseek.com/v1";
    /** 模型名 */
    private String model = "deepseek-chat";
    /** 单次调用超时（毫秒） */
    private long timeoutMs = 8000L;
    /** 总开关（默认启用；只有配置了 Key 才会真正生效） */
    private boolean enabled = true;

    /** 是否真正启用 LLM：总开关打开且配置了非空 Key。 */
    public boolean llmActive() {
        return enabled && apiKey != null && !apiKey.trim().isEmpty();
    }

    /** 对外展示的 provider：本地为 local-rules，启用 LLM 时为配置的 API 域名。 */
    public String providerName() {
        if (!llmActive()) {
            return "local-rules";
        }
        String base = apiBase == null ? "" : apiBase.trim();
        try {
            String host = URI.create(base).getHost();
            if (host != null && !host.isBlank()) {
                return host;
            }
        } catch (IllegalArgumentException ignored) {
            // 配置的 base 不是合法 URI 时回退为原值摘要
        }
        return base.isEmpty() ? "llm" : base;
    }

    public String getApiKey() {
        return apiKey;
    }

    public void setApiKey(String apiKey) {
        this.apiKey = apiKey;
    }

    public String getApiBase() {
        return apiBase;
    }

    public void setApiBase(String apiBase) {
        this.apiBase = apiBase;
    }

    public String getModel() {
        return model;
    }

    public void setModel(String model) {
        this.model = model;
    }

    public long getTimeoutMs() {
        return timeoutMs;
    }

    public void setTimeoutMs(long timeoutMs) {
        this.timeoutMs = timeoutMs;
    }

    public boolean isEnabled() {
        return enabled;
    }

    public void setEnabled(boolean enabled) {
        this.enabled = enabled;
    }
}
