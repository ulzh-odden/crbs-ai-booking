package com.campus.booking.dto;

import lombok.Data;

import javax.validation.constraints.Min;
import javax.validation.constraints.NotBlank;
import javax.validation.constraints.NotNull;
import javax.validation.constraints.Pattern;
import javax.validation.constraints.Size;

/**
 * API-07 / API-08 新增、编辑场地的请求体（契约 §3）。
 */
@Data
public class RoomSaveRequest {

    @NotBlank(message = "场地名称不能为空")
    @Size(max = 100, message = "场地名称不能超过 100 个字符")
    private String name;

    @NotBlank(message = "场地位置不能为空")
    @Size(max = 200, message = "场地位置不能超过 200 个字符")
    private String location;

    @NotNull(message = "容量不能为空")
    @Min(value = 1, message = "容量必须为正整数")
    private Integer capacity;

    @Size(max = 500, message = "场地描述不能超过 500 个字符")
    private String description;

    /** 开放状态：OPEN / CLOSED；不传默认 OPEN */
    @Pattern(regexp = "OPEN|CLOSED", message = "开放状态只能是 OPEN 或 CLOSED")
    private String status;
}
