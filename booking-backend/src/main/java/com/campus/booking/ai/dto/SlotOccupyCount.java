package com.campus.booking.ai.dto;

import lombok.Data;

/**
 * 高峰统计聚合行：某日期某时段的有效占用数（AI-06 当前占用率）。
 */
@Data
public class SlotOccupyCount {

    private Long slotId;
    private Long cnt;
}
