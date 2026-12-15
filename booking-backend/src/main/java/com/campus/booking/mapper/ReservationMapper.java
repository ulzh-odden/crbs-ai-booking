package com.campus.booking.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.campus.booking.ai.dto.SlotDateCount;
import com.campus.booking.ai.dto.SlotOccupyCount;
import com.campus.booking.dto.ReservationVO;
import com.campus.booking.entity.Reservation;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.List;

/**
 * 预约 Mapper。
 *
 * <p>列表类接口需要"增强字段"（场地名/时段/预约人姓名），这里用连表查询一次性取回，
 * 避免前端为一条记录再查三次表（契约 §2.4）。</p>
 *
 * <p>注意：自定义 {@code @Select} 不会自动加逻辑删除条件，SQL 里都显式写了 {@code r.deleted = 0}。</p>
 */
public interface ReservationMapper extends BaseMapper<Reservation> {

    /** 连表查询的公共列（契约 §2.4 全字段 + 增强字段）。 */
    String VO_COLUMNS = "r.id, r.user_id, r.room_id, r.slot_date, r.slot_id, r.status, r.occupancy_marker, "
            + "r.reviewer_id, r.review_time, r.cancelled_by, r.cancelled_time, r.reject_reason, r.cancel_reason, "
            + "r.create_time, r.update_time, r.deleted, "
            + "rm.name AS room_name, rm.location AS room_location, "
            + "s.start_time AS slot_start_time, s.end_time AS slot_end_time, "
            + "u.real_name AS user_real_name, u.student_no AS user_student_no "
            + "FROM t_reservation r "
            + "LEFT JOIN t_room rm ON rm.id = r.room_id "
            + "LEFT JOIN t_slot s ON s.id = r.slot_id "
            + "LEFT JOIN t_user u ON u.id = r.user_id ";

    /** API-13 我的预约：当前用户 deleted = 0，按 slot_date 倒序、slot_id 升序。 */
    @Select("SELECT " + VO_COLUMNS
            + "WHERE r.deleted = 0 AND r.user_id = #{userId} "
            + "ORDER BY r.slot_date DESC, r.slot_id ASC")
    List<ReservationVO> selectMine(@Param("userId") Long userId);

    /** API-14 全部预约（审批列表）：可按 status 过滤，按 create_time 倒序。 */
    @Select("<script>SELECT " + VO_COLUMNS
            + "WHERE r.deleted = 0 "
            + "<if test='status != null and status != \"\"'> AND r.status = #{status} </if>"
            + "ORDER BY r.create_time DESC, r.id DESC</script>")
    List<ReservationVO> selectAdminList(@Param("status") String status);

    /** API-11 矩阵：某场地某天的全部未删除预约（Java 侧再按占用标记筛选）。 */
    @Select("SELECT " + VO_COLUMNS
            + "WHERE r.deleted = 0 AND r.room_id = #{roomId} AND r.slot_date = #{slotDate}")
    List<ReservationVO> selectByRoomDate(@Param("roomId") Long roomId,
                                         @Param("slotDate") LocalDate slotDate);

    /** 单条预约的增强视图（新增/取消后回显用）。 */
    @Select("SELECT " + VO_COLUMNS + "WHERE r.deleted = 0 AND r.id = #{id}")
    ReservationVO selectVOById(@Param("id") Long id);

    /**
     * 时段是否已被有效占用：occupancy_marker = 1 即占用（PENDING / APPROVED）。
     * 这是业务预检；真正的并发兜底是数据库唯一索引 uk_reservation_active_slot。
     */
    @Select("SELECT COUNT(*) FROM t_reservation WHERE deleted = 0 AND room_id = #{roomId} "
            + "AND slot_date = #{slotDate} AND slot_id = #{slotId} AND occupancy_marker = 1")
    int countActiveOccupied(@Param("roomId") Long roomId,
                            @Param("slotDate") LocalDate slotDate,
                            @Param("slotId") Long slotId);

    /** 首屏统计：今天 + 明天的未删除预约数。 */
    @Select("SELECT COUNT(*) FROM t_reservation WHERE deleted = 0 AND slot_date IN (#{today}, #{tomorrow})")
    long countBySlotDates(@Param("today") LocalDate today, @Param("tomorrow") LocalDate tomorrow);

    /** 首屏统计：某状态的未删除预约数。 */
    @Select("SELECT COUNT(*) FROM t_reservation WHERE deleted = 0 AND status = #{status}")
    long countByStatus(@Param("status") String status);

    /**
     * API-15 取消（含管理员强制取消）：释放时段（occupancy_marker 置 NULL）。
     *
     * <p><b>守护提示</b>：这里必须置 NULL，不能置 0。唯一索引
     * {@code uk_reservation_active_slot(room_id, slot_date, slot_id, occupancy_marker)}
     * 中 NULL 不参与去重，因此同一格可以有多条 CANCELLED 历史记录；
     * 若置 0，同一格第二次取消的 UPDATE 会与历史行撞唯一索引而失败。</p>
     */
    @Update("UPDATE t_reservation SET status = 'CANCELLED', occupancy_marker = NULL, "
            + "cancelled_by = #{cancelledBy}, cancelled_time = #{cancelledTime}, "
            + "cancel_reason = #{cancelReason}, update_time = #{cancelledTime} "
            + "WHERE id = #{id} AND deleted = 0")
    int cancel(@Param("id") Long id,
               @Param("cancelledBy") Long cancelledBy,
               @Param("cancelledTime") LocalDateTime cancelledTime,
               @Param("cancelReason") String cancelReason);

    /** API-16 审批通过：仅 PENDING 可审批，occupancy_marker 保持 1。 */
    @Update("UPDATE t_reservation SET status = 'APPROVED', reviewer_id = #{reviewerId}, "
            + "review_time = #{reviewTime}, update_time = #{reviewTime} "
            + "WHERE id = #{id} AND deleted = 0 AND status = 'PENDING'")
    int approve(@Param("id") Long id,
                @Param("reviewerId") Long reviewerId,
                @Param("reviewTime") LocalDateTime reviewTime);

    /** API-17 审批拒绝：仅 PENDING 可审批，释放时段（occupancy_marker 置 NULL）。 */
    @Update("UPDATE t_reservation SET status = 'REJECTED', occupancy_marker = NULL, "
            + "reviewer_id = #{reviewerId}, review_time = #{reviewTime}, "
            + "reject_reason = #{rejectReason}, update_time = #{reviewTime} "
            + "WHERE id = #{id} AND deleted = 0 AND status = 'PENDING'")
    int reject(@Param("id") Long id,
               @Param("reviewerId") Long reviewerId,
               @Param("reviewTime") LocalDateTime reviewTime,
               @Param("rejectReason") String rejectReason);

    // ==================================================================
    // AI-06 高峰统计（只读聚合；只统计真实库内数据，不伪造历史）
    // 说明：不使用数据库方言函数 DAYOFWEEK（MySQL/H2 行为不同），星期几在 Java 侧由 slot_date 计算，
    // 这里仅按 (slot_date, slot_id) 做可移植的 GROUP BY。
    // ==================================================================

    /** AI-06 历史统计：全量未删除预约按 (slot_date, slot_id) 聚合的行数。 */
    @Select("SELECT slot_date, slot_id, COUNT(*) AS cnt FROM t_reservation WHERE deleted = 0 "
            + "GROUP BY slot_date, slot_id")
    List<SlotDateCount> countHistoryByDateAndSlot();

    /** AI-06 当前占用：某日期各时段的有效占用数（occupancy_marker = 1 且 status ∈ PENDING/APPROVED）。 */
    @Select("SELECT slot_id, COUNT(*) AS cnt FROM t_reservation WHERE deleted = 0 AND slot_date = #{slotDate} "
            + "AND occupancy_marker = 1 AND status IN ('PENDING', 'APPROVED') GROUP BY slot_id")
    List<SlotOccupyCount> countOccupiedByDate(@Param("slotDate") LocalDate slotDate);
}
