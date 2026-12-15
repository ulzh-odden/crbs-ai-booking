package com.campus.booking.controller;

import com.campus.booking.common.Result;
import com.campus.booking.common.UserContext;
import com.campus.booking.entity.User;
import com.campus.booking.service.UserService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

/**
 * 用户管理接口（契约 §1）：API-18。
 */
@RestController
@RequestMapping("/api/users")
public class UserController {

    private final UserService userService;

    public UserController(UserService userService) {
        this.userService = userService;
    }

    /** API-18 GET /api/users（ADMIN）：deleted = 0，不含 password_hash */
    @GetMapping
    public Result<List<User>> list() {
        UserContext.requireAdmin("无权限：仅管理员可查看用户列表");
        return Result.success(userService.listUsers());
    }
}
