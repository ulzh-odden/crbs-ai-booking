package com.campus.booking.ai;

import com.campus.booking.ai.dto.AlternativesRequest;
import com.campus.booking.ai.dto.AlternativesResponse;
import com.campus.booking.common.BizException;
import com.campus.booking.entity.Room;
import com.campus.booking.entity.Slot;
import org.springframework.stereotype.Service;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;

/**
 * AI-04 冲突原因 + 替代方案服务（契约 §2 AI-04）。
 *
 * <p>判定顺序（与预约业务校验顺序一致，不修改 POST /api/reservations）：</p>
 * <ol>
 *   <li>场地不存在/未开放 → ROOM_UNAVAILABLE；</li>
 *   <li>时段不存在/未启用 → SLOT_NOT_FOUND；</li>
 *   <li>日期不在今天/明天，或时段开始时间晚于 now+24h → DATE_OUT_OF_RANGE；</li>
 *   <li>时段开始时间已到/已过 → EXPIRED；</li>
 *   <li>该格已被有效占用 → SLOT_OCCUPIED；否则 → NONE（可直接预约，warnings 提示）。</li>
 * </ol>
 *
 * <p>替代方案只从真实空闲格生成（窗口 (now, now+24h]、未占用）：
 * 同场地相邻空档 ≤3（同日期，slot 距离 1 再 2）；其他场地同时段 ≤3（优先同类型、容量相近）；
 * 其他场地相邻时段 ≤2；全部按 slot_date、slot_id、room_id 升序。</p>
 */
@Service
public class AlternativeService {

    private static final int MAX_SAME_ROOM = 3;
    private static final int MAX_OTHER_SAME_SLOT = 3;
    private static final int MAX_OTHER_OTHER_SLOTS = 2;

    private final AiDataService data;

    public AlternativeService(AiDataService data) {
        this.data = data;
    }

    public AlternativesResponse alternatives(AlternativesRequest req) {
        if (req == null) {
            throw BizException.param("请求体不能为空");
        }
        if (req.getRoomId() == null) {
            throw BizException.param("room_id：不能为空");
        }
        if (req.getSlotId() == null) {
            throw BizException.param("slot_id：不能为空");
        }
        String dateText = req.getSlotDate();
        if (dateText == null || dateText.trim().isEmpty()) {
            throw BizException.param("slot_date：不能为空");
        }
        LocalDate slotDate;
        try {
            slotDate = LocalDate.parse(dateText.trim());
        } catch (DateTimeParseException e) {
            throw BizException.param("slot_date：日期格式必须为 yyyy-MM-dd");
        }

        LocalDateTime now = AiTime.now();
        LocalDate today = now.toLocalDate();
        LocalDate tomorrow = today.plusDays(1);
        List<Room> rooms = data.activeOpenRooms();
        List<Slot> slots = data.enabledSlots();

        Room activeRoom = null;
        for (Room room : rooms) {
            if (room.getId() != null && room.getId().equals(req.getRoomId())) {
                activeRoom = room;
                break;
            }
        }
        Slot slot = findSlot(slots, req.getSlotId());

        // ---------- 1) 冲突判定 ----------
        String reason;
        String reasonText;
        if (activeRoom == null) {
            Room any = data.roomById(req.getRoomId());
            reason = "ROOM_UNAVAILABLE";
            reasonText = any == null ? "场地不存在或已下线" : "该场地当前未开放";
        } else if (slot == null) {
            reason = "SLOT_NOT_FOUND";
            reasonText = "时段不存在";
        } else {
            LocalDateTime slotStart = LocalDateTime.of(slotDate, slot.getStartTime());
            if (!slotDate.equals(today) && !slotDate.equals(tomorrow)) {
                reason = "DATE_OUT_OF_RANGE";
                reasonText = "只能预约当前起 24 小时内的时段";
            } else if (!slotStart.isAfter(now)) {
                reason = "EXPIRED";
                reasonText = "该时段已过期，请选择后面的时段";
            } else if (slotStart.isAfter(now.plusHours(AiTime.WINDOW_HOURS))) {
                reason = "DATE_OUT_OF_RANGE";
                reasonText = "只能预约当前起 24 小时内的时段";
            } else if (data.isFree(activeRoom.getId(), slotDate, slot.getId())) {
                reason = "NONE";
                reasonText = "该时段当前可预约";
            } else {
                reason = "SLOT_OCCUPIED";
                reasonText = "该时段已被预约，请换一个时段";
            }
        }

        AlternativesResponse resp = new AlternativesResponse();
        resp.setSameRoomOtherSlots(new ArrayList<>());
        resp.setOtherRoomsSameSlot(new ArrayList<>());
        resp.setOtherRoomsOtherSlots(new ArrayList<>());
        resp.setWarnings(new ArrayList<>());
        AlternativesResponse.Conflict conflict = new AlternativesResponse.Conflict();
        conflict.setReason(reason);
        conflict.setReasonText(reasonText);
        conflict.setRoomId(req.getRoomId());
        conflict.setRoomName(activeRoom == null ? null : activeRoom.getName());
        conflict.setSlotDate(slotDate);
        conflict.setSlotId(req.getSlotId());
        conflict.setSlotStartTime(slot == null ? null : slot.getStartTime());
        conflict.setSlotEndTime(slot == null ? null : slot.getEndTime());
        resp.setConflict(conflict);

        // ---------- 2) 替代方案 ----------
        if ("NONE".equals(reason)) {
            resp.getWarnings().add("该时段当前可预约，可直接提交预约");
            resp.setSummary("该时段当前可预约，无需替代方案");
            return resp;
        }
        if ("SLOT_OCCUPIED".equals(reason) || "EXPIRED".equals(reason)) {
            int total = buildAlternatives(resp, activeRoom, slot, slotDate, now, rooms, slots);
            if (total > 0) {
                resp.setSummary("已为你找到 " + total + " 个可替代时段");
            } else if ("SLOT_OCCUPIED".equals(reason)) {
                resp.setSummary("当天已无其他空闲时段，请更换日期或场地");
            } else {
                resp.getWarnings().add(reasonText);
                resp.setSummary("该时段已过期，当天已无其他空闲时段，请更换日期或场地");
            }
            return resp;
        }
        resp.getWarnings().add(reasonText);
        if ("ROOM_UNAVAILABLE".equals(reason)) {
            resp.setSummary("场地不存在或未开放，无法生成替代方案");
        } else if ("SLOT_NOT_FOUND".equals(reason)) {
            resp.setSummary("时段不存在，无法生成替代方案");
        } else if ("DATE_OUT_OF_RANGE".equals(reason)) {
            resp.setSummary("该时段超出当前起 24 小时可预约窗口，请选择今天或明天的时段");
        } else {
            resp.setSummary("无法生成替代方案，请调整条件后重试");
        }
        return resp;
    }

    // ==================================================================
    // 替代方案生成
    // ==================================================================

    private int buildAlternatives(AlternativesResponse resp, Room conflictRoom, Slot conflictSlot, LocalDate slotDate,
                                  LocalDateTime now, List<Room> rooms, List<Slot> slots) {
        int conflictSlotId = conflictSlot.getId().intValue();
        String conflictType = AiRoomTypes.infer(conflictRoom);
        int conflictCapacity = capacityOf(conflictRoom);

        // 1) 同场地相邻空档：同日期，slot 距离 1 再 2，最多 3 条
        List<Item> sameRoom = new ArrayList<>();
        for (int dist = 1; dist <= 2 && sameRoom.size() < MAX_SAME_ROOM; dist++) {
            for (int delta : new int[]{-dist, dist}) {
                if (sameRoom.size() >= MAX_SAME_ROOM) {
                    break;
                }
                Slot candidate = findSlot(slots, (long) (conflictSlotId + delta));
                if (candidate == null || !AiDataService.inWindow(slotDate, candidate, now)) {
                    continue;
                }
                if (!data.isFree(conflictRoom.getId(), slotDate, candidate.getId())) {
                    continue;
                }
                sameRoom.add(new Item(toItem(conflictRoom, slotDate, candidate, "同场地相邻空档")));
            }
        }

        // 2) 其他场地同时段：同日期同 slot，优先同类型、容量相近，最多 3 条
        List<Item> otherSameSlot = new ArrayList<>();
        if (AiDataService.inWindow(slotDate, conflictSlot, now)) {
            List<Room> candidates = new ArrayList<>();
            for (Room room : rooms) {
                if (room.getId() != null && room.getId().equals(conflictRoom.getId())) {
                    continue;
                }
                if (data.isFree(room.getId(), slotDate, conflictSlot.getId())) {
                    candidates.add(room);
                }
            }
            candidates.sort(Comparator.comparing((Room r) -> !AiRoomTypes.infer(r).equals(conflictType))
                    .thenComparingInt(r -> Math.abs(capacityOf(r) - conflictCapacity))
                    .thenComparing(Room::getId, Comparator.nullsLast(Comparator.naturalOrder())));
            for (Room room : candidates) {
                if (otherSameSlot.size() >= MAX_OTHER_SAME_SLOT) {
                    break;
                }
                boolean sameType = AiRoomTypes.infer(room).equals(conflictType);
                String text = sameType ? "同类型其他场地同时段空闲" : "其他场地同时段空闲";
                otherSameSlot.add(new Item(toItem(room, slotDate, conflictSlot, text)));
            }
        }

        // 3) 其他场地相邻时段：同日期，slot 距离 1 再 2，最多 2 条
        List<Item> otherOtherSlots = new ArrayList<>();
        List<Room> otherRooms = new ArrayList<>();
        for (Room room : rooms) {
            if (room.getId() != null && !room.getId().equals(conflictRoom.getId())) {
                otherRooms.add(room);
            }
        }
        otherRooms.sort(Comparator.comparing((Room r) -> !AiRoomTypes.infer(r).equals(conflictType))
                .thenComparingInt(r -> Math.abs(capacityOf(r) - conflictCapacity))
                .thenComparing(Room::getId, Comparator.nullsLast(Comparator.naturalOrder())));
        for (int dist = 1; dist <= 2 && otherOtherSlots.size() < MAX_OTHER_OTHER_SLOTS; dist++) {
            for (int delta : new int[]{-dist, dist}) {
                if (otherOtherSlots.size() >= MAX_OTHER_OTHER_SLOTS) {
                    break;
                }
                Slot candidate = findSlot(slots, (long) (conflictSlotId + delta));
                if (candidate == null || !AiDataService.inWindow(slotDate, candidate, now)) {
                    continue;
                }
                for (Room room : otherRooms) {
                    if (otherOtherSlots.size() >= MAX_OTHER_OTHER_SLOTS) {
                        break;
                    }
                    if (!data.isFree(room.getId(), slotDate, candidate.getId())) {
                        continue;
                    }
                    boolean sameType = AiRoomTypes.infer(room).equals(conflictType);
                    String text = sameType ? "同类型其他场地相邻时段空闲" : "其他场地相邻时段空闲";
                    otherOtherSlots.add(new Item(toItem(room, slotDate, candidate, text)));
                }
            }
        }

        // 统一按 slot_date、slot_id、room_id 升序
        Comparator<Item> order = Comparator
                .comparing((Item item) -> item.value.getSlotDate())
                .thenComparing(item -> item.value.getSlotId())
                .thenComparing(item -> item.value.getRoomId());
        sameRoom.sort(order);
        otherSameSlot.sort(order);
        otherOtherSlots.sort(order);

        resp.setSameRoomOtherSlots(items(sameRoom));
        resp.setOtherRoomsSameSlot(items(otherSameSlot));
        resp.setOtherRoomsOtherSlots(items(otherOtherSlots));
        return sameRoom.size() + otherSameSlot.size() + otherOtherSlots.size();
    }

    private AlternativesResponse.AlternativeItem toItem(Room room, LocalDate date, Slot slot, String reason) {
        AlternativesResponse.AlternativeItem item = new AlternativesResponse.AlternativeItem();
        item.setRoomId(room.getId());
        item.setRoomName(room.getName());
        item.setRoomType(AiRoomTypes.infer(room));
        item.setRoomLocation(room.getLocation());
        item.setCapacity(room.getCapacity());
        item.setSlotDate(date);
        item.setSlotId(slot.getId());
        item.setSlotStartTime(slot.getStartTime());
        item.setSlotEndTime(slot.getEndTime());
        item.setReason(reason);
        return item;
    }

    private static List<AlternativesResponse.AlternativeItem> items(List<Item> source) {
        List<AlternativesResponse.AlternativeItem> result = new ArrayList<>(source.size());
        for (Item item : source) {
            result.add(item.value);
        }
        return result;
    }

    private static Slot findSlot(List<Slot> slots, Long id) {
        if (id == null) {
            return null;
        }
        for (Slot slot : slots) {
            if (slot.getId() != null && slot.getId().equals(id)) {
                return slot;
            }
        }
        return null;
    }

    private static int capacityOf(Room room) {
        return room == null || room.getCapacity() == null ? 0 : room.getCapacity();
    }

    /** 排序包装（保留原始对象顺序无关，仅便于统一排序）。 */
    private static final class Item {
        final AlternativesResponse.AlternativeItem value;

        Item(AlternativesResponse.AlternativeItem value) {
            this.value = value;
        }
    }
}
