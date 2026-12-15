package com.campus.booking.ai;

import com.campus.booking.entity.Room;
import com.campus.booking.entity.Slot;
import org.springframework.stereotype.Component;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * 本地规则解析器：把中文预约需求解析成结构化字段（契约 §2 AI-02「解析规则（本地规则，必须可判定）」）。
 *
 * <p>纯规则、无副作用、无外部依赖；不访问数据库，不编造场地/时段：
 * 日期/时段/人数/时长/场地类型全部来自文本 + 传入的真实场地/时段字典。
 * 解析结果字段只作数据返回，不用于拼接 SQL。</p>
 *
 * <p>支持：今天/明天/后天、周X/星期X/礼拜X（含下周三）、M月D日、YYYY-MM-DD；
 * 上午/下午/晚上/中午；14:00-16:00、下午2点到4点、下午2点、2小时/两小时；
 * N人/两个人/三人等（1-9999，含中文数字）；场地全名/简称，否则按类型关键词；
 * 无法识别时保留 room_keyword 并标记 unknownRoomType（不编造场地）。</p>
 */
@Component
public class NlReservationParser {

    public static final String PERIOD_MORNING = "上午";
    public static final String PERIOD_AFTERNOON = "下午";
    public static final String PERIOD_EVENING = "晚上";
    public static final String PERIOD_NOON = "中午";

    public static final String WARNING_OPEN_HOURS = "系统仅开放 08:00–12:00 与 13:00–17:00";

    private static final Pattern P_ISO_DATE = Pattern.compile("(\\d{4})-(\\d{1,2})-(\\d{1,2})");
    private static final Pattern P_REL_DATE = Pattern.compile("(今天|明天|后天)");
    private static final Pattern P_WEEK_DATE = Pattern.compile("(下下|下|本|这)?(?:周|星期|礼拜)([一二三四五六日天1-7])");
    private static final Pattern P_MONTH_DAY = Pattern.compile("(\\d{1,2})月(\\d{1,2})[日号]");
    private static final Pattern P_PEOPLE = Pattern.compile("(\\d{1,4}|[一二两三四五六七八九十]{1,3})\\s*个?\\s*人");
    private static final Pattern P_DURATION = Pattern.compile("(\\d+(?:\\.\\d+)?|[一二两三四五六七八九十]{1,2})\\s*个?\\s*小时");
    private static final Pattern P_RANGE_COLON = Pattern.compile(
            "(\\d{1,2})[:：](\\d{2})\\s*(?:-|~|—|–|至|到)\\s*(\\d{1,2})[:：](\\d{2})");
    private static final Pattern P_RANGE_DIAN = Pattern.compile(
            "(\\d{1,2}|[一二两三四五六七八九十]{1,2})\\s*[点时]\\s*(?:到|至|-|~|—|–)\\s*"
                    + "(\\d{1,2}|[一二两三四五六七八九十]{1,2})\\s*[点时]?");
    private static final Pattern P_SINGLE_DIAN = Pattern.compile(
            "(\\d{1,2}|[一二两三四五六七八九十]{1,2})\\s*[点时](?:钟)?");
    private static final Pattern P_SINGLE_COLON = Pattern.compile("(\\d{1,2})[:：](\\d{2})");
    private static final Pattern P_VENUE_BEFORE = Pattern.compile("([\\u4e00-\\u9fa5A-Za-z0-9]{1,10})(?:场地|场馆)");

    /** 常见但系统内不存在的运动/功能场地关键词（用于保留 room_keyword，不编造场地） */
    private static final List<String> UNSUPPORTED_VENUES = Arrays.asList(
            "羽毛球", "篮球", "足球", "排球", "乒乓球", "网球", "游泳", "健身", "瑜伽", "台球", "舞蹈",
            "钢琴", "音乐", "美术", "机房", "实验室", "报告厅", "礼堂", "操场", "体育", "运动",
            "琴房", "画室", "录音", "排练", "创客", "保龄球", "跆拳道", "武术");

    /** 提取未知关键词时剥离的常见词（按长词优先；单字仅保留常见虚词/数量词） */
    private static final List<String> STRIP_TOKENS = Arrays.asList(
            "帮我", "我想", "我要", "请问", "预约", "预订", "预定", "一个", "一下", "场地", "场馆",
            "上午", "下午", "晚上", "中午", "今天", "明天", "后天", "星期", "礼拜", "小时", "个人",
            "可以", "需要", "找", "选", "换", "改", "约", "订", "要", "请", "我", "个", "人", "的",
            "下", "本", "这", "周", "和", "与", "在", "是", "去", "到", "给", "有", "没", "能", "吗",
            "呢", "吧", "啊", "了", "想", "空", "闲", "一", "二", "两", "三", "四", "五", "六", "七", "八", "九", "十");

    /**
     * 解析结果（本地规则与 LLM 校验后共用同一结构，交给候选引擎统一处理）。
     */
    public static class Parsed {
        public String intent = "reserve";
        public String roomType;
        public String roomKeyword;
        public Long matchedRoomId;
        public String matchedRoomName;
        public Integer people;
        public LocalDate date;
        public String dateText;
        public String period;
        public List<Integer> slotIds = new ArrayList<>();
        public Integer durationHours;
        /** 是否从文本中识别到明确时间（如 14:00-16:00、下午2点），即便映射不到 slot */
        public boolean explicitTimeGiven;
        public boolean explicitSlots;
        public boolean dateMissing;
        public boolean dateOutOfWindow;
        public boolean unknownRoomType;
        public boolean eveningOrNoon;
        public List<String> warnings = new ArrayList<>();
    }

    /** 场地名称匹配项 */
    private static final class RoomName {
        final Room room;
        final String name;
        final String matchKey;

        RoomName(Room room, String name) {
            this.room = room;
            this.name = name;
            this.matchKey = name.toLowerCase(Locale.ROOT).replaceAll("\\s+", "");
        }
    }

    /**
     * 解析入口。
     *
     * @param text         用户原始文本（1-300 字符，已由 Controller 校验）
     * @param activeRooms  真实可预约场地（OPEN 且未删除）
     * @param enabledSlots 真实启用时段字典
     * @param now          当前时间（Asia/Shanghai）
     */
    public Parsed parse(String text, List<Room> activeRooms, List<Slot> enabledSlots, LocalDateTime now) {
        Parsed p = new Parsed();
        String raw = text == null ? "" : text.trim();
        String compact = raw.replaceAll("\\s+", "");
        String compactLower = compact.toLowerCase(Locale.ROOT);
        LocalDate today = now.toLocalDate();

        parseDate(compact, today, p);
        p.period = parsePeriod(compact);
        p.people = parsePeople(raw);
        p.durationHours = parseDuration(raw);
        parseExplicitTimes(raw, enabledSlots, p);
        parseRoom(compactLower, compact, p, activeRooms);

        if (p.period == null && p.explicitTimeGiven && !p.slotIds.isEmpty()) {
            boolean allMorning = true;
            boolean allAfternoon = true;
            for (Integer id : p.slotIds) {
                Slot slot = findSlot(enabledSlots, id);
                if (slot == null || slot.getStartTime() == null) {
                    continue;
                }
                if (slot.getStartTime().isBefore(LocalTime.NOON)) {
                    allAfternoon = false;
                } else {
                    allMorning = false;
                }
            }
            if (allMorning && !allAfternoon) {
                p.period = PERIOD_MORNING;
            } else if (allAfternoon && !allMorning) {
                p.period = PERIOD_AFTERNOON;
            }
        }

        if (PERIOD_EVENING.equals(p.period) || PERIOD_NOON.equals(p.period)) {
            p.eveningOrNoon = true;
            p.warnings.add(WARNING_OPEN_HOURS + "，暂无" + p.period + "时段");
        }
        return p;
    }

    // ==================================================================
    // 日期
    // ==================================================================

    private void parseDate(String compact, LocalDate today, Parsed p) {
        LocalDate parsed = null;
        String dateText = null;

        Matcher m = P_ISO_DATE.matcher(compact);
        if (m.find()) {
            try {
                parsed = LocalDate.of(Integer.parseInt(m.group(1)), Integer.parseInt(m.group(2)), Integer.parseInt(m.group(3)));
                dateText = m.group();
            } catch (RuntimeException ignored) {
                // 非法日期（如 2026-02-30）按未识别处理
            }
        }
        if (parsed == null) {
            m = P_REL_DATE.matcher(compact);
            if (m.find()) {
                String word = m.group(1);
                parsed = "今天".equals(word) ? today : ("明天".equals(word) ? today.plusDays(1) : today.plusDays(2));
                dateText = word;
            }
        }
        if (parsed == null) {
            m = P_WEEK_DATE.matcher(compact);
            if (m.find()) {
                String prefix = m.group(1);
                int target = weekDayValue(m.group(2));
                int todayDow = today.getDayOfWeek().getValue();
                int delta = (target - todayDow + 7) % 7;
                if ("下".equals(prefix)) {
                    delta += 7;
                } else if ("下下".equals(prefix)) {
                    delta += 14;
                }
                parsed = today.plusDays(delta);
                dateText = m.group();
            }
        }
        if (parsed == null) {
            m = P_MONTH_DAY.matcher(compact);
            if (m.find()) {
                try {
                    int month = Integer.parseInt(m.group(1));
                    int day = Integer.parseInt(m.group(2));
                    LocalDate d = LocalDate.of(today.getYear(), month, day);
                    if (d.isBefore(today)) {
                        d = LocalDate.of(today.getYear() + 1, month, day);
                    }
                    parsed = d;
                    dateText = m.group();
                } catch (RuntimeException ignored) {
                    // 非法日期按未识别处理
                }
            }
        }

        p.date = parsed;
        p.dateText = dateText;
        p.dateMissing = parsed == null;
        p.dateOutOfWindow = parsed != null && !(parsed.equals(today) || parsed.equals(today.plusDays(1)));
    }

    private int weekDayValue(String ch) {
        switch (ch) {
            case "一":
            case "1":
                return 1;
            case "二":
            case "2":
                return 2;
            case "三":
            case "3":
                return 3;
            case "四":
            case "4":
                return 4;
            case "五":
            case "5":
                return 5;
            case "六":
            case "6":
                return 6;
            default:
                return 7;
        }
    }

    // ==================================================================
    // 时段词
    // ==================================================================

    private String parsePeriod(String compact) {
        if (compact.contains("晚上") || compact.contains("傍晚") || compact.contains("夜里") || compact.contains("夜间")) {
            return PERIOD_EVENING;
        }
        if (compact.contains("中午") || compact.contains("午间")) {
            return PERIOD_NOON;
        }
        if (compact.contains("上午") || compact.contains("早上") || compact.contains("早晨")) {
            return PERIOD_MORNING;
        }
        if (compact.contains("下午") || compact.contains("午后")) {
            return PERIOD_AFTERNOON;
        }
        return null;
    }

    // ==================================================================
    // 人数 / 时长
    // ==================================================================

    private Integer parsePeople(String raw) {
        Matcher m = P_PEOPLE.matcher(raw);
        while (m.find()) {
            Integer n = parseNumber(m.group(1));
            if (n != null && n >= 1 && n <= 9999) {
                return n;
            }
        }
        return null;
    }

    private Integer parseDuration(String raw) {
        Matcher m = P_DURATION.matcher(raw);
        if (m.find()) {
            String g = m.group(1);
            if (g.contains(".")) {
                try {
                    double d = Double.parseDouble(g);
                    if (d >= 0.5 && d <= 12) {
                        return (int) Math.round(d);
                    }
                } catch (NumberFormatException ignored) {
                    return null;
                }
                return null;
            }
            Integer n = parseNumber(g);
            if (n != null && n >= 1 && n <= 12) {
                return n;
            }
        }
        return null;
    }

    /** 中文数字 / 阿拉伯数字 → 整数（支持 1-99 的常见中文写法：两/二/三…十/十二/二十/二十三）。 */
    public static Integer parseNumber(String text) {
        if (text == null) {
            return null;
        }
        String s = text.trim();
        if (s.isEmpty()) {
            return null;
        }
        if (s.matches("\\d+")) {
            try {
                return Integer.parseInt(s);
            } catch (NumberFormatException e) {
                return null;
            }
        }
        int ten = s.indexOf('十');
        if (ten >= 0) {
            String left = s.substring(0, ten);
            String right = s.substring(ten + 1);
            Integer l = left.isEmpty() ? Integer.valueOf(1) : singleChinese(left);
            Integer r = right.isEmpty() ? Integer.valueOf(0) : singleChinese(right);
            if (l == null || r == null) {
                return null;
            }
            return l * 10 + r;
        }
        return singleChinese(s);
    }

    private static Integer singleChinese(String s) {
        if (s == null || s.length() != 1) {
            return null;
        }
        switch (s.charAt(0)) {
            case '零':
            case '〇':
                return 0;
            case '一':
                return 1;
            case '二':
            case '两':
                return 2;
            case '三':
                return 3;
            case '四':
                return 4;
            case '五':
                return 5;
            case '六':
                return 6;
            case '七':
                return 7;
            case '八':
                return 8;
            case '九':
                return 9;
            default:
                return null;
        }
    }

    // ==================================================================
    // 明确时间 → slot
    // ==================================================================

    private void parseExplicitTimes(String raw, List<Slot> enabledSlots, Parsed p) {
        boolean afternoon = PERIOD_AFTERNOON.equals(p.period);

        // 1) 14:00-16:00
        Matcher m = P_RANGE_COLON.matcher(raw);
        if (m.find()) {
            int sh = Integer.parseInt(m.group(1));
            int sm = Integer.parseInt(m.group(2));
            int eh = Integer.parseInt(m.group(3));
            int em = Integer.parseInt(m.group(4));
            if (afternoon) {
                if (sh < 12) sh += 12;
                if (eh < 12) eh += 12;
            }
            applyTimeRange(p, enabledSlots, sh * 60 + sm, eh * 60 + em, true);
            return;
        }
        // 2) 下午2点到4点 / 上午9点-11点
        m = P_RANGE_DIAN.matcher(raw);
        if (m.find()) {
            Integer sh = parseNumber(m.group(1));
            Integer eh = parseNumber(m.group(2));
            if (sh != null && eh != null) {
                if (afternoon) {
                    if (sh < 12) sh += 12;
                    if (eh < 12) eh += 12;
                }
                applyTimeRange(p, enabledSlots, sh * 60, eh * 60, true);
                return;
            }
        }
        // 3) 单个「下午2点」
        m = P_SINGLE_DIAN.matcher(raw);
        if (m.find()) {
            Integer sh = parseNumber(m.group(1));
            if (sh != null) {
                if (afternoon && sh < 12) sh += 12;
                applyTimeRange(p, enabledSlots, sh * 60, sh * 60 + 60, false);
                return;
            }
        }
        // 4) 单个 14:00
        m = P_SINGLE_COLON.matcher(raw);
        if (m.find()) {
            int sh = Integer.parseInt(m.group(1));
            int sm = Integer.parseInt(m.group(2));
            if (afternoon && sh < 12) sh += 12;
            applyTimeRange(p, enabledSlots, sh * 60 + sm, sh * 60 + sm + 60, false);
        }
    }

    private void applyTimeRange(Parsed p, List<Slot> enabledSlots, int startMin, int endMin, boolean isRange) {
        if (endMin <= startMin) {
            endMin = startMin + 60;
        }
        p.explicitTimeGiven = true;
        List<Slot> usable = enabledSlots == null ? Collections.emptyList() : enabledSlots;
        List<Integer> ids = new ArrayList<>();
        // 优先：完整落在 [start, end] 内的时段
        for (Slot slot : usable) {
            if (slot.getStartTime() == null || slot.getEndTime() == null || slot.getId() == null) {
                continue;
            }
            int ss = toMinutes(slot.getStartTime());
            int se = toMinutes(slot.getEndTime());
            if (ss >= startMin && se <= endMin) {
                ids.add(slot.getId().intValue());
            }
        }
        // 兜底 1：时段开始时间落在 [start, end)（如 14:30-15:30 → 15:00 时段）
        if (ids.isEmpty()) {
            for (Slot slot : usable) {
                if (slot.getStartTime() == null || slot.getId() == null) {
                    continue;
                }
                int ss = toMinutes(slot.getStartTime());
                if (ss >= startMin && ss < endMin) {
                    ids.add(slot.getId().intValue());
                }
            }
        }
        // 兜底 2：包含起始时刻的时段
        if (ids.isEmpty()) {
            for (Slot slot : usable) {
                if (slot.getStartTime() == null || slot.getEndTime() == null || slot.getId() == null) {
                    continue;
                }
                int ss = toMinutes(slot.getStartTime());
                int se = toMinutes(slot.getEndTime());
                if (ss <= startMin && startMin < se) {
                    ids.add(slot.getId().intValue());
                    break;
                }
            }
        }
        Collections.sort(ids);
        p.slotIds = ids;
        p.explicitSlots = !ids.isEmpty();
        if (ids.isEmpty()) {
            p.warnings.add("指定时间不在开放时段（08:00–12:00、13:00–17:00）内，请调整时间");
        } else if (isRange && p.durationHours == null) {
            int hours = Math.max(1, (int) Math.round((endMin - startMin) / 60.0));
            if (hours <= 12) {
                p.durationHours = hours;
            }
        }
    }

    private static int toMinutes(LocalTime time) {
        return time.getHour() * 60 + time.getMinute();
    }

    // ==================================================================
    // 场地：全名/简称 → 类型关键词 → 未知关键词（不编造场地）
    // ==================================================================

    private void parseRoom(String compactLower, String compact, Parsed p, List<Room> activeRooms) {
        List<RoomName> candidates = new ArrayList<>();
        if (activeRooms != null) {
            for (Room room : activeRooms) {
                for (String name : AiRoomTypes.namesOf(room)) {
                    RoomName rn = new RoomName(room, name);
                    if (!rn.matchKey.isEmpty()) {
                        candidates.add(rn);
                    }
                }
            }
        }
        // 最长名称优先（「图书馆自习室A」优先于简称「自习室A」）
        candidates.sort((a, b) -> Integer.compare(b.matchKey.length(), a.matchKey.length()));
        for (RoomName rn : candidates) {
            if (compactLower.contains(rn.matchKey)) {
                p.matchedRoomId = rn.room.getId();
                p.matchedRoomName = rn.room.getName();
                p.roomType = AiRoomTypes.infer(rn.room);
                p.roomKeyword = rn.name;
                p.unknownRoomType = false;
                return;
            }
        }
        // 类型关键词
        if (compactLower.contains("自习")) {
            p.roomType = AiRoomTypes.SELF_STUDY;
            return;
        }
        if (compactLower.contains("教学楼") || compactLower.contains("教室")) {
            p.roomType = AiRoomTypes.CLASSROOM;
            return;
        }
        if (compactLower.contains("会议室")) {
            p.roomType = AiRoomTypes.MEETING;
            return;
        }
        if (compactLower.contains("研讨")) {
            p.roomType = AiRoomTypes.SEMINAR;
            return;
        }
        // 无法识别：保留关键词，不编造场地
        p.unknownRoomType = true;
        p.roomType = null;
        p.roomKeyword = extractUnknownKeyword(compact, p);
    }

    private String extractUnknownKeyword(String compact, Parsed p) {
        for (String venue : UNSUPPORTED_VENUES) {
            if (compact.contains(venue)) {
                return venue;
            }
        }
        Matcher m = P_VENUE_BEFORE.matcher(compact);
        if (m.find()) {
            String candidate = stripTokens(m.group(1), p);
            if (!candidate.isEmpty() && candidate.length() <= 8 && !AiRoomTypes.isCanonical(candidate)) {
                return candidate;
            }
        }
        return null;
    }

    private String stripTokens(String value, Parsed p) {
        String s = value;
        if (p.dateText != null) {
            s = s.replace(p.dateText.replaceAll("\\s+", ""), "");
        }
        if (p.period != null) {
            s = s.replace(p.period, "");
        }
        for (String token : STRIP_TOKENS) {
            s = s.replace(token, "");
        }
        s = s.replaceAll("[0-9A-Za-z]", "");
        return s.trim();
    }

    // ==================================================================
    // 工具
    // ==================================================================

    private static Slot findSlot(List<Slot> slots, Integer id) {
        if (slots == null || id == null) {
            return null;
        }
        for (Slot slot : slots) {
            if (slot.getId() != null && slot.getId().intValue() == id) {
                return slot;
            }
        }
        return null;
    }
}
