-- =====================================================================
-- 实验十三 · 数据库初始化 02：测试数据（真实 BCrypt + 相对日期）
-- 说明：
--   1) 所有测试账号口令均为 123456，库内保存 BCrypt(10 轮) 哈希，禁止明文；
--   2) 日期统一用 CURDATE() / CURDATE()+1 生成，任何时间执行都落在"今天/明天"，
--      与实验四原型的"未来 24 小时"假设一致；
--   3) occupancy_marker 规则：PENDING/APPROVED = 1；REJECTED/CANCELLED/逻辑删除 = NULL。
-- =====================================================================

SET NAMES utf8mb4;
USE campus_booking;

SET FOREIGN_KEY_CHECKS = 0;
TRUNCATE TABLE t_reservation;
TRUNCATE TABLE t_slot;
TRUNCATE TABLE t_room;
TRUNCATE TABLE t_user;
SET FOREIGN_KEY_CHECKS = 1;

-- ---------- 用户（口令 123456，BCrypt 哈希由 jBCrypt 0.4 生成并逐个校验） ----------
INSERT INTO t_user (id, username, password_hash, role, real_name, student_no, account_status, create_time, update_time, deleted) VALUES
(1, 'admin',     '$2a$10$u.Tk38O3mopFfQSuYoxA4eU0lB624Qu.e7QajV86t/g6mAtW8I//S', 'ADMIN',   '系统管理员', NULL,       'ACTIVE',   NOW() - INTERVAL 30 DAY, NOW() - INTERVAL 30 DAY, 0),
(2, 'student01', '$2a$10$7k/OrOhpyvm7Zsm5lUS2wuBsuQCDS9.2T3EKSuKJnzVDcnitwvA.m', 'STUDENT', '张三',       '20260001', 'ACTIVE',   NOW() - INTERVAL 28 DAY, NOW() - INTERVAL 28 DAY, 0),
(3, 'student02', '$2a$10$1uG.5vvufbo8SiianyqNb.o0jSUpR7OafhrO9te4PY.hu3EJBLgf6', 'STUDENT', '李四',       '20260002', 'ACTIVE',   NOW() - INTERVAL 26 DAY, NOW() - INTERVAL 26 DAY, 0),
(4, 'student03', '$2a$10$prFjsz9.UYE2y15Xtq2YVu9NjQ6NbgXNLK/iK480nkckyF3jUswcy', 'STUDENT', '王五',       '20260003', 'ACTIVE',   NOW() - INTERVAL 24 DAY, NOW() - INTERVAL 24 DAY, 0),
(5, 'student04', '$2a$10$cqh6RkTLjLsI6nouJrG4WOvvj6DJGRQ1j2iPzG54JagX7NII7mW1S', 'STUDENT', '赵六',       '20260004', 'ACTIVE',   NOW() - INTERVAL 22 DAY, NOW() - INTERVAL 22 DAY, 0),
(6, 'student05', '$2a$10$q3j4lWXtzokAR6z.YwjIK.tqPwSBe6wxwy5QBP3yaQeILUuWvsN86', 'STUDENT', '孙七',       '20260005', 'ACTIVE',   NOW() - INTERVAL 20 DAY, NOW() - INTERVAL 20 DAY, 0),
(7, 'student06', '$2a$10$nePX1.X9r1nZu21LjfnwSe8eXqDBSsEH5lOBa4mOLssgMYX9Vess6', 'STUDENT', '周八',       '20260006', 'DISABLED', NOW() - INTERVAL 18 DAY, NOW() - INTERVAL 18 DAY, 1);

-- ---------- 场地：5 个开放 + 1 个已下线（逻辑删除） ----------
INSERT INTO t_room (id, name, location, capacity, description, status, create_time, update_time, deleted) VALUES
(1, '图书馆自习室A',         '图书馆三层东侧',     60, '安静自习区，配备电源插座与台灯，适合长时间自习。', 'OPEN',   NOW() - INTERVAL 30 DAY, NOW() - INTERVAL 7 DAY, 0),
(2, '图书馆自习室B',         '图书馆三层西侧',     40, '小组讨论与自习均可，靠窗采光好。',                'OPEN',   NOW() - INTERVAL 30 DAY, NOW() - INTERVAL 7 DAY, 0),
(3, '教学楼101',             '教学楼一层',         80, '普通教室改造，课余时间开放为自习场地。',          'OPEN',   NOW() - INTERVAL 30 DAY, NOW() - INTERVAL 7 DAY, 0),
(4, '教学楼202',             '教学楼二层',         50, '小型活动场地，可自习也可用于社团小规模活动。',    'OPEN',   NOW() - INTERVAL 30 DAY, NOW() - INTERVAL 7 DAY, 0),
(5, '学生活动中心会议室',    '学生活动中心二层',   20, '需保持安静，适合研讨与小组作业。',                'OPEN',   NOW() - INTERVAL 30 DAY, NOW() - INTERVAL 7 DAY, 0),
(6, '实验楼研讨室',          '实验楼四层',         16, '已停用，仅保留历史数据。',                        'CLOSED', NOW() - INTERVAL 30 DAY, NOW() - INTERVAL 5 DAY, 1);

-- ---------- 时段字典：固定 1 小时一格，8 条（上午 4 + 下午 4） ----------
INSERT INTO t_slot (id, start_time, end_time, sort_order, enabled, create_time, update_time, deleted) VALUES
(1, '08:00:00', '09:00:00', 1, 1, NOW() - INTERVAL 30 DAY, NOW() - INTERVAL 30 DAY, 0),
(2, '09:00:00', '10:00:00', 2, 1, NOW() - INTERVAL 30 DAY, NOW() - INTERVAL 30 DAY, 0),
(3, '10:00:00', '11:00:00', 3, 1, NOW() - INTERVAL 30 DAY, NOW() - INTERVAL 30 DAY, 0),
(4, '11:00:00', '12:00:00', 4, 1, NOW() - INTERVAL 30 DAY, NOW() - INTERVAL 30 DAY, 0),
(5, '13:00:00', '14:00:00', 5, 1, NOW() - INTERVAL 30 DAY, NOW() - INTERVAL 30 DAY, 0),
(6, '14:00:00', '15:00:00', 6, 1, NOW() - INTERVAL 30 DAY, NOW() - INTERVAL 30 DAY, 0),
(7, '15:00:00', '16:00:00', 7, 1, NOW() - INTERVAL 30 DAY, NOW() - INTERVAL 30 DAY, 0),
(8, '16:00:00', '17:00:00', 8, 1, NOW() - INTERVAL 30 DAY, NOW() - INTERVAL 30 DAY, 0);

-- ---------- 预约：覆盖 PENDING / APPROVED / REJECTED / CANCELLED / 逻辑删除 / 今日历史 ----------
INSERT INTO t_reservation
(id, user_id, room_id, slot_date, slot_id, status, occupancy_marker, reviewer_id, review_time, cancelled_by, cancelled_time, reject_reason, cancel_reason, create_time, update_time, deleted) VALUES
-- 明天：待审批 2 条（审批列表的主要工作对象）
(1, 2, 1, CURDATE() + INTERVAL 1 DAY, 1, 'PENDING',   1,    NULL, NULL,                    NULL, NULL,                      NULL,       NULL,                       NOW() - INTERVAL 5 HOUR, NOW() - INTERVAL 5 HOUR, 0),
(5, 6, 3, CURDATE() + INTERVAL 1 DAY, 4, 'PENDING',   1,    NULL, NULL,                    NULL, NULL,                      NULL,       NULL,                       NOW() - INTERVAL 2 HOUR, NOW() - INTERVAL 2 HOUR, 0),
-- 明天：已通过 2 条（占用演示）
(2, 3, 1, CURDATE() + INTERVAL 1 DAY, 2, 'APPROVED',  1,    1,    NOW() - INTERVAL 3 HOUR, NULL, NULL,                      NULL,       NULL,                       NOW() - INTERVAL 4 HOUR, NOW() - INTERVAL 3 HOUR, 0),
(6, 2, 3, CURDATE() + INTERVAL 1 DAY, 5, 'APPROVED',  1,    1,    NOW() - INTERVAL 2 HOUR, NULL, NULL,                      NULL,       NULL,                       NOW() - INTERVAL 2 HOUR, NOW() - INTERVAL 2 HOUR, 0),
-- 明天：已拒绝 1 条（时段已释放）
(3, 4, 2, CURDATE() + INTERVAL 1 DAY, 1, 'REJECTED',  NULL, 1,    NOW() - INTERVAL 3 HOUR, NULL, NULL,                      '场地临时维护', NULL,                   NOW() - INTERVAL 4 HOUR, NOW() - INTERVAL 3 HOUR, 0),
-- 明天：已取消 2 条（学生自己取消 / 管理员强制取消，时段已释放）
(4, 5, 2, CURDATE() + INTERVAL 1 DAY, 3, 'CANCELLED', NULL, NULL, NULL,                    5,    NOW() - INTERVAL 2 HOUR,   NULL,       '课程冲突',                 NOW() - INTERVAL 3 HOUR, NOW() - INTERVAL 2 HOUR, 0),
(7, 3, 4, CURDATE() + INTERVAL 1 DAY, 6, 'CANCELLED', NULL, NULL, NULL,                    1,    NOW() - INTERVAL 1 HOUR,   NULL,       '管理员强制取消',           NOW() - INTERVAL 2 HOUR, NOW() - INTERVAL 1 HOUR, 0),
-- 今天：已通过 1 条（"我的预约"里可看到历史记录）
(9, 2, 1, CURDATE(),                  1, 'APPROVED',  1,    1,    NOW() - INTERVAL 26 HOUR, NULL, NULL,                      NULL,       NULL,                       NOW() - INTERVAL 28 HOUR, NOW() - INTERVAL 26 HOUR, 0),
-- 明天：已取消且逻辑删除（演示"deleted=1 时 occupancy_marker 必须为 NULL"）
(8, 4, 5, CURDATE() + INTERVAL 1 DAY, 7, 'CANCELLED', NULL, NULL, NULL,                    4,    NOW() - INTERVAL 1 HOUR,   NULL,       '误操作取消（逻辑删除演示）', NOW() - INTERVAL 2 HOUR, NOW() - INTERVAL 1 HOUR, 1);

-- ---------- 初始化结果自检 ----------
SELECT '用户' AS 表, COUNT(*) AS 行数 FROM t_user WHERE deleted = 0
UNION ALL SELECT '场地', COUNT(*) FROM t_room WHERE deleted = 0
UNION ALL SELECT '时段', COUNT(*) FROM t_slot WHERE deleted = 0 AND enabled = 1
UNION ALL SELECT '预约(有效)', COUNT(*) FROM t_reservation WHERE deleted = 0;
SELECT status, COUNT(*) AS cnt FROM t_reservation WHERE deleted = 0 GROUP BY status;
