package com.campus.booking.service;

import com.campus.booking.common.BizException;
import com.campus.booking.dto.MatrixItemVO;
import com.campus.booking.dto.ReasonRequest;
import com.campus.booking.dto.ReservationCreateRequest;
import com.campus.booking.dto.ReservationVO;
import com.campus.booking.entity.Reservation;
import com.campus.booking.entity.Room;
import com.campus.booking.entity.Slot;
import com.campus.booking.entity.User;
import com.campus.booking.mapper.ReservationMapper;
import com.campus.booking.mapper.RoomMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.LocalTime;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/**
 * 预约服务（API-11 ~ API-17）—— 本系统最核心的业务规则层。
 *
 * <p>业务校验顺序与文案严格按契约 §3 API-12（与实验四原型 store.js 一致）；
 * 并发冲突最终由数据库唯一索引 {@code uk_reservation_active_slot} 兜底。</p>
 */
@Service
public class ReservationService {

    private static final Logger log = LoggerFactory.getLogger(ReservationService.class);

    /** 预约状态 */
    private static final String PENDING = "PENDING";
    private static final String APPROVED = "APPROVED";
    private static final String REJECTED = "REJECTED";
    private static final String CANCELLED = "CANCELLED";

    /** 有效占用状态（数据库上看 occupancy_marker = 1） */
    private static final Set<String> OCCUPYING_STATUS = new HashSet<>(Arrays.asList(PENDING, APPROVED));

    /** 场地/时段/预约相关提示文案（契约 §3 原文，前端 toast 直接展示） */
    private static final String MSG_ROLE_NOT_STUDENT = "管理员账号不参与预约，请使用学生账号";
    private static final String MSG_ROOM_NOT_FOUND = "场地不存在或已下线";
    private static final String MSG_ROOM_CLOSED = "该场地当前未开放";
    /**
     * SRS 表 7：\"未来一天\"严格定义为当前时间起 24 小时内（不是\"今天+明天\"两个自然日）。
     * 提示文案与契约 §3 API-12 同步更新。
     */
    private static final String MSG_DATE_OUT_OF_RANGE = "只能预约当前起 24 小时内的时段";
    private static final String MSG_SLOT_NOT_FOUND = "时段不存在";
    private static final String MSG_SLOT_EXPIRED = "该时段已过期，请选择后面的时段";
    private static final String MSG_SLOT_OCCUPIED = "该时段已被预约，请换一个时段";
    private static final String MSG_RESERVATION_NOT_FOUND = "预约记录不存在或已删除";
    private static final String MSG_CANCEL_ONLY_OWN = "只能取消自己的预约";
    private static final String MSG_ALREADY_FINISHED = "该预约已结束，无需重复取消";
    private static final String MSG_ONLY_PENDING_REVIEW = "只有待审批的预约可以审批";
    private static final String MSG_ADMIN_REVIEW_ONLY = "无权限：仅管理员可审批预约";

    private static final String DEFAULT_REJECT_REASON = "不符合场地使用要求";
    private static final String DEFAULT_CANCEL_BY_ADMIN = "管理员强制取消";
    private static final String DEFAULT_CANCEL_BY_STUDENT = "学生主动取消";

    private final ReservationMapper reservationMapper;
    private final RoomMapper roomMapper;
    private final SlotService slotService;

    public ReservationService(ReservationMapper reservationMapper, RoomMapper roomMapper, SlotService slotService) {
        this.reservationMapper = reservationMapper;
        this.roomMapper = roomMapper;
        this.slotService = slotService;
    }

    // ==================================================================
    // API-12 提交预约
    // ==================================================================

    /**
     * 提交预约。校验顺序（契约 §3 API-12，SRS 表 7 的 24 小时窗口）：
     * <ol>
     *   <li>角色必须 STUDENT → 1004「管理员账号不参与预约，请使用学生账号」；</li>
     *   <li>场地存在且未删除、status = OPEN → 1004「场地不存在或已下线」/「该场地当前未开放」；</li>
     *   <li>时段存在 → 1004「时段不存在」；</li>
     *   <li>时段开始时间晚于 now+24h → 1004 + HTTP 400「只能预约当前起 24 小时内的时段」（SRS 表 20/21：输入非法返回 400）；</li>
     *   <li>时段开始时间已到/已过 → 1004「该时段已过期，请选择后面的时段」；</li>
     *   <li>同场地+日期+时段无有效占用 → 1004「该时段已被预约，请换一个时段」，
     *       捕获 DuplicateKeyException 转同一提示（唯一索引兜底）。</li>
     * </ol>
     */
    @Transactional(rollbackFor = Exception.class)
    public ReservationVO create(ReservationCreateRequest request, User user) {
        // 1. 角色
        if (!"STUDENT".equals(user.getRole())) {
            throw BizException.biz(MSG_ROLE_NOT_STUDENT);
        }
        // 2. 场地
        Room room = roomMapper.selectById(request.getRoomId());
        if (room == null) {
            throw BizException.biz(MSG_ROOM_NOT_FOUND);
        }
        if (!"OPEN".equals(room.getStatus())) {
            throw BizException.biz(MSG_ROOM_CLOSED);
        }
        // 3. 时段存在
        Slot slot = slotService.getById(request.getSlotId());
        if (slot == null) {
            throw BizException.biz(MSG_SLOT_NOT_FOUND);
        }
        // 4. 时间窗校验：SRS「未来一天」= 当前时间起 24 小时内（时刻级，不是自然日）
        LocalDate slotDate = request.getSlotDate();
        LocalDateTime now = LocalDateTime.now();
        LocalDateTime slotStart = LocalDateTime.of(slotDate, slot.getStartTime());
        if (slotStart.isAfter(now.plusHours(24))) {
            // SRS 表 20/21：超 24 小时属于输入非法，返回 400（code 仍统一为 1004，前端只判 code）
            throw BizException.bizWithHttp(MSG_DATE_OUT_OF_RANGE, 400);
        }
        if (!slotStart.isAfter(now)) {
            throw BizException.biz(MSG_SLOT_EXPIRED);
        }
        // 5. 时段已被有效占用（预检；并发由唯一索引兜底）
        if (reservationMapper.countActiveOccupied(request.getRoomId(), slotDate, request.getSlotId()) > 0) {
            throw BizException.biz(MSG_SLOT_OCCUPIED);
        }

        Reservation reservation = new Reservation();
        reservation.setUserId(user.getId());
        reservation.setRoomId(request.getRoomId());
        reservation.setSlotDate(slotDate);
        reservation.setSlotId(request.getSlotId());
        reservation.setStatus(PENDING);
        reservation.setOccupancyMarker(1);
        reservation.setCreateTime(LocalDateTime.now());
        reservation.setUpdateTime(LocalDateTime.now());
        reservation.setDeleted(0);

        try {
            reservationMapper.insert(reservation);
        } catch (DuplicateKeyException e) {
            // 数据库唯一索引 uk_reservation_active_slot 兜底：并发下两人同时抢同一格
            log.warn("[API-12] 唯一索引拦截并发冲突 roomId={} slotDate={} slotId={}",
                    request.getRoomId(), slotDate, request.getSlotId());
            throw BizException.biz(MSG_SLOT_OCCUPIED);
        }
        log.info("[API-12 提交预约] id={} userId={} roomId={} slotDate={} slotId={}",
                reservation.getId(), user.getId(), request.getRoomId(), slotDate, request.getSlotId());
        return reservationMapper.selectVOById(reservation.getId());
    }

    // ==================================================================
    // API-11 时段矩阵
    // ==================================================================

    /**
     * 某场地某日的时段矩阵：每格给出 free / taken / mine / expired / unavailable。
     *
     * <p>状态规则（SRS 表 7「未来一天 = 当前时间起 24 小时」+ 表 12 隐私要求）：</p>
     * <ul>
     *   <li>{@code expired}：该时段开始时间已到/已过（不可预约）；</li>
     *   <li>{@code unavailable}：该时段开始时间晚于 now + 24h（超出\"未来一天\"窗口，不可预约）；</li>
     *   <li>{@code mine}：窗口内、且是当前登录用户自己的有效预约（附本人预约信息）；</li>
     *   <li>{@code taken}：窗口内、且被他人有效占用 —— <b>reservation 置 null</b>，
     *       不返回他人姓名/学号/UserId（SRS 表 12：结果不返回他人姓名、学号等信息）；</li>
     *   <li>{@code free}：窗口内、无人占用（reservation 为 null）。</li>
     * </ul>
     */
    public List<MatrixItemVO> matrix(Long roomId, String dateText, User user) {
        // 场地必须存在（detail.html 的详情页入口，场地不存在直接提示）
        Room room = roomMapper.selectById(roomId);
        if (room == null) {
            throw BizException.biz(MSG_ROOM_NOT_FOUND);
        }
        LocalDate slotDate = parseDate(dateText);
        LocalDate today = LocalDate.now();
        // 只查询今天与明天两个自然日（后天及更远整日都在 24h 窗口外，按 SRS 表 21 返回 400）
        if (slotDate.isBefore(today) || slotDate.isAfter(today.plusDays(1))) {
            throw BizException.bizWithHttp(MSG_DATE_OUT_OF_RANGE, 400);
        }

        List<Slot> slots = slotService.listEnabled();
        List<ReservationVO> occupiedList = reservationMapper.selectByRoomDate(roomId, slotDate);
        LocalDateTime now = LocalDateTime.now();
        LocalDateTime windowEnd = now.plusHours(24);

        List<MatrixItemVO> matrix = new ArrayList<>(slots.size());
        for (Slot slot : slots) {
            LocalDateTime slotStart = LocalDateTime.of(slotDate, slot.getStartTime());
            String state;
            ReservationVO occupied = findOccupied(occupiedList, slot.getId());
            if (!slotStart.isAfter(now)) {
                state = "expired";
            } else if (slotStart.isAfter(windowEnd)) {
                state = "unavailable";
            } else if (occupied != null) {
                state = occupied.getUserId().equals(user.getId()) ? "mine" : "taken";
            } else {
                state = "free";
            }
            // P0-1 隐私修复：只有 mine 才返回预约详情；taken 不返回他人姓名/学号/UserId
            ReservationVO detail = "mine".equals(state) ? occupied : null;
            matrix.add(new MatrixItemVO(slot, state, detail));
        }
        return matrix;
    }

    // ==================================================================
    // API-13 / API-14 列表
    // ==================================================================

    /** API-13 我的预约：当前用户 deleted = 0，按 slot_date 倒序、slot_id 升序。 */
    public List<ReservationVO> listMine(User user) {
        return reservationMapper.selectMine(user.getId());
    }

    /** API-14 全部预约（ADMIN）：可选 status 过滤，按 create_time 倒序。 */
    public List<ReservationVO> listAll(String status, User user) {
        requireAdmin(user, "无权限：仅管理员可查看全部预约");
        String normalized = status == null ? null : status.trim().toUpperCase();
        if (normalized != null && normalized.isEmpty()) {
            normalized = null;
        }
        // 非契约内的状态值按"不过滤"处理，避免前端传空串/未知值时整页报错
        if (normalized != null
                && !PENDING.equals(normalized) && !APPROVED.equals(normalized)
                && !REJECTED.equals(normalized) && !CANCELLED.equals(normalized)) {
            normalized = null;
        }
        return reservationMapper.selectAdminList(normalized);
    }

    // ==================================================================
    // API-15 取消 / 强制取消
    // ==================================================================

    /**
     * 取消预约：学生只能取消自己的；REJECTED / CANCELLED 不可重复取消；
     * 取消后 status = CANCELLED、occupancy_marker = NULL（释放时段）、记录取消人与时间。
     */
    @Transactional(rollbackFor = Exception.class)
    public void cancel(Long id, ReasonRequest request, User user) {
        Reservation reservation = reservationMapper.selectById(id);
        if (reservation == null) {
            throw BizException.biz(MSG_RESERVATION_NOT_FOUND);
        }
        boolean isAdmin = "ADMIN".equals(user.getRole());
        if (!isAdmin && !reservation.getUserId().equals(user.getId())) {
            throw BizException.forbidden(MSG_CANCEL_ONLY_OWN);
        }
        if (CANCELLED.equals(reservation.getStatus()) || REJECTED.equals(reservation.getStatus())) {
            throw BizException.biz(MSG_ALREADY_FINISHED);
        }
        String reason = request == null ? null : trim(request.getReason());
        if (reason == null || reason.isEmpty()) {
            reason = isAdmin ? DEFAULT_CANCEL_BY_ADMIN : DEFAULT_CANCEL_BY_STUDENT;
        }
        LocalDateTime now = LocalDateTime.now();
        reservationMapper.cancel(id, user.getId(), now, truncate(reason, 200));
        log.info("[API-15 取消预约] id={} operator={} role={} released=true",
                id, user.getId(), user.getRole());
    }

    // ==================================================================
    // API-16 审批通过
    // ==================================================================

    /** 审批通过（ADMIN）：仅 PENDING 可审批；成功后 APPROVED、reviewer_id / review_time 落库。 */
    @Transactional(rollbackFor = Exception.class)
    public void approve(Long id, User user) {
        requireAdmin(user, MSG_ADMIN_REVIEW_ONLY);
        Reservation reservation = reservationMapper.selectById(id);
        if (reservation == null) {
            throw BizException.biz(MSG_RESERVATION_NOT_FOUND);
        }
        if (!PENDING.equals(reservation.getStatus())) {
            throw BizException.biz(MSG_ONLY_PENDING_REVIEW);
        }
        int rows = reservationMapper.approve(id, user.getId(), LocalDateTime.now());
        if (rows == 0) {
            // 并发下已被别人审批/取消
            throw BizException.biz(MSG_ONLY_PENDING_REVIEW);
        }
        log.info("[API-16 审批通过] id={} reviewerId={}", id, user.getId());
    }

    // ==================================================================
    // API-17 审批拒绝
    // ==================================================================

    /** 审批拒绝（ADMIN）：仅 PENDING 可审批；成功后 REJECTED、occupancy_marker = NULL（释放时段）。 */
    @Transactional(rollbackFor = Exception.class)
    public void reject(Long id, ReasonRequest request, User user) {
        requireAdmin(user, MSG_ADMIN_REVIEW_ONLY);
        Reservation reservation = reservationMapper.selectById(id);
        if (reservation == null) {
            throw BizException.biz(MSG_RESERVATION_NOT_FOUND);
        }
        if (!PENDING.equals(reservation.getStatus())) {
            throw BizException.biz(MSG_ONLY_PENDING_REVIEW);
        }
        String reason = request == null ? null : trim(request.getReason());
        if (reason == null || reason.isEmpty()) {
            reason = DEFAULT_REJECT_REASON;
        }
        int rows = reservationMapper.reject(id, user.getId(), LocalDateTime.now(), truncate(reason, 200));
        if (rows == 0) {
            throw BizException.biz(MSG_ONLY_PENDING_REVIEW);
        }
        log.info("[API-17 审批拒绝] id={} reviewerId={} reason={}", id, user.getId(), reason);
    }

    // ==================================================================
    // 内部工具
    // ==================================================================

    private ReservationVO findOccupied(List<ReservationVO> list, Long slotId) {
        for (ReservationVO item : list) {
            if (item.getSlotId().equals(slotId)
                    && item.getOccupancyMarker() != null
                    && item.getOccupancyMarker() == 1
                    && OCCUPYING_STATUS.contains(item.getStatus())) {
                return item;
            }
        }
        return null;
    }

    private void requireAdmin(User user, String msg) {
        if (!"ADMIN".equals(user.getRole())) {
            throw BizException.forbidden(msg);
        }
    }

    private LocalDate parseDate(String dateText) {
        if (dateText == null || dateText.isBlank()) {
            throw BizException.param("date：缺少必填参数");
        }
        try {
            return LocalDate.parse(dateText.trim());
        } catch (DateTimeParseException e) {
            throw BizException.param("date：日期格式必须为 yyyy-MM-dd");
        }
    }

    private String trim(String s) {
        return s == null ? null : s.trim();
    }

    private String truncate(String s, int max) {
        if (s == null) {
            return null;
        }
        return s.length() <= max ? s : s.substring(0, max);
    }
}
