package com.campus.booking.ai.dto;

import lombok.Data;

/**
 * AI-04 POST /api/ai/alternatives 请求体（预约失败时的参数）。
 *
 * <p>slot_date 用 String 接收，服务层统一解析：格式非法 → 1001；超出今天/明天 → conflict.reason=DATE_OUT_OF_RANGE。</p>
 */
@Data
public class AlternativesRequest {

    private Long roomId;
    private String slotDate;
    private Long slotId;
}
