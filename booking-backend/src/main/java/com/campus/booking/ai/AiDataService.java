package com.campus.booking.ai;

import com.campus.booking.ai.dto.SlotOccupyCount;
import com.campus.booking.entity.Room;
import com.campus.booking.entity.Slot;
import com.campus.booking.mapper.ReservationMapper;
import com.campus.booking.mapper.RoomMapper;
import com.campus.booking.mapper.SlotMapper;
import org.springframework.stereotype.Service;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * AI 模块的只读数据访问层：所有候选/替代/推荐/高峰数据都从真实库内读取。
 *
 * <p>只复用现有 Mapper 与参数化查询；不新增表/字段、不修改既有业务数据。</p>
 */
@Service
public class AiDataService {

    private final RoomMapper roomMapper;
    private final SlotMapper slotMapper;
    private final ReservationMapper reservationMapper;

    public AiDataService(RoomMapper roomMapper, SlotMapper slotMapper, ReservationMapper reservationMapper) {
        this.roomMapper = roomMapper;
        this.slotMapper = slotMapper;
        this.reservationMapper = reservationMapper;
    }

    /** 可预约场地：deleted = 0 且 status = OPEN，按 id 升序。 */
    public List<Room> activeOpenRooms() {
        List<Room> result = new ArrayList<>();
        for (Room room : roomMapper.selectAllActive()) {
            if ("OPEN".equals(room.getStatus())) {
                result.add(room);
            }
        }
        result.sort(Comparator.comparing(Room::getId, Comparator.nullsLast(Comparator.naturalOrder())));
        return result;
    }

    /** 启用时段：deleted = 0 且 enabled = 1，按 sort_order / id 升序。 */
    public List<Slot> enabledSlots() {
        List<Slot> result = new ArrayList<>(slotMapper.selectEnabled());
        result.sort(Comparator.comparing(Slot::getSortOrder, Comparator.nullsLast(Comparator.naturalOrder()))
                .thenComparing(Slot::getId, Comparator.nullsLast(Comparator.naturalOrder())));
        return result;
    }

    /** 当前库内实际可预约的场地类型（由 OPEN 且未删除场地推断，按固定顺序去重）。 */
    public List<String> activeRoomTypes() {
        Set<String> found = new HashSet<>();
        for (Room room : activeOpenRooms()) {
            found.add(AiRoomTypes.infer(room));
        }
        List<String> result = new ArrayList<>();
        for (String type : AiRoomTypes.CANONICAL) {
            if (found.contains(type)) {
                result.add(type);
            }
        }
        return result;
    }

    /** 当前 OPEN 且未删除的场地数（高峰统计分母）。 */
    public int openRoomCount() {
        return (int) roomMapper.countOpen();
    }

    /** 按 id 取未删除场地（含 CLOSED，用于区分「不存在/已下线」与「未开放」）；不存在返回 null。 */
    public Room roomById(Long id) {
        if (id == null) {
            return null;
        }
        return roomMapper.selectById(id);
    }

    /** 某日期各时段的有效占用数（deleted=0 且 occupancy_marker=1 且 status ∈ PENDING/APPROVED）。 */
    public Map<Long, Integer> occupiedBySlot(LocalDate date) {
        Map<Long, Integer> map = new HashMap<>();
        if (date == null) {
            return map;
        }
        for (SlotOccupyCount row : reservationMapper.countOccupiedByDate(date)) {
            if (row.getSlotId() != null) {
                map.put(row.getSlotId(), row.getCnt() == null ? 0 : row.getCnt().intValue());
            }
        }
        return map;
    }

    /** 该场地 + 日期 + 时段是否空闲（与预约业务口径一致：occupancy_marker=1 即占用）。 */
    public boolean isFree(Long roomId, LocalDate date, Long slotId) {
        return roomId != null && date != null && slotId != null
                && reservationMapper.countActiveOccupied(roomId, date, slotId) == 0;
    }

    /**
     * 该日期该时段是否处于「当前时间起 24 小时」窗口内：{@code (now, now+24h]}。
     * 与 ReservationService / matrix 的时间窗口径完全一致。
     */
    public static boolean inWindow(LocalDate date, Slot slot, LocalDateTime now) {
        if (date == null || slot == null || slot.getStartTime() == null || now == null) {
            return false;
        }
        LocalDateTime start = LocalDateTime.of(date, slot.getStartTime());
        return start.isAfter(now) && !start.isAfter(now.plusHours(AiTime.WINDOW_HOURS));
    }
}
