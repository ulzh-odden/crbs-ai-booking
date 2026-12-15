package com.campus.booking.ai.dto;

import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.util.List;

/**
 * AI-01 GET /api/ai/status 响应 data（匿名）。
 *
 * <p>JSON 字段：mode / llm_enabled / model / provider / features。</p>
 */
@Data
@NoArgsConstructor
@AllArgsConstructor
public class AiStatusVO {

    /** llm 或 local */
    private String mode;
    /** 是否启用了 LLM 增强（配置了 AI_API_KEY） */
    private boolean llmEnabled;
    /** LLM 模型名；本地模式为 null */
    private String model;
    /** local-rules 或配置的 AI_API_BASE 域名 */
    private String provider;
    /** 支持的智能能力清单 */
    private List<String> features;
}
