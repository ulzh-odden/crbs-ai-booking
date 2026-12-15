package com.campus.booking.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.campus.booking.entity.Slot;
import org.apache.ibatis.annotations.Select;

import java.util.List;

/**
 * 时段字典 Mapper。
 */
public interface SlotMapper extends BaseMapper<Slot> {

    /** 可用时段列表（API-10）：deleted = 0 AND enabled = 1，按 sort_order 升序。 */
    @Select("SELECT id, start_time, end_time, sort_order, enabled FROM t_slot "
            + "WHERE deleted = 0 AND enabled = 1 ORDER BY sort_order ASC")
    List<Slot> selectEnabled();

    /** 首屏统计：启用中的时段数。 */
    @Select("SELECT COUNT(*) FROM t_slot WHERE deleted = 0 AND enabled = 1")
    long countEnabled();
}
