package com.campus.booking.ai.dto;

import lombok.Data;

import java.time.LocalDate;
import java.time.LocalTime;
import java.util.List;

/**
 * AI-02 POST /api/ai/parse-reservation 响应 data（契约 §2 字段逐项对应）。
 *
 * <p>JSON 字段名由全局 SNAKE_CASE 策略生成（如 roomType → room_type）。</p>
 */
@Data
public class ParseResponse {

    /** 用户原始输入 */
    private String text;
    /** local 或 llm */
    private String source;
    /** 是否发生降级（配置了 Key 但 LLM 失败/超时/输出非法） */
    private boolean degraded;
    /** 降级原因：llm_timeout / llm_error / llm_invalid_output；未降级为 null */
    private String degradedReason;
    /** 自然语言理解结果 */
    private Understanding understanding;
    /** 缺失项（date / room_type） */
    private List<String> missing;
    /** 提示信息（越窗、晚上时段、降级等） */
    private List<String> warnings;
    /** 候选方案：仅由真实库内空闲格生成，最多 8 条 */
    private List<Candidate> candidates;
    /** 无候选/缺项时的追问说明 */
    private String followUp;
    /** 可选条件（真实库内类型、窗口内日期、时段字典） */
    private Options options;
    /** 必须由前端二次确认后才可提交预约 */
    private boolean needConfirm;

    /** 理解结果。 */
    @Data
    public static class Understanding {
        private String intent;
        private String roomType;
        private String roomKeyword;
        private Integer people;
        private LocalDate date;
        private String dateText;
        private String period;
        private List<Integer> slotIds;
        private Integer durationHours;
        private boolean explicitSlots;
    }

    /** 候选方案（单个真实空闲格）。 */
    @Data
    public static class Candidate {
        private Long roomId;
        private String roomName;
        private String roomType;
        private String roomLocation;
        private Integer capacity;
        private LocalDate date;
        private Integer slotId;
        private LocalTime slotStartTime;
        private LocalTime slotEndTime;
        private String reason;
    }

    /** 可供用户改条件的真实选项。 */
    @Data
    public static class Options {
        private List<String> roomTypes;
        private List<LocalDate> dates;
        private List<SlotOption> slots;
    }

    /** 时段字典项。 */
    @Data
    public static class SlotOption {
        private Integer slotId;
        private LocalTime startTime;
        private LocalTime endTime;
    }
}
