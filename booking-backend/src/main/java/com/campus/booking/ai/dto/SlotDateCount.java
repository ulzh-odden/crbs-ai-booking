package com.campus.booking.ai.dto;

import lombok.Data;

import java.time.LocalDate;

/**
 * 高峰统计聚合行：某日期某时段的未删除预约行数（AI-06 历史统计）。
 */
@Data
public class SlotDateCount {

    private LocalDate slotDate;
    private Long slotId;
    private Long cnt;
}
