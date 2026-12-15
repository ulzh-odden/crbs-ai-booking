package com.campus.booking.controller;

import com.campus.booking.common.Result;
import com.campus.booking.dto.StatsVO;
import com.campus.booking.service.StatsService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * 首屏统计接口（契约 §1）：API-19。
 */
@RestController
@RequestMapping("/api/stats")
public class StatsController {

    private final StatsService statsService;

    public StatsController(StatsService statsService) {
        this.statsService = statsService;
    }

    /** API-19 GET /api/stats（匿名）：index.html 首屏统计横幅 */
    @GetMapping
    public Result<StatsVO> stats() {
        return Result.success(statsService.stats());
    }
}
