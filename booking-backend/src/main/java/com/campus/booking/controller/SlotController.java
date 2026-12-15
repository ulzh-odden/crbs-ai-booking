package com.campus.booking.controller;

import com.campus.booking.common.Result;
import com.campus.booking.entity.Slot;
import com.campus.booking.service.SlotService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.List;

/**
 * 时段字典接口（契约 §1）：API-10。
 */
@RestController
@RequestMapping("/api/slots")
public class SlotController {

    private final SlotService slotService;

    public SlotController(SlotService slotService) {
        this.slotService = slotService;
    }

    /** API-10 GET /api/slots（匿名）：deleted = 0 AND enabled = 1，按 sort_order 升序 */
    @GetMapping
    public Result<List<Slot>> list() {
        return Result.success(slotService.listEnabled());
    }
}
