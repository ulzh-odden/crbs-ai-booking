package com.campus.booking.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableLogic;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.io.Serializable;
import java.time.LocalDateTime;

/**
 * 场地表 t_room（契约 §2.2）。
 */
@Data
@TableName("t_room")
public class Room implements Serializable {

    private static final long serialVersionUID = 1L;

    @TableId(type = IdType.AUTO)
    private Long id;

    /** 场地名称 */
    private String name;

    /** 场地位置 */
    private String location;

    /** 容量（人） */
    private Integer capacity;

    /** 场地详情补充 */
    private String description;

    /** 开放状态：OPEN-开放，CLOSED-关闭/维护 */
    private String status;

    private LocalDateTime createTime;

    private LocalDateTime updateTime;

    /** 逻辑删除：0-未删除，1-已下线 */
    @TableLogic
    private Integer deleted;
}
