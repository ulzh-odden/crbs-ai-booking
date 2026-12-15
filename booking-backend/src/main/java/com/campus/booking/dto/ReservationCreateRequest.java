package com.campus.booking.dto;

import com.fasterxml.jackson.annotation.JsonFormat;
import lombok.Data;

import javax.validation.constraints.NotNull;
import java.time.LocalDate;

/**
 * API-12 提交预约请求（契约 §3 API-12）。
 *
 * <p>{@code slot_date} 的 JSON 格式固定 {@code yyyy-MM-dd}（契约 §0 的 DATE 格式）。</p>
 */
@Data
public class ReservationCreateRequest {

    @NotNull(message = "场地 ID 不能为空")
    private Long roomId;

    @NotNull(message = "预约日期不能为空")
    @JsonFormat(pattern = "yyyy-MM-dd")
    private LocalDate slotDate;

    @NotNull(message = "时段 ID 不能为空")
    private Long slotId;
}
