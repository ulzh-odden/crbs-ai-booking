package com.campus.booking.ai.dto;

import lombok.Data;

/**
 * AI-03 POST /api/ai/recommend 请求体（字段均可空）。
 *
 * <p>date 用 String 接收，服务层统一解析并区分 1001（格式非法）与 1004（超出 24 小时窗口）。</p>
 */
@Data
public class RecommendRequest {

    /** 期望日期 yyyy-MM-dd；为空时今天优先、今天无可约再看明天 */
    private String date;
    /** 期望场地类型（自习室/教室/会议室/研讨室/其他），为空表示不限 */
    private String roomType;
    /** 人数；为空表示不限 */
    private Integer people;
    /** 上午 / 下午 / 晚上 / 中午；为空表示不限 */
    private String period;
}
