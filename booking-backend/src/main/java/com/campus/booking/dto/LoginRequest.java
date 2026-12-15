package com.campus.booking.dto;

import lombok.Data;

import javax.validation.constraints.NotBlank;

/**
 * API-01 登录请求（契约 §3 API-01）。
 */
@Data
public class LoginRequest {

    @NotBlank(message = "登录账号不能为空")
    private String username;

    @NotBlank(message = "登录密码不能为空")
    private String password;
}
