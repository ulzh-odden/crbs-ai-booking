package com.campus.booking.service;

import com.baomidou.mybatisplus.core.conditions.query.LambdaQueryWrapper;
import com.campus.booking.common.BizException;
import com.campus.booking.common.JwtUtil;
import com.campus.booking.common.ResultCode;
import com.campus.booking.dto.LoginRequest;
import com.campus.booking.dto.LoginVO;
import com.campus.booking.dto.RegisterRequest;
import com.campus.booking.entity.User;
import com.campus.booking.mapper.UserMapper;
import org.mindrot.jbcrypt.BCrypt;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDateTime;

/**
 * 用户 / 认证服务（API-01、API-02、API-03、API-04、API-18 的数据部分）。
 *
 * <p>登录校验顺序与文案严格按契约 §3 API-01；密码用 BCrypt 校验（库内是真实哈希）。</p>
 */
@Service
public class UserService {

    private static final Logger log = LoggerFactory.getLogger(UserService.class);

    /** BCrypt 10 轮，与库内已有哈希强度保持一致 */
    private static final int BCRYPT_ROUNDS = 10;

    private final UserMapper userMapper;
    private final JwtUtil jwtUtil;

    public UserService(UserMapper userMapper, JwtUtil jwtUtil) {
        this.userMapper = userMapper;
        this.jwtUtil = jwtUtil;
    }

    /**
     * API-01 登录。
     *
     * <p>失败文案：账号不存在 →「账号不存在，请检查学号/工号」；账号停用 →「该账号已停用，请联系管理员」；
     * 密码错误 →「密码错误，演示环境统一口令为 123456」。</p>
     */
    public LoginVO login(LoginRequest request) {
        String username = trim(request.getUsername());
        String password = request.getPassword();

        LambdaQueryWrapper<User> wrapper = new LambdaQueryWrapper<>();
        wrapper.eq(User::getUsername, username);
        User user = userMapper.selectOne(wrapper);

        if (user == null) {
            throw BizException.biz("账号不存在，请检查学号/工号");
        }
        if (!"ACTIVE".equals(user.getAccountStatus())) {
            throw BizException.biz("该账号已停用，请联系管理员");
        }
        if (!BCrypt.checkpw(password, user.getPasswordHash())) {
            throw BizException.biz("密码错误，演示环境统一口令为 123456");
        }

        String token = jwtUtil.generate(user.getId());
        log.info("[API-01 登录] username={} role={} userId={}", user.getUsername(), user.getRole(), user.getId());
        return new LoginVO(token, user);
    }

    /**
     * API-02 注册（原型占位流程，正式环境走统一认证）。role 固定 STUDENT，密码 BCrypt 入库。
     */
    @Transactional(rollbackFor = Exception.class)
    public User register(RegisterRequest request) {
        String username = trim(request.getUsername());
        String studentNo = trim(request.getStudentNo());
        String realName = trim(request.getRealName());

        // 唯一性检查要包含逻辑删除的历史数据，口径与数据库唯一索引一致
        if (userMapper.countByUsernameIncludeDeleted(username) > 0) {
            throw BizException.biz("该账号已被注册，请换一个");
        }
        if (userMapper.countByStudentNoIncludeDeleted(studentNo) > 0) {
            throw BizException.biz("该学号已注册，请直接登录");
        }

        User user = new User();
        user.setUsername(username);
        user.setPasswordHash(BCrypt.hashpw(request.getPassword(), BCrypt.gensalt(BCRYPT_ROUNDS)));
        user.setRole("STUDENT");
        user.setRealName(realName);
        user.setStudentNo(studentNo);
        user.setAccountStatus("ACTIVE");
        user.setCreateTime(LocalDateTime.now());
        user.setUpdateTime(LocalDateTime.now());
        user.setDeleted(0);

        try {
            userMapper.insert(user);
        } catch (DuplicateKeyException e) {
            // 并发注册时由唯一索引兜底
            throw BizException.biz("该账号已被注册，请换一个");
        }
        log.info("[API-02 注册] username={} studentNo={} id={}", username, studentNo, user.getId());
        return userMapper.selectById(user.getId());
    }

    /**
     * API-03 当前登录用户。token 已由拦截器校验，这里再确认用户仍然存在且启用。
     */
    public User currentUser(Long userId) {
        User user = userMapper.selectById(userId);
        if (user == null || !"ACTIVE".equals(user.getAccountStatus())) {
            throw new BizException(ResultCode.UNAUTHORIZED, "登录已失效，请重新登录");
        }
        return user;
    }

    /**
     * API-18 用户列表（ADMIN）：deleted = 0，按 id 升序；password_hash 由 {@code @JsonIgnore} 保证不返回。
     */
    public java.util.List<User> listUsers() {
        return userMapper.selectAllActive();
    }

    private String trim(String s) {
        return s == null ? null : s.trim();
    }
}
