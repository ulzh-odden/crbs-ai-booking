package com.campus.booking.ai.dto;

import lombok.Data;

import java.time.LocalDate;
import java.time.LocalTime;
import java.util.List;

/**
 * AI-03 POST /api/ai/recommend 响应 data（契约 §2 字段逐项对应）。
 */
@Data
public class RecommendResponse {

    /** 实际推荐所依据的日期（今天/明天；发生顺延时为顺延后的日期） */
    private LocalDate date;
    /** 始终 local（recommend 不走 LLM） */
    private String source;
    private boolean degraded;
    private String degradedReason;
    /** 请求条件回显 */
    private Query query;
    /** 推荐结果，最多 8 条，按 score 降序、同分按 slot_id/room_id 升序 */
    private List<Recommendation> recommendations;
    private String summary;
    private List<String> warnings;
    private boolean needConfirm;

    /** 请求条件回显。 */
    @Data
    public static class Query {
        private LocalDate date;
        private String roomType;
        private Integer people;
        private String period;
    }

    /** 单条推荐。 */
    @Data
    public static class Recommendation {
        private Integer rank;
        private Long roomId;
        private String roomName;
        private String roomType;
        private String roomLocation;
        private Integer capacity;
        private Integer slotId;
        private LocalTime slotStartTime;
        private LocalTime slotEndTime;
        private Integer score;
        private List<String> reasons;
        private String peakLabel;
    }
}
