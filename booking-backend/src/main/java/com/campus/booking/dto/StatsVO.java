package com.campus.booking.dto;

import lombok.Data;

/**
 * API-19 首屏统计横幅（契约 §3 API-19）。
 *
 * <p>口径：room_count/open_room_count 只算未删除场地；slot_count 只算启用时段；
 * reservation_count = 今天+明天的未删除预约数；pending_count = 全部 PENDING 数。</p>
 */
@Data
public class StatsVO {

    /** 场地总数（未删除） */
    private Long roomCount;

    /** 开放中场地数 */
    private Long openRoomCount;

    /** 启用时段数 */
    private Long slotCount;

    /** 今天+明天的预约数 */
    private Long reservationCount;

    /** 待审批预约数 */
    private Long pendingCount;
}
