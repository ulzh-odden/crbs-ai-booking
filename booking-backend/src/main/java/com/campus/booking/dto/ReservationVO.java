package com.campus.booking.dto;

import com.campus.booking.entity.Reservation;
import lombok.Data;
import lombok.EqualsAndHashCode;

import java.time.LocalTime;

/**
 * 预约列表增强视图（契约 §2.4）：在预约表字段之上补齐场地名、时段、预约人信息，
 * 前端不必再查三次表。
 */
@Data
@EqualsAndHashCode(callSuper = true)
public class ReservationVO extends Reservation {

    private static final long serialVersionUID = 1L;

    /** 场地名称 */
    private String roomName;

    /** 场地位置 */
    private String roomLocation;

    /** 时段开始时间，JSON 格式 HH:mm:ss */
    private LocalTime slotStartTime;

    /** 时段结束时间，JSON 格式 HH:mm:ss */
    private LocalTime slotEndTime;

    /** 预约人姓名（ADMIN 列表 / 我的预约都带上，便于页面统一渲染） */
    private String userRealName;

    /** 预约人学号（ADMIN 列表） */
    private String userStudentNo;
}
