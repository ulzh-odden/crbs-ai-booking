package com.campus.booking.service;

import com.campus.booking.entity.Slot;
import com.campus.booking.mapper.SlotMapper;
import org.springframework.stereotype.Service;

import java.util.List;

/**
 * 时段字典服务（API-10）。
 */
@Service
public class SlotService {

    private final SlotMapper slotMapper;

    public SlotService(SlotMapper slotMapper) {
        this.slotMapper = slotMapper;
    }

    /** API-10 时段字典：deleted = 0 AND enabled = 1，按 sort_order 升序。 */
    public List<Slot> listEnabled() {
        return slotMapper.selectEnabled();
    }

    /** 按 id 取时段（不存在返回 null），供预约业务校验使用。 */
    public Slot getById(Long id) {
        return slotMapper.selectById(id);
    }
}
