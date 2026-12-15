package com.campus.booking.controller;

import com.campus.booking.common.Result;
import com.campus.booking.common.UserContext;
import com.campus.booking.dto.LoginRequest;
import com.campus.booking.dto.LoginVO;
import com.campus.booking.dto.RegisterRequest;
import com.campus.booking.entity.User;
import com.campus.booking.service.UserService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import javax.validation.Valid;

/**
 * 认证接口（契约 §1）：API-01 登录、API-02 注册、API-03 当前用户、API-04 退出。
 */
@RestController
@RequestMapping("/api/auth")
public class AuthController {

    private final UserService userService;

    public AuthController(UserService userService) {
        this.userService = userService;
    }

    /** API-01 POST /api/auth/login（匿名） */
    @PostMapping("/login")
    public Result<LoginVO> login(@Valid @RequestBody LoginRequest request) {
        return Result.success(userService.login(request));
    }

    /** API-02 POST /api/auth/register（匿名，原型占位流程） */
    @PostMapping("/register")
    public Result<User> register(@Valid @RequestBody RegisterRequest request) {
        return Result.success(userService.register(request));
    }

    /** API-03 GET /api/auth/me（登录）：刷新页面校验 token、同步顶栏用户快照 */
    @GetMapping("/me")
    public Result<User> me() {
        User current = UserContext.requireUser();
        return Result.success(userService.currentUser(current.getId()));
    }

    /** API-04 POST /api/auth/logout（登录）：语义占位，token 由前端丢弃 */
    @PostMapping("/logout")
    public Result<Void> logout() {
        return Result.success();
    }
}
