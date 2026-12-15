package com.campus.booking.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableLogic;
import com.baomidou.mybatisplus.annotation.TableName;
import com.fasterxml.jackson.annotation.JsonIgnore;
import lombok.Data;

import java.io.Serializable;
import java.time.LocalDateTime;

/**
 * 用户表 t_user（学生 / 管理员）。
 *
 * <p>契约 §2.1：{@code password_hash} 任何接口都不返回，因此加 {@link JsonIgnore}。</p>
 */
@Data
@TableName("t_user")
public class User implements Serializable {

    private static final long serialVersionUID = 1L;

    @TableId(type = IdType.AUTO)
    private Long id;

    /** 登录账号，唯一 */
    private String username;

    /** BCrypt 加盐哈希，禁止明文；不参与 JSON 序列化 */
    @JsonIgnore
    private String passwordHash;

    /** 角色：STUDENT / ADMIN */
    private String role;

    /** 真实姓名 */
    private String realName;

    /** 学号；管理员为空。唯一索引允许多个 NULL */
    private String studentNo;

    /** 账号状态：ACTIVE / DISABLED */
    private String accountStatus;

    private LocalDateTime createTime;

    private LocalDateTime updateTime;

    /** 逻辑删除：0-未删除，1-已删除 */
    @TableLogic
    private Integer deleted;
}
