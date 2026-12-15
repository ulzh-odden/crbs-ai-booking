package com.campus.booking.ai;

import com.campus.booking.ai.dto.PeakResponse;
import com.campus.booking.ai.dto.SlotDateCount;
import com.campus.booking.common.BizException;
import com.campus.booking.entity.Slot;
import com.campus.booking.mapper.ReservationMapper;
import org.springframework.stereotype.Service;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * AI-06 高峰预测/提醒服务（契约 §2 AI-06）。
 *
 * <p>只做库内真实统计，不伪造/不生成不存在的历史记录：</p>
 * <ul>
 *   <li>当前占用：某日期某时段 {@code deleted=0 AND occupancy_marker=1 AND status IN ('PENDING','APPROVED')} 的行数；
 *       分母 = 当前 OPEN 且未删除的场地数；rate = occupied / rooms；label：≥0.6 紧张、≥0.3 较忙、否则空闲；</li>
 *   <li>历史提示：从 t_reservation 全量（deleted=0）按星期几 + slot_id 聚合，样本数 = 全量未删除预约数；
 *       历史占用率 = 该星期几该时段行数 ÷ (当前开放场地数 × 该星期几在库内出现的日期数)；</li>
 *   <li>必须写明样本数；样本 &lt; 5 时 tips 仅保留 1 条并强调「样本较少」；无数据时 tips 为空、weekday_hint 为「暂无历史数据」。</li>
 * </ul>
 *
 * <p>日期仅接受今天/明天（默认今天）：格式非法 → 1001；超出窗口 → 1004。</p>
 */
@Service
public class PeakService {

    private static final String LABEL_FREE = "空闲";
    private static final String LABEL_BUSY = "较忙";
    private static final String LABEL_TIGHT = "紧张";

    private static final String[] WEEKDAY_CN = {"", "周一", "周二", "周三", "周四", "周五", "周六", "周日"};
    private static final DateTimeFormatter HH_MM = DateTimeFormatter.ofPattern("HH:mm");

    /** 样本不足阈值：< 5 时 tips 仅 1 条并强调样本较少 */
    private static final int SMALL_SAMPLE = 5;

    private final AiDataService data;
    private final ReservationMapper reservationMapper;

    public PeakService(AiDataService data, ReservationMapper reservationMapper) {
        this.data = data;
        this.reservationMapper = reservationMapper;
    }

    public PeakResponse peak(String dateText) {
        LocalDateTime now = AiTime.now();
        LocalDate today = now.toLocalDate();
        LocalDate tomorrow = today.plusDays(1);
        LocalDate date = today;
        if (dateText != null && !dateText.trim().isEmpty()) {
            try {
                date = LocalDate.parse(dateText.trim());
            } catch (DateTimeParseException e) {
                throw BizException.param("date：日期格式必须为 yyyy-MM-dd");
            }
            if (!date.equals(today) && !date.equals(tomorrow)) {
                throw BizException.biz("只能预约当前起 24 小时内的时段");
            }
        }

        List<Slot> slots = data.enabledSlots();
        int roomCount = data.openRoomCount();
        Map<Long, Integer> occupied = data.occupiedBySlot(date);

        // ---------- 1) 当前日期 8 个时段的占用情况 ----------
        List<PeakResponse.SlotPeak> slotList = new ArrayList<>();
        for (Slot slot : slots) {
            int occ = slot.getId() == null ? 0 : occupied.getOrDefault(slot.getId(), 0);
            double rate = roomCount > 0 ? Math.min(1.0, occ * 1.0 / roomCount) : 0.0;
            double rounded = round2(rate);
            PeakResponse.SlotPeak sp = new PeakResponse.SlotPeak();
            sp.setSlotId(slot.getId() == null ? null : slot.getId().intValue());
            sp.setStartTime(slot.getStartTime());
            sp.setEndTime(slot.getEndTime());
            sp.setLabel(labelOf(rounded));
            sp.setOccupied(occ);
            sp.setRooms(roomCount);
            sp.setRate(rounded);
            sp.setTip("当前 " + occ + "/" + roomCount + " 场地被占用");
            slotList.add(sp);
        }

        // ---------- 2) 历史统计（全量 deleted=0，仅真实库内数据） ----------
        List<SlotDateCount> history = reservationMapper.countHistoryByDateAndSlot();
        int sample = 0;
        Map<Integer, Set<LocalDate>> weekdayDates = new HashMap<>();
        Map<String, Integer> weekdaySlotCount = new HashMap<>();
        for (SlotDateCount row : history) {
            if (row == null || row.getSlotDate() == null || row.getSlotId() == null) {
                continue;
            }
            int cnt = row.getCnt() == null ? 0 : row.getCnt().intValue();
            if (cnt <= 0) {
                continue;
            }
            sample += cnt;
            int weekday = row.getSlotDate().getDayOfWeek().getValue();
            weekdayDates.computeIfAbsent(weekday, k -> new HashSet<>()).add(row.getSlotDate());
            weekdaySlotCount.merge(weekday + ":" + row.getSlotId(), cnt, Integer::sum);
        }

        List<HistoryItem> items = new ArrayList<>();
        for (Map.Entry<String, Integer> entry : weekdaySlotCount.entrySet()) {
            String[] parts = entry.getKey().split(":");
            int weekday = Integer.parseInt(parts[0]);
            long slotId = Long.parseLong(parts[1]);
            int dates = weekdayDates.getOrDefault(weekday, Collections.emptySet()).size();
            int capacity = roomCount * Math.max(dates, 1);
            double rate = capacity > 0 ? Math.min(1.0, entry.getValue() * 1.0 / capacity) : 0.0;
            items.add(new HistoryItem(weekday, slotId, entry.getValue(), rate));
        }
        items.sort(Comparator.comparingDouble((HistoryItem h) -> h.rate).reversed()
                .thenComparing(Comparator.comparingInt((HistoryItem h) -> h.count).reversed())
                .thenComparingInt(h -> h.weekday)
                .thenComparingLong(h -> h.slotId));

        // ---------- 3) tips / weekday_hint ----------
        List<String> tips = new ArrayList<>();
        String weekdayHint = "暂无历史数据";
        if (sample > 0 && !items.isEmpty()) {
            int tipCount = sample < SMALL_SAMPLE ? 1 : Math.min(2, items.size());
            for (int i = 0; i < tipCount; i++) {
                HistoryItem h = items.get(i);
                Slot slot = findSlot(slots, h.slotId);
                if (slot == null || slot.getStartTime() == null || slot.getEndTime() == null) {
                    continue;
                }
                String range = hhmm(slot.getStartTime()) + "-" + hhmm(slot.getEndTime());
                String weekdayText = WEEKDAY_CN[h.weekday];
                String sampleText = "（样本 " + sample + " 条" + (sample < SMALL_SAMPLE ? "，样本较少" : "") + "，仅供参考）";
                if (i == 0) {
                    tips.add(weekdayText + " " + range + " 在历史记录中相对紧张" + sampleText + "，建议提前预约。");
                } else {
                    tips.add(weekdayText + " " + range + " 历史预约也较集中" + sampleText + "。");
                }
            }
            HistoryItem top = items.get(0);
            Slot topSlot = findSlot(slots, top.slotId);
            if (topSlot != null && topSlot.getStartTime() != null && topSlot.getEndTime() != null) {
                weekdayHint = WEEKDAY_CN[top.weekday] + " " + hhmm(topSlot.getStartTime()) + "-" + hhmm(topSlot.getEndTime())
                        + " 历史占用率最高（样本 " + sample + " 条" + (sample < SMALL_SAMPLE ? "，样本较少" : "") + "）";
            }
        }

        PeakResponse resp = new PeakResponse();
        resp.setDate(date);
        resp.setSampleSize(sample);
        resp.setDisclaimer("统计基于库内现有 " + sample + " 条预约记录（演示数据），样本较少，仅供参考；不代表长期规律。");
        resp.setSlots(slotList);
        resp.setTips(tips);
        resp.setWeekdayHint(weekdayHint);
        return resp;
    }

    // ==================================================================
    // 工具
    // ==================================================================

    private static String labelOf(double rate) {
        if (rate >= 0.6) {
            return LABEL_TIGHT;
        }
        if (rate >= 0.3) {
            return LABEL_BUSY;
        }
        return LABEL_FREE;
    }

    private static String hhmm(LocalTime time) {
        return time.format(HH_MM);
    }

    private static double round2(double value) {
        return Math.round(value * 100.0) / 100.0;
    }

    private static Slot findSlot(List<Slot> slots, long slotId) {
        for (Slot slot : slots) {
            if (slot.getId() != null && slot.getId() == slotId) {
                return slot;
            }
        }
        return null;
    }

    private static final class HistoryItem {
        final int weekday;
        final long slotId;
        final int count;
        final double rate;

        HistoryItem(int weekday, long slotId, int count, double rate) {
            this.weekday = weekday;
            this.slotId = slotId;
            this.count = count;
            this.rate = rate;
        }
    }
}
