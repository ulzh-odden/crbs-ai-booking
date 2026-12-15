package com.campus.booking.ai;

import com.campus.booking.entity.Room;

import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/**
 * 场地类型推断（契约 §0）：数据库没有 room_type 字段，不新增表/字段，
 * 类型一律由场地名称关键词推断。
 *
 * <ul>
 *   <li>自习室：名称含「自习」；</li>
 *   <li>教室：名称含「教学楼」或「教室」；</li>
 *   <li>会议室：名称含「会议室」；</li>
 *   <li>研讨室：名称含「研讨」；</li>
 *   <li>其余 = 「其他」。</li>
 * </ul>
 */
public final class AiRoomTypes {

    public static final String SELF_STUDY = "自习室";
    public static final String CLASSROOM = "教室";
    public static final String MEETING = "会议室";
    public static final String SEMINAR = "研讨室";
    public static final String OTHER = "其他";

    /** 固定展示顺序（options.room_types / 推荐筛选） */
    public static final List<String> CANONICAL = Collections.unmodifiableList(
            Arrays.asList(SELF_STUDY, CLASSROOM, MEETING, SEMINAR, OTHER));

    /** 生成场地简称时允许剥离的楼宇前缀 */
    private static final String[] BUILDING_PREFIXES = {"图书馆", "教学楼", "实验楼", "学生活动中心"};

    private static final Set<String> TYPE_WORDS = new HashSet<>(CANONICAL);

    private AiRoomTypes() {
    }

    /** 由场地名称推断类型。 */
    public static String infer(Room room) {
        if (room == null) {
            return OTHER;
        }
        String name = room.getName() == null ? "" : room.getName();
        if (name.contains("自习")) {
            return SELF_STUDY;
        }
        if (name.contains("教学楼") || name.contains("教室")) {
            return CLASSROOM;
        }
        if (name.contains("会议室")) {
            return MEETING;
        }
        if (name.contains("研讨")) {
            return SEMINAR;
        }
        return OTHER;
    }

    public static boolean isCanonical(String type) {
        return type != null && TYPE_WORDS.contains(type);
    }

    /**
     * 场地可匹配名称：全名 + 可识别简称（如「图书馆自习室A」→「自习室A」）。
     *
     * <p>纯数字简称（教学楼101 → 101）与类型词本身（会议室）不作为简称，避免误匹配。</p>
     */
    public static List<String> namesOf(Room room) {
        List<String> names = new ArrayList<>();
        if (room == null || room.getName() == null) {
            return names;
        }
        String full = room.getName().trim();
        if (full.isEmpty()) {
            return names;
        }
        names.add(full);
        for (String prefix : BUILDING_PREFIXES) {
            if (full.startsWith(prefix)) {
                String rest = full.substring(prefix.length()).trim();
                if (rest.length() >= 3 && !rest.matches("\\d+") && !TYPE_WORDS.contains(rest) && !names.contains(rest)) {
                    names.add(rest);
                }
            }
        }
        return names;
    }
}
