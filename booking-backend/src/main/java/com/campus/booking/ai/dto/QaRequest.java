package com.campus.booking.ai.dto;

import lombok.Data;

import javax.validation.constraints.NotBlank;
import javax.validation.constraints.Size;

/**
 * AI-05 POST /api/ai/qa 请求体。
 */
@Data
public class QaRequest {

    /** 用户问题，1-300 字符 */
    @NotBlank(message = "不能为空")
    @Size(min = 1, max = 300, message = "长度需在 1-300 个字符之间")
    private String question;
}
