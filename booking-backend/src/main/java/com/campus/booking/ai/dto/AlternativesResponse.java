package com.campus.booking.ai.dto;

import lombok.Data;

import java.time.LocalDate;
import java.time.LocalTime;
import java.util.List;

/**
 * AI-04 POST /api/ai/alternatives 响应 data（契约 §2 字段逐项对应）。
 */
@Data
public class AlternativesResponse {

    private Conflict conflict;
    /** 同场地相邻空档（最多 3 条） */
    private List<AlternativeItem> sameRoomOtherSlots;
    /** 其他场地同时段（最多 3 条，优先同类型、容量相近） */
    private List<AlternativeItem> otherRoomsSameSlot;
    /** 其他场地相邻时段（最多 2 条） */
    private List<AlternativeItem> otherRoomsOtherSlots;
    private List<String> warnings;
    private String summary;

    /** 冲突判定结果。 */
    @Data
    public static class Conflict {
        /** SLOT_OCCUPIED / EXPIRED / DATE_OUT_OF_RANGE / ROOM_UNAVAILABLE / SLOT_NOT_FOUND / NONE */
        private String reason;
        private String reasonText;
        private Long roomId;
        private String roomName;
        private LocalDate slotDate;
        private Long slotId;
        private LocalTime slotStartTime;
        private LocalTime slotEndTime;
    }

    /** 可替代的真实空闲格。 */
    @Data
    public static class AlternativeItem {
        private Long roomId;
        private String roomName;
        private String roomType;
        private String roomLocation;
        private Integer capacity;
        private LocalDate slotDate;
        private Long slotId;
        private LocalTime slotStartTime;
        private LocalTime slotEndTime;
        private String reason;
    }
}
