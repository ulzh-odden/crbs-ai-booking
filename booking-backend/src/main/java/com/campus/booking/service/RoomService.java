package com.campus.booking.service;

import com.campus.booking.common.BizException;
import com.campus.booking.common.UserContext;
import com.campus.booking.dto.RoomSaveRequest;
import com.campus.booking.entity.Room;
import com.campus.booking.mapper.RoomMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDateTime;
import java.util.List;

/**
 * 场地服务（API-05 ~ API-09）。
 */
@Service
public class RoomService {

    private static final Logger log = LoggerFactory.getLogger(RoomService.class);

    private final RoomMapper roomMapper;

    public RoomService(RoomMapper roomMapper) {
        this.roomMapper = roomMapper;
    }

    /**
     * API-05 场地列表，按 id 升序。
     *
     * <p>include_deleted=true 时：ADMIN 返回含历史下线场地的完整列表；
     * 非管理员（或未登录）仍然只返回未删除场地（契约 §3 API-05）。</p>
     */
    public List<Room> list(boolean includeDeleted) {
        if (includeDeleted && UserContext.isAdmin()) {
            return roomMapper.selectAllIncludingDeleted();
        }
        return roomMapper.selectAllActive();
    }

    /** API-06 场地详情；不存在或已下线 → 1004「场地不存在或已下线」。 */
    public Room getById(Long id) {
        Room room = roomMapper.selectById(id);
        if (room == null) {
            throw BizException.biz("场地不存在或已下线");
        }
        return room;
    }

    /** API-07 新增场地。 */
    @Transactional(rollbackFor = Exception.class)
    public Room create(RoomSaveRequest request) {
        Room room = new Room();
        applyRequest(room, request);
        room.setCreateTime(LocalDateTime.now());
        room.setUpdateTime(LocalDateTime.now());
        room.setDeleted(0);
        roomMapper.insert(room);
        log.info("[API-07 新增场地] id={} name={}", room.getId(), room.getName());
        return roomMapper.selectById(room.getId());
    }

    /** API-08 编辑场地。 */
    @Transactional(rollbackFor = Exception.class)
    public Room update(Long id, RoomSaveRequest request) {
        Room exist = getById(id);
        applyRequest(exist, request);
        exist.setUpdateTime(LocalDateTime.now());
        roomMapper.updateById(exist);
        log.info("[API-08 编辑场地] id={} name={}", id, exist.getName());
        return roomMapper.selectById(id);
    }

    /**
     * API-09 下线场地（逻辑删除：deleted = 1）。
     *
     * <p>历史预约保留（预约表通过 room_id 仍可追溯）；已有有效预约只影响后续预约。</p>
     */
    @Transactional(rollbackFor = Exception.class)
    public void delete(Long id) {
        getById(id); // 不存在或已下线 → 1004
        roomMapper.deleteById(id);
        log.info("[API-09 下线场地] id={}", id);
    }

    // ------------------------------------------------------------------

    private void applyRequest(Room room, RoomSaveRequest request) {
        room.setName(request.getName().trim());
        room.setLocation(request.getLocation().trim());
        room.setCapacity(request.getCapacity());
        room.setDescription(request.getDescription() == null ? "" : request.getDescription().trim());
        room.setStatus(request.getStatus() == null || request.getStatus().isBlank()
                ? "OPEN" : request.getStatus().trim().toUpperCase());
    }
}
