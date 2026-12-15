package com.campus.booking.ai;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.ZoneId;

/**
 * AI 模块统一时间口径：Asia/Shanghai（契约 §0）。
 *
 * <p>24 小时窗口统一按 {@code (now, now+24h]} 计算，与既有预约/矩阵实现保持一致。</p>
 */
public final class AiTime {

    /** 契约固定时区 */
    public static final ZoneId ZONE = ZoneId.of("Asia/Shanghai");

    /** 24 小时可预约窗口时长 */
    public static final int WINDOW_HOURS = 24;

    private AiTime() {
    }

    public static LocalDateTime now() {
        return LocalDateTime.now(ZONE);
    }

    public static LocalDate today() {
        return LocalDate.now(ZONE);
    }
}
