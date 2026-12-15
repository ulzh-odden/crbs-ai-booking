package com.campus.booking.dto;

import lombok.Data;

import javax.validation.constraints.Size;

/**
 * 取消 / 拒绝的请求体：{@code {"reason":"课程冲突"}}（契约 §3 API-15 / API-17）。
 *
 * <p>整体可为空（POST 不传 body 也能调用），服务端按角色补默认文案。</p>
 */
@Data
public class ReasonRequest {

    @Size(max = 200, message = "原因不能超过 200 个字符")
    private String reason;
}
