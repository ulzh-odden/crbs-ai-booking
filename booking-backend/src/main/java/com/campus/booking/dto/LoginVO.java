package com.campus.booking.dto;

import com.campus.booking.entity.User;
import lombok.Data;

/**
 * API-01 登录成功响应 data：{@code {"token":"…","user":{…}}}（契约 §3 API-01）。
 */
@Data
public class LoginVO {

    /** HMAC-SHA256 无状态 token，前端存 localStorage 的 crbs_token_v1 */
    private String token;

    /** 登录用户快照（不含 password_hash） */
    private User user;

    public LoginVO() {
    }

    public LoginVO(String token, User user) {
        this.token = token;
        this.user = user;
    }
}
