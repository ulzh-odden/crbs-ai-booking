package com.campus.booking.dto;

import com.campus.booking.entity.Slot;
import lombok.Data;

/**
 * API-11 场地某日时段矩阵的一格（契约 §3 API-11）。
 *
 * <pre>
 * { "slot": {...}, "state": "free", "reservation": null }
 * </pre>
 *
 * state 取值：free / taken / mine / expired / unavailable。
 *
 * <p>隐私要求（SRS 表 12）：taken 格的 {@code reservation} 必须为 null，
 * 不向学生返回他人姓名、学号等信息；只有 mine 格返回本人的预约详情。</p>
 */
@Data
public class MatrixItemVO {

    /** 时段 */
    private Slot slot;

    /**
     * 状态：free-窗口内可预约；taken-窗口内他人占用（不含他人信息）；
     * mine-窗口内本人的有效预约；expired-已开始/已过期；unavailable-超出当前起 24 小时窗口
     */
    private String state;

    /** 占用该时段的预约（仅 mine 时返回本人预约；其余状态一律为 null） */
    private ReservationVO reservation;

    public MatrixItemVO() {
    }

    public MatrixItemVO(Slot slot, String state, ReservationVO reservation) {
        this.slot = slot;
        this.state = state;
        this.reservation = reservation;
    }
}
