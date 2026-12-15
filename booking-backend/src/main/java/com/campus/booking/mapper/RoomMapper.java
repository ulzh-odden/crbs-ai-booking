package com.campus.booking.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.campus.booking.entity.Room;
import org.apache.ibatis.annotations.Select;

import java.util.List;

/**
 * 场地 Mapper。
 *
 * <p>ADMIN 场地管理页需要看到历史下线（逻辑删除）的场地，所以除了 MyBatis-Plus 默认的
 * （自动过滤 deleted = 0）之外，另提供显式绕过逻辑删除的查询。</p>
 */
public interface RoomMapper extends BaseMapper<Room> {

    /** 场地列表（API-05 默认口径）：deleted = 0，按 id 升序。 */
    @Select("SELECT id, name, location, capacity, description, status, create_time, update_time, deleted "
            + "FROM t_room WHERE deleted = 0 ORDER BY id ASC")
    List<Room> selectAllActive();

    /** ADMIN 场地管理页：包含已逻辑删除（deleted = 1）的历史场地，按 id 升序。 */
    @Select("SELECT id, name, location, capacity, description, status, create_time, update_time, deleted "
            + "FROM t_room ORDER BY id ASC")
    List<Room> selectAllIncludingDeleted();

    /** 首屏统计：未删除场地数。 */
    @Select("SELECT COUNT(*) FROM t_room WHERE deleted = 0")
    long countActive();

    /** 首屏统计：开放中的场地数。 */
    @Select("SELECT COUNT(*) FROM t_room WHERE deleted = 0 AND status = 'OPEN'")
    long countOpen();
}
