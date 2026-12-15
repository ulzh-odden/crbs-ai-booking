package com.campus.booking.controller;

import com.campus.booking.common.Result;
import com.campus.booking.common.UserContext;
import com.campus.booking.dto.MatrixItemVO;
import com.campus.booking.dto.ReasonRequest;
import com.campus.booking.dto.ReservationCreateRequest;
import com.campus.booking.dto.ReservationVO;
import com.campus.booking.entity.User;
import com.campus.booking.service.ReservationService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import javax.validation.Valid;
import java.util.List;

/**
 * 预约接口（契约 §1）：API-11 矩阵、API-12 提交、API-13 我的、API-14 全部、
 * API-15 取消、API-16 审批通过、API-17 审批拒绝。
 */
@RestController
@RequestMapping("/api")
public class ReservationController {

    private final ReservationService reservationService;

    public ReservationController(ReservationService reservationService) {
        this.reservationService = reservationService;
    }

    /** API-11 GET /api/rooms/{roomId}/matrix?date=yyyy-MM-dd（登录） */
    @GetMapping("/rooms/{roomId}/matrix")
    public Result<List<MatrixItemVO>> matrix(@PathVariable("roomId") Long roomId,
                                             @RequestParam(name = "date", required = false) String date) {
        User user = UserContext.requireUser();
        return Result.success(reservationService.matrix(roomId, date, user));
    }

    /** API-12 POST /api/reservations（STUDENT） */
    @PostMapping("/reservations")
    public Result<ReservationVO> create(@Valid @RequestBody ReservationCreateRequest request) {
        User user = UserContext.requireUser();
        return Result.success(reservationService.create(request, user));
    }

    /** API-13 GET /api/reservations/mine（登录） */
    @GetMapping("/reservations/mine")
    public Result<List<ReservationVO>> mine() {
        User user = UserContext.requireUser();
        return Result.success(reservationService.listMine(user));
    }

    /** API-14 GET /api/reservations?status=PENDING（ADMIN） */
    @GetMapping("/reservations")
    public Result<List<ReservationVO>> listAll(
            @RequestParam(name = "status", required = false) String status) {
        User user = UserContext.requireUser();
        return Result.success(reservationService.listAll(status, user));
    }

    /** API-15 POST /api/reservations/{id}/cancel（本人或 ADMIN） */
    @PostMapping("/reservations/{id}/cancel")
    public Result<Void> cancel(@PathVariable("id") Long id,
                               @RequestBody(required = false) ReasonRequest request) {
        User user = UserContext.requireUser();
        reservationService.cancel(id, request, user);
        return Result.success();
    }

    /** API-16 POST /api/reservations/{id}/approve（ADMIN） */
    @PostMapping("/reservations/{id}/approve")
    public Result<Void> approve(@PathVariable("id") Long id) {
        User user = UserContext.requireUser();
        reservationService.approve(id, user);
        return Result.success();
    }

    /** API-17 POST /api/reservations/{id}/reject（ADMIN） */
    @PostMapping("/reservations/{id}/reject")
    public Result<Void> reject(@PathVariable("id") Long id,
                               @RequestBody(required = false) ReasonRequest request) {
        User user = UserContext.requireUser();
        reservationService.reject(id, request, user);
        return Result.success();
    }
}
