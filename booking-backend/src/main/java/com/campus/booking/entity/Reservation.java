package com.campus.booking.entity;

import com.baomidou.mybatisplus.annotation.IdType;
import com.baomidou.mybatisplus.annotation.TableId;
import com.baomidou.mybatisplus.annotation.TableLogic;
import com.baomidou.mybatisplus.annotation.TableName;
import lombok.Data;

import java.io.Serializable;
import java.time.LocalDate;
import java.time.LocalDateTime;

/**
 * 预约表 t_reservation（契约 §2.4 的基础字段）。
 *
 * <p>列表接口返回的增强字段（room_name / slot_start_time / user_real_name 等）在
 * {@code dto.ReservationVO} 中，由 Mapper 的连表查询直接填充。</p>
 */
@Data
@TableName("t_reservation")
public class Reservation implements Serializable {

    private static final long serialVersionUID = 1L;

    @TableId(type = IdType.AUTO)
    private Long id;

    /** 预约人（t_user.id） */
    private Long userId;

    /** 场地（t_room.id） */
    private Long roomId;

    /** 预约日期，业务上限定今天/明天 */
    private LocalDate slotDate;

    /** 时段（t_slot.id） */
    private Long slotId;

    /** 状态：PENDING / APPROVED / REJECTED / CANCELLED */
    private String status;

    /** 有效占用标记：1-占用；拒绝/取消时置 NULL（数据库唯一索引 uk_reservation_active_slot 依赖它防重复占用） */
    private Integer occupancyMarker;

    /** 审批管理员（t_user.id） */
    private Long reviewerId;

    private LocalDateTime reviewTime;

    /** 取消人（t_user.id） */
    private Long cancelledBy;

    private LocalDateTime cancelledTime;

    private String rejectReason;

    private String cancelReason;

    private LocalDateTime createTime;

    private LocalDateTime updateTime;

    /** 逻辑删除：0-未删除，1-已删除 */
    @TableLogic
    private Integer deleted;
}
