package com.campus.booking.ai;

import com.campus.booking.ai.dto.RecommendRequest;
import com.campus.booking.ai.dto.RecommendResponse;
import com.campus.booking.common.BizException;
import com.campus.booking.entity.Room;
import com.campus.booking.entity.Slot;
import org.springframework.stereotype.Service;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;

/**
 * AI-03 智能推荐服务（契约 §2 AI-03）。
 *
 * <p>纯规则可解释评分（始终本地计算，不走 LLM）：</p>
 * <ul>
 *   <li>类型匹配 +30（无类型要求不加）；</li>
 *   <li>容量满足（≥ people）+20，容量富余合理（≤ people*3）再 +5，容量不足直接排除；</li>
 *   <li>时段符合 period +15；</li>
 *   <li>当前占用率 peak 低 +10 / 中 +0 / 高 -5；</li>
 *   <li>同分按 slot_id、room_id 升序；最多 8 条。</li>
 * </ul>
 *
 * <p>候选只来自真实空闲格（窗口 (now, now+24h]、场地 OPEN 且未删除、未被占用）；
 * date 缺省时今天优先、今天无可约再看明天；指定日期无可约时顺延到另一窗口日并给出 warnings。</p>
 */
@Service
public class RecommendService {

    private static final int MAX_RECOMMENDATIONS = 8;

    private static final String LABEL_FREE = "空闲";
    private static final String LABEL_BUSY = "较忙";
    private static final String LABEL_TIGHT = "紧张";

    private final AiDataService data;

    public RecommendService(AiDataService data) {
        this.data = data;
    }

    public RecommendResponse recommend(RecommendRequest req) {
        RecommendRequest request = req == null ? new RecommendRequest() : req;
        LocalDateTime now = AiTime.now();
        LocalDate today = now.toLocalDate();
        LocalDate tomorrow = today.plusDays(1);
        List<String> warnings = new ArrayList<>();

        // 1) 参数校验（契约 §2 AI-03）
        LocalDate requestedDate = parseRequestDate(request.getDate());
        Integer people = request.getPeople();
        if (people != null && people < 1) {
            throw BizException.param("people：人数必须大于 0");
        }
        if (requestedDate != null && !requestedDate.equals(today) && !requestedDate.equals(tomorrow)) {
            throw BizException.biz("只能预约当前起 24 小时内的时段");
        }
        String roomType = trimToNull(request.getRoomType());
        String period = normalizePeriod(request.getPeriod(), warnings);

        List<Room> rooms = data.activeOpenRooms();
        List<Slot> slots = data.enabledSlots();
        List<String> activeTypes = typesOf(rooms);

        // 2) 条件不可能满足时直接给出可解释的空结果
        boolean typeUnavailable = false;
        if (roomType != null && !activeTypes.contains(roomType)) {
            typeUnavailable = true;
            warnings.add(activeTypes.isEmpty()
                    ? "当前没有开放中的场地"
                    : "库内没有类型为「" + roomType + "」的场地，可选类型：" + String.join("、", activeTypes));
        }
        boolean periodUnavailable = false;
        if (NlReservationParser.PERIOD_EVENING.equals(period) || NlReservationParser.PERIOD_NOON.equals(period)) {
            periodUnavailable = true;
            warnings.add(NlReservationParser.WARNING_OPEN_HOURS + "，暂无" + period + "时段");
        }
        int maxCapacity = 0;
        for (Room room : rooms) {
            maxCapacity = Math.max(maxCapacity, capacityOf(room));
        }
        boolean peopleTooMany = people != null && people > maxCapacity;
        if (peopleTooMany) {
            warnings.add("人数 " + people + " 超过最大容量 " + maxCapacity);
        }
        boolean canCompute = !typeUnavailable && !periodUnavailable && !peopleTooMany;

        // 3) 计算：先主日期，无结果再看另一个窗口日
        LocalDate primary = requestedDate != null ? requestedDate : today;
        LocalDate secondary = primary.equals(today) ? tomorrow : today;
        LocalDate chosenDate = primary;
        List<RecommendResponse.Recommendation> recommendations = new ArrayList<>();
        if (canCompute) {
            recommendations = build(primary, roomType, period, people, rooms, slots, now);
            if (recommendations.isEmpty()) {
                List<RecommendResponse.Recommendation> retry = build(secondary, roomType, period, people, rooms, slots, now);
                if (!retry.isEmpty()) {
                    recommendations = retry;
                    chosenDate = secondary;
                    warnings.add(primary.equals(today)
                            ? "今天已无可预约时段（今日剩余时段均已过期或已占满），已为你推荐明天（" + secondary + "）的时段"
                            : "明天暂无可预约时段（超出当前起 24 小时窗口或已占满），已为你推荐今天（" + secondary + "）的时段");
                }
            }
        }
        if (recommendations.isEmpty()) {
            if (canCompute || warnings.isEmpty()) {
                warnings.add("该时段无可预约空闲场地");
            }
        }

        // 4) 组装响应
        RecommendResponse resp = new RecommendResponse();
        resp.setDate(chosenDate);
        resp.setSource("local");
        resp.setDegraded(false);
        resp.setDegradedReason(null);
        resp.setNeedConfirm(true);
        resp.setRecommendations(recommendations);
        resp.setWarnings(warnings);
        resp.setSummary(recommendations.isEmpty()
                ? "当前条件下暂无可推荐的时段，请调整日期、时段或人数"
                : "为你推荐 " + recommendations.size() + " 个符合条件的时段");
        RecommendResponse.Query query = new RecommendResponse.Query();
        query.setDate(requestedDate);
        query.setRoomType(roomType);
        query.setPeople(people);
        query.setPeriod(period);
        resp.setQuery(query);
        return resp;
    }

    // ==================================================================
    // 候选计算 + 评分
    // ==================================================================

    private List<RecommendResponse.Recommendation> build(LocalDate date, String roomType, String period, Integer people,
                                                         List<Room> rooms, List<Slot> slots, LocalDateTime now) {
        List<RecommendResponse.Recommendation> list = new ArrayList<>();
        if (date == null) {
            return list;
        }
        Map<Long, Integer> occupied = data.occupiedBySlot(date);
        int roomCount = rooms.size();
        for (Slot slot : slots) {
            if (!AiDataService.inWindow(date, slot, now)) {
                continue;
            }
            int occ = slot.getId() == null ? 0 : occupied.getOrDefault(slot.getId(), 0);
            double rate = roomCount > 0 ? Math.min(1.0, occ * 1.0 / roomCount) : 0.0;
            String label = labelOf(rate);
            int peakScore = LABEL_FREE.equals(label) ? 10 : (LABEL_BUSY.equals(label) ? 0 : -5);
            boolean morning = slot.getStartTime() != null && slot.getStartTime().isBefore(LocalTime.NOON);
            for (Room room : rooms) {
                if (people != null && capacityOf(room) < people) {
                    continue;
                }
                if (!data.isFree(room.getId(), date, slot.getId())) {
                    continue;
                }
                int score = 0;
                List<String> reasons = new ArrayList<>();
                String roomTypeOfRoom = AiRoomTypes.infer(room);

                // 类型匹配 +30（无类型要求不加）
                if (roomType != null && roomType.equals(roomTypeOfRoom)) {
                    score += 30;
                    reasons.add("类型匹配：" + roomType);
                }
                // 容量满足 +20，富余合理再 +5
                if (people != null) {
                    score += 20;
                    reasons.add("容量 " + capacityOf(room) + " 满足 " + people + " 人");
                    if (capacityOf(room) <= people * 3) {
                        score += 5;
                        reasons.add("容量富余合理（" + capacityOf(room) + " 人）");
                    }
                }
                // 时段符合 period +15（软偏好；不满足仍可作为兜底候选）
                boolean periodMatch = false;
                if (NlReservationParser.PERIOD_MORNING.equals(period)) {
                    periodMatch = morning;
                } else if (NlReservationParser.PERIOD_AFTERNOON.equals(period)) {
                    periodMatch = !morning;
                }
                if (period != null && periodMatch) {
                    score += 15;
                    reasons.add(period + "时段空闲");
                } else {
                    reasons.add("该时段当前空闲");
                }
                // 当前占用率：低 +10 / 中 +0 / 高 -5
                score += peakScore;
                if (LABEL_FREE.equals(label)) {
                    reasons.add("该时段当前占用率低");
                } else if (LABEL_BUSY.equals(label)) {
                    reasons.add("该时段当前占用率中等");
                } else {
                    reasons.add("该时段当前占用率较高");
                }

                RecommendResponse.Recommendation r = new RecommendResponse.Recommendation();
                r.setRoomId(room.getId());
                r.setRoomName(room.getName());
                r.setRoomType(roomTypeOfRoom);
                r.setRoomLocation(room.getLocation());
                r.setCapacity(room.getCapacity());
                r.setSlotId(slot.getId() == null ? null : slot.getId().intValue());
                r.setSlotStartTime(slot.getStartTime());
                r.setSlotEndTime(slot.getEndTime());
                r.setScore(score);
                r.setReasons(reasons);
                r.setPeakLabel(label);
                list.add(r);
            }
        }
        // 同分按 slot_id、room_id 升序
        list.sort(Comparator.comparing(RecommendResponse.Recommendation::getScore, Comparator.reverseOrder())
                .thenComparing(RecommendResponse.Recommendation::getSlotId, Comparator.nullsLast(Comparator.naturalOrder()))
                .thenComparing(RecommendResponse.Recommendation::getRoomId, Comparator.nullsLast(Comparator.naturalOrder())));
        if (list.size() > MAX_RECOMMENDATIONS) {
            list = new ArrayList<>(list.subList(0, MAX_RECOMMENDATIONS));
        }
        for (int i = 0; i < list.size(); i++) {
            list.get(i).setRank(i + 1);
        }
        return list;
    }

    // ==================================================================
    // 工具
    // ==================================================================

    private LocalDate parseRequestDate(String dateText) {
        if (dateText == null || dateText.trim().isEmpty()) {
            return null;
        }
        try {
            return LocalDate.parse(dateText.trim());
        } catch (DateTimeParseException e) {
            throw BizException.param("date：日期格式必须为 yyyy-MM-dd");
        }
    }

    private String normalizePeriod(String raw, List<String> warnings) {
        String value = trimToNull(raw);
        if (value == null) {
            return null;
        }
        if (NlReservationParser.PERIOD_MORNING.equals(value) || NlReservationParser.PERIOD_AFTERNOON.equals(value)
                || NlReservationParser.PERIOD_EVENING.equals(value) || NlReservationParser.PERIOD_NOON.equals(value)) {
            return value;
        }
        warnings.add("未识别的时段「" + value + "」，已按不限时段处理");
        return null;
    }

    private List<String> typesOf(List<Room> rooms) {
        Set<String> found = new HashSet<>();
        for (Room room : rooms) {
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

    private static String labelOf(double rate) {
        if (rate >= 0.6) {
            return LABEL_TIGHT;
        }
        if (rate >= 0.3) {
            return LABEL_BUSY;
        }
        return LABEL_FREE;
    }

    private static int capacityOf(Room room) {
        return room == null || room.getCapacity() == null ? 0 : room.getCapacity();
    }

    private static String trimToNull(String s) {
        if (s == null) {
            return null;
        }
        String t = s.trim();
        return t.isEmpty() ? null : t;
    }
}
