package com.campus.booking.ai.dto;

import lombok.Data;

import java.time.LocalDate;
import java.time.LocalTime;
import java.util.List;

/**
 * AI-06 GET /api/ai/peak 响应 data（契约 §2 字段逐项对应）。
 */
@Data
public class PeakResponse {

    private LocalDate date;
    /** 全量未删除预约记录数（样本数） */
    private Integer sampleSize;
    /** 样本声明（必须写明样本数） */
    private String disclaimer;
    /** 8 个时段的当前占用统计 */
    private List<SlotPeak> slots;
    /** 历史统计提示（样本数 < 5 时仅 1 条并强调样本较少） */
    private List<String> tips;
    /** 星期几 + 时段的历史最高占用提示；无数据时为「暂无历史数据」 */
    private String weekdayHint;

    /** 单个时段的当前占用情况。 */
    @Data
    public static class SlotPeak {
        private Integer slotId;
        private LocalTime startTime;
        private LocalTime endTime;
        /** 空闲 / 较忙 / 紧张 */
        private String label;
        private Integer occupied;
        /** 当前 OPEN 且未删除的场地数 */
        private Integer rooms;
        private Double rate;
        private String tip;
    }
}
