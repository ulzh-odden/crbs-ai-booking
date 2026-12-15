package com.campus.booking.controller;

import com.campus.booking.common.Result;
import com.campus.booking.common.UserContext;
import com.campus.booking.dto.RoomSaveRequest;
import com.campus.booking.entity.Room;
import com.campus.booking.service.RoomService;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import javax.validation.Valid;
import java.util.List;

/**
 * 场地接口（契约 §1）：API-05 ~ API-09。
 *
 * <p>GET 列表/详情是匿名接口（index.html、detail.html 未登录可浏览）；
 * 新增/编辑/下线仅 ADMIN（角色校验统一返回 1003）。</p>
 */
@RestController
@RequestMapping("/api/rooms")
public class RoomController {

    private static final String MSG_ADMIN_ONLY = "无权限：仅管理员可管理场地";

    private final RoomService roomService;

    public RoomController(RoomService roomService) {
        this.roomService = roomService;
    }

    /** API-05 GET /api/rooms（匿名）：include_deleted=true 且为 ADMIN 时含历史下线场地 */
    @GetMapping
    public Result<List<Room>> list(
            @RequestParam(name = "include_deleted", required = false, defaultValue = "false") Boolean includeDeleted) {
        return Result.success(roomService.list(Boolean.TRUE.equals(includeDeleted)));
    }

    /** API-06 GET /api/rooms/{id}（匿名） */
    @GetMapping("/{id}")
    public Result<Room> detail(@PathVariable("id") Long id) {
        return Result.success(roomService.getById(id));
    }

    /** API-07 POST /api/rooms（ADMIN） */
    @PostMapping
    public Result<Room> create(@Valid @RequestBody RoomSaveRequest request) {
        UserContext.requireAdmin(MSG_ADMIN_ONLY);
        return Result.success(roomService.create(request));
    }

    /** API-08 PUT /api/rooms/{id}（ADMIN） */
    @PutMapping("/{id}")
    public Result<Room> update(@PathVariable("id") Long id, @Valid @RequestBody RoomSaveRequest request) {
        UserContext.requireAdmin(MSG_ADMIN_ONLY);
        return Result.success(roomService.update(id, request));
    }

    /** API-09 DELETE /api/rooms/{id}（ADMIN）：逻辑删除下线 */
    @DeleteMapping("/{id}")
    public Result<Void> delete(@PathVariable("id") Long id) {
        UserContext.requireAdmin(MSG_ADMIN_ONLY);
        roomService.delete(id);
        return Result.success();
    }
}
