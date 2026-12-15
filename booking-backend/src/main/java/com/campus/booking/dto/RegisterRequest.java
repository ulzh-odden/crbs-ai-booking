package com.campus.booking.dto;

import lombok.Data;

import javax.validation.constraints.NotBlank;
import javax.validation.constraints.Pattern;
import javax.validation.constraints.Size;

/**
 * API-02 注册请求（契约 §3 API-02）。
 *
 * <p>校验规则：username 4–20 位、字母开头、字母数字下划线；password ≥ 6 位；
 * real_name ≥ 2 字；student_no 8–12 位数字。校验失败统一返回 1001，msg 指明字段。</p>
 */
@Data
public class RegisterRequest {

    @NotBlank(message = "登录账号不能为空")
    @Pattern(regexp = "^[A-Za-z][A-Za-z0-9_]{3,19}$",
            message = "登录账号需 4-20 位，字母开头，只能含字母、数字、下划线")
    private String username;

    @NotBlank(message = "登录密码不能为空")
    @Size(min = 6, max = 64, message = "密码长度需 6-64 位")
    private String password;

    @NotBlank(message = "真实姓名不能为空")
    @Size(min = 2, max = 50, message = "真实姓名至少 2 个字")
    private String realName;

    @NotBlank(message = "学号不能为空")
    @Pattern(regexp = "^\\d{8,12}$", message = "学号需为 8-12 位数字")
    private String studentNo;
}
