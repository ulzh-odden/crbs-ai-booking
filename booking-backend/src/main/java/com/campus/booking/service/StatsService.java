package com.campus.booking.service;

import com.campus.booking.dto.StatsVO;
import com.campus.booking.mapper.ReservationMapper;
import com.campus.booking.mapper.RoomMapper;
import com.campus.booking.mapper.SlotMapper;
import org.springframework.stereotype.Service;

import java.time.LocalDate;

/**
 * 首屏统计服务（API-19）。
 */
@Service
public class StatsService {

    private final RoomMapper roomMapper;
    private final SlotMapper slotMapper;
    private final ReservationMapper reservationMapper;

    public StatsService(RoomMapper roomMapper, SlotMapper slotMapper, ReservationMapper reservationMapper) {
        this.roomMapper = roomMapper;
        this.slotMapper = slotMapper;
        this.reservationMapper = reservationMapper;
    }

    /**
     * 统计口径（契约 §3 API-19）：
     * reservation_count = 今天+明天的 deleted = 0 预约数；pending_count = 全部 PENDING 数。
     */
    public StatsVO stats() {
        LocalDate today = LocalDate.now();
        StatsVO vo = new StatsVO();
        vo.setRoomCount(roomMapper.countActive());
        vo.setOpenRoomCount(roomMapper.countOpen());
        vo.setSlotCount(slotMapper.countEnabled());
        vo.setReservationCount(reservationMapper.countBySlotDates(today, today.plusDays(1)));
        vo.setPendingCount(reservationMapper.countByStatus("PENDING"));
        return vo;
    }
}
