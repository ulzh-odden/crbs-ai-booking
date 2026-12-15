package com.campus.booking.ai.dto;

import lombok.Data;

import javax.validation.constraints.NotBlank;
import javax.validation.constraints.Size;

/**
 * AI-02 POST /api/ai/parse-reservation 请求体。
 */
@Data
public class ParseRequest {

    /** 自然语言预约需求，1-300 字符（契约 §1 输入校验） */
    @NotBlank(message = "不能为空")
    @Size(min = 1, max = 300, message = "长度需在 1-300 个字符之间")
    private String text;
}
