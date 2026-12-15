package com.campus.booking.ai;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ArrayNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Component;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

/**
 * 可选 LLM 客户端（契约 §3）：OpenAI 兼容 {@code /chat/completions}，使用 JDK {@link HttpClient}。
 *
 * <p>这里只负责「调用 + 取文本」，任何失败（无 Key / 超时 / HTTP 非 2xx / 响应非法 / 网络异常）
 * 都返回 {@link Outcome#failure(String)}，绝不抛异常、绝不阻塞请求；是否降级由上层决定。</p>
 *
 * <p>安全：不记录 API Key 与完整请求；日志只打 provider / 状态码 / 耗时等摘要。</p>
 */
@Component
public class LlmClient {

    private static final Logger log = LoggerFactory.getLogger(LlmClient.class);

    /** 降级原因（契约 §2 AI-02 枚举） */
    public static final String REASON_NO_API_KEY = "no_api_key";
    public static final String REASON_TIMEOUT = "llm_timeout";
    public static final String REASON_ERROR = "llm_error";
    public static final String REASON_INVALID_OUTPUT = "llm_invalid_output";

    private static final long DEFAULT_TIMEOUT_MS = 8000L;

    private final AiProperties properties;
    private final ObjectMapper objectMapper;
    private final HttpClient httpClient;

    public LlmClient(AiProperties properties, ObjectMapper objectMapper) {
        this.properties = properties;
        this.objectMapper = objectMapper;
        long timeout = properties.getTimeoutMs() > 0 ? properties.getTimeoutMs() : DEFAULT_TIMEOUT_MS;
        long connect = Math.min(timeout, 5000L);
        this.httpClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofMillis(Math.max(connect, 500L)))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();
    }

    /** 调用结果：成功携带文本；失败携带降级原因。 */
    public static final class Outcome {
        private final boolean ok;
        private final String content;
        private final String reason;

        private Outcome(boolean ok, String content, String reason) {
            this.ok = ok;
            this.content = content;
            this.reason = reason;
        }

        public static Outcome success(String content) {
            return new Outcome(true, content, null);
        }

        public static Outcome failure(String reason) {
            return new Outcome(false, null, reason);
        }

        public boolean isOk() {
            return ok;
        }

        public String getContent() {
            return content;
        }

        public String getReason() {
            return reason;
        }
    }

    /**
     * 调用 chat/completions 并返回助手文本。
     *
     * <p>请求体：{@code {model, messages:[{role:"system"},{role:"user"}], temperature:0.2, max_tokens:800}}；
     * 解析 {@code choices[0].message.content}。任何失败返回 failure，不抛出。</p>
     */
    public Outcome chat(String systemPrompt, String userPrompt) {
        if (!properties.llmActive()) {
            return Outcome.failure(REASON_NO_API_KEY);
        }
        long timeout = properties.getTimeoutMs() > 0 ? properties.getTimeoutMs() : DEFAULT_TIMEOUT_MS;
        String url = resolveUrl();
        long started = System.currentTimeMillis();
        try {
            ObjectNode body = objectMapper.createObjectNode();
            String model = properties.getModel() == null || properties.getModel().trim().isEmpty()
                    ? "deepseek-chat" : properties.getModel().trim();
            body.put("model", model);
            ArrayNode messages = body.putArray("messages");
            ObjectNode system = messages.addObject();
            system.put("role", "system");
            system.put("content", systemPrompt == null ? "" : systemPrompt);
            ObjectNode user = messages.addObject();
            user.put("role", "user");
            user.put("content", userPrompt == null ? "" : userPrompt);
            body.put("temperature", 0.2);
            body.put("max_tokens", 800);

            HttpRequest request = HttpRequest.newBuilder(URI.create(url))
                    .timeout(Duration.ofMillis(timeout))
                    .header("Content-Type", "application/json")
                    .header("Accept", "application/json")
                    .header("Authorization", "Bearer " + properties.getApiKey().trim())
                    .POST(HttpRequest.BodyPublishers.ofString(objectMapper.writeValueAsString(body), StandardCharsets.UTF_8))
                    .build();

            HttpResponse<String> response = httpClient.send(request, HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));
            long cost = System.currentTimeMillis() - started;
            int status = response.statusCode();
            if (status < 200 || status >= 300) {
                log.warn("[AI-LLM] 非 2xx 响应，回退本地规则：http={} provider={} model={} costMs={}",
                        status, properties.providerName(), model, cost);
                return Outcome.failure(REASON_ERROR);
            }
            JsonNode root = objectMapper.readTree(response.body());
            JsonNode content = root == null ? null : root.path("choices").path(0).path("message").path("content");
            if (content == null || !content.isTextual() || content.asText().trim().isEmpty()) {
                log.warn("[AI-LLM] 响应缺少 choices[0].message.content，回退本地规则：provider={} costMs={}",
                        properties.providerName(), cost);
                return Outcome.failure(REASON_ERROR);
            }
            String text = content.asText();
            log.info("[AI-LLM] 调用成功：provider={} model={} chars={} costMs={}",
                    properties.providerName(), model, text.length(), cost);
            return Outcome.success(text);
        } catch (HttpTimeoutException e) {
            log.warn("[AI-LLM] 调用超时（{}ms），回退本地规则：provider={}", timeout, properties.providerName());
            return Outcome.failure(REASON_TIMEOUT);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            log.warn("[AI-LLM] 调用被中断，回退本地规则：provider={}", properties.providerName());
            return Outcome.failure(REASON_ERROR);
        } catch (Exception e) {
            log.warn("[AI-LLM] 调用失败（{}），回退本地规则：provider={}",
                    e.getClass().getSimpleName(), properties.providerName());
            return Outcome.failure(REASON_ERROR);
        }
    }

    /** 从 LLM 文本中提取 JSON 对象：容错 Markdown 代码围栏与前后说明文字；无法解析返回 null。 */
    public JsonNode extractJsonObject(String content) {
        if (content == null || content.trim().isEmpty()) {
            return null;
        }
        String text = stripCodeFence(content);
        int start = text.indexOf('{');
        int end = text.lastIndexOf('}');
        if (start < 0 || end <= start) {
            return null;
        }
        try {
            JsonNode node = objectMapper.readTree(text.substring(start, end + 1));
            return node != null && node.isObject() ? node : null;
        } catch (Exception e) {
            return null;
        }
    }

    /** 去掉 Markdown 代码围栏（``` / ```json 开头与结尾），返回正文。 */
    public String stripCodeFence(String content) {
        if (content == null) {
            return "";
        }
        String text = content.trim();
        if (text.startsWith("```")) {
            int firstLineEnd = text.indexOf('\n');
            if (firstLineEnd > 0) {
                text = text.substring(firstLineEnd + 1);
            } else {
                text = text.substring(3);
            }
            text = text.trim();
            if (text.endsWith("```")) {
                text = text.substring(0, text.length() - 3);
            }
        }
        return text.trim();
    }

    /** 拼接 OpenAI 兼容的 chat/completions 地址；base 非法时返回空串，由调用处 URI 解析失败兜底。 */
    private String resolveUrl() {
        String base = properties.getApiBase() == null ? "" : properties.getApiBase().trim();
        if (base.isEmpty()) {
            base = "https://api.deepseek.com/v1";
        }
        while (base.endsWith("/")) {
            base = base.substring(0, base.length() - 1);
        }
        return base.endsWith("/chat/completions") ? base : base + "/chat/completions";
    }
}
