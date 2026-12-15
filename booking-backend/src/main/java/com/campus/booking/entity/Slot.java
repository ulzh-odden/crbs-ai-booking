package com.campus.booking.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableLogic;
import com.baomidou.mybatisplus.annotation.TableName;
import com.fasterxml.jackson.annotation.JsonIgnore;
import lombok.Data;

import java.io.Serializable;
import java.time.LocalDateTime;
import java.time.LocalTime;

/**
 * 时段字典表 t_slot（契约 §2.3）。
 *
 * <p>对外 JSON 只暴露 {@code id/start_time/end_time/sort_order/enabled}，
 * 创建/更新时间与逻辑删除标记不返回（契约数据结构里没有）。</p>
 */
@Data
@TableName("t_slot")
public class Slot implements Serializable {

    private static final long serialVersionUID = 1L;

    @TableId(type = IdType.AUTO)
    private Long id;

    /** 开始时间，JSON 格式 HH:mm:ss */
    private LocalTime startTime;

    /** 结束时间，固定为开始时间 + 1 小时 */
    private LocalTime endTime;

    /** 矩阵展示顺序 */
    private Integer sortOrder;

    /** 是否启用：1-启用，0-停用 */
    private Integer enabled;

    @JsonIgnore
    private LocalDateTime createTime;

    @JsonIgnore
    private LocalDateTime updateTime;

    @JsonIgnore
    @TableLogic
    private Integer deleted;
}
