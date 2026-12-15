package com.campus.booking.ai.dto;

import lombok.Data;

import java.util.List;

/**
 * AI-05 POST /api/ai/qa 响应 data（契约 §2 字段逐项对应）。
 */
@Data
public class QaResponse {

    private String answer;
    /** local 或 llm */
    private String source;
    private boolean degraded;
    private String degradedReason;
    /** 命中的 FAQ（最多 3 条，按 score 降序） */
    private List<Matched> matched;
    /** 推荐问题（热门问题 3 条） */
    private List<String> suggestions;

    /** 命中的 FAQ 摘要。 */
    @Data
    public static class Matched {
        private String id;
        private String question;
        /** FAQ 事实出处（SRS 章节 / 契约接口 / 实现位置） */
        private String source;
        private Double score;
    }
}
