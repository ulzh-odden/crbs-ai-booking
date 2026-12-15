-- =====================================================================
-- CRBS 演示模式（H2 文件库）种子数据
-- ---------------------------------------------------------------------
-- 与 sql/02_seed.sql 同构（同 id、同账号哈希、同状态口径），日期改用 H2 的
-- 相对当前日期函数，任何时间启动都落在「今天 / 明天」的 24 小时窗口内：
--   CURRENT_DATE                             今天
--   TIMESTAMPADD(DAY, 1, CURRENT_DATE)       明天
--   TIMESTAMPADD(HOUR, -5, CURRENT_TIMESTAMP) 5 小时前
-- 所有账号口令均为 123456（库内为 BCrypt 哈希，禁止明文）；数据全部虚构。
-- 基线：6 个有效用户（admin + student01~05）+ 1 个停用逻辑删除账号 student06；
--       5 个开放场地 + 1 个已下线场地；8 个时段；8 条有效预约 + 1 条逻辑删除。
-- =====================================================================

-- ---------- 用户（口令 123456，BCrypt 哈希与 MySQL 种子完全一致） ----------
INSERT INTO t_user (id, username, password_hash, role, real_name, student_no, account_status, create_time, update_time, deleted) VALUES
(1, 'admin',     '$2a$10$u.Tk38O3mopFfQSuYoxA4eU0lB624Qu.e7QajV86t/g6mAtW8I//S', 'ADMIN',   '系统管理员', NULL,       'ACTIVE',   TIMESTAMPADD(DAY, -30, CURRENT_TIMESTAMP), TIMESTAMPADD(DAY, -30, CURRENT_TIMESTAMP), 0),
(2, 'student01', '$2a$10$7k/OrOhpyvm7Zsm5lUS2wuBsuQCDS9.2T3EKSuKJnzVDcnitwvA.m', 'STUDENT', '张三',       '20260001', 'ACTIVE',   TIMESTAMPADD(DAY, -28, CURRENT_TIMESTAMP), TIMESTAMPADD(DAY, -28, CURRENT_TIMESTAMP), 0),
(3, 'student02', '$2a$10$1uG.5vvufbo8SiianyqNb.o0jSUpR7OafhrO9te4PY.hu3EJBLgf6', 'STUDENT', '李四',       '20260002', 'ACTIVE',   TIMESTAMPADD(DAY, -26, CURRENT_TIMESTAMP), TIMESTAMPADD(DAY, -26, CURRENT_TIMESTAMP), 0),
(4, 'student03', '$2a$10$prFjsz9.UYE2y15Xtq2YVu9NjQ6NbgXNLK/iK480nkckyF3jUswcy', 'STUDENT', '王五',       '20260003', 'ACTIVE',   TIMESTAMPADD(DAY, -24, CURRENT_TIMESTAMP), TIMESTAMPADD(DAY, -24, CURRENT_TIMESTAMP), 0),
(5, 'student04', '$2a$10$cqh6RkTLjLsI6nouJrG4WOvvj6DJGRQ1j2iPzG54JagX7NII7mW1S', 'STUDENT', '赵六',       '20260004', 'ACTIVE',   TIMESTAMPADD(DAY, -22, CURRENT_TIMESTAMP), TIMESTAMPADD(DAY, -22, CURRENT_TIMESTAMP), 0),
(6, 'student05', '$2a$10$q3j4lWXtzokAR6z.YwjIK.tqPwSBe6wxwy5QBP3yaQeILUuWvsN86', 'STUDENT', '孙七',       '20260005', 'ACTIVE',   TIMESTAMPADD(DAY, -20, CURRENT_TIMESTAMP), TIMESTAMPADD(DAY, -20, CURRENT_TIMESTAMP), 0),
(7, 'student06', '$2a$10$nePX1.X9r1nZu21LjfnwSe8eXqDBSsEH5lOBa4mOLssgMYX9Vess6', 'STUDENT', '周八',       '20260006', 'DISABLED', TIMESTAMPADD(DAY, -18, CURRENT_TIMESTAMP), TIMESTAMPADD(DAY, -18, CURRENT_TIMESTAMP), 1);

-- ---------- 场地：5 个开放 + 1 个已下线（逻辑删除） ----------
INSERT INTO t_room (id, name, location, capacity, description, status, create_time, update_time, deleted) VALUES
(1, '图书馆自习室A',      '图书馆三层东侧',   60, '安静自习区，配备电源插座与台灯，适合长时间自习。', 'OPEN',   TIMESTAMPADD(DAY, -30, CURRENT_TIMESTAMP), TIMESTAMPADD(DAY, -7, CURRENT_TIMESTAMP), 0),
(2, '图书馆自习室B',      '图书馆三层西侧',   40, '小组讨论与自习均可，靠窗采光好。',                'OPEN',   TIMESTAMPADD(DAY, -30, CURRENT_TIMESTAMP), TIMESTAMPADD(DAY, -7, CURRENT_TIMESTAMP), 0),
(3, '教学楼101',          '教学楼一层',       80, '普通教室改造，课余时间开放为自习场地。',          'OPEN',   TIMESTAMPADD(DAY, -30, CURRENT_TIMESTAMP), TIMESTAMPADD(DAY, -7, CURRENT_TIMESTAMP), 0),
(4, '教学楼202',          '教学楼二层',       50, '小型活动场地，可自习也可用于社团小规模活动。',    'OPEN',   TIMESTAMPADD(DAY, -30, CURRENT_TIMESTAMP), TIMESTAMPADD(DAY, -7, CURRENT_TIMESTAMP), 0),
(5, '学生活动中心会议室', '学生活动中心二层', 20, '需保持安静，适合研讨与小组作业。',                'OPEN',   TIMESTAMPADD(DAY, -30, CURRENT_TIMESTAMP), TIMESTAMPADD(DAY, -7, CURRENT_TIMESTAMP), 0),
(6, '实验楼研讨室',       '实验楼四层',       16, '已停用，仅保留历史数据。',                        'CLOSED', TIMESTAMPADD(DAY, -30, CURRENT_TIMESTAMP), TIMESTAMPADD(DAY, -5, CURRENT_TIMESTAMP), 1);

-- ---------- 时段字典：固定 1 小时一格，8 条（上午 4 + 下午 4） ----------
INSERT INTO t_slot (id, start_time, end_time, sort_order, enabled, create_time, update_time, deleted) VALUES
(1, '08:00:00', '09:00:00', 1, 1, TIMESTAMPADD(DAY, -30, CURRENT_TIMESTAMP), TIMESTAMPADD(DAY, -30, CURRENT_TIMESTAMP), 0),
(2, '09:00:00', '10:00:00', 2, 1, TIMESTAMPADD(DAY, -30, CURRENT_TIMESTAMP), TIMESTAMPADD(DAY, -30, CURRENT_TIMESTAMP), 0),
(3, '10:00:00', '11:00:00', 3, 1, TIMESTAMPADD(DAY, -30, CURRENT_TIMESTAMP), TIMESTAMPADD(DAY, -30, CURRENT_TIMESTAMP), 0),
(4, '11:00:00', '12:00:00', 4, 1, TIMESTAMPADD(DAY, -30, CURRENT_TIMESTAMP), TIMESTAMPADD(DAY, -30, CURRENT_TIMESTAMP), 0),
(5, '13:00:00', '14:00:00', 5, 1, TIMESTAMPADD(DAY, -30, CURRENT_TIMESTAMP), TIMESTAMPADD(DAY, -30, CURRENT_TIMESTAMP), 0),
(6, '14:00:00', '15:00:00', 6, 1, TIMESTAMPADD(DAY, -30, CURRENT_TIMESTAMP), TIMESTAMPADD(DAY, -30, CURRENT_TIMESTAMP), 0),
(7, '15:00:00', '16:00:00', 7, 1, TIMESTAMPADD(DAY, -30, CURRENT_TIMESTAMP), TIMESTAMPADD(DAY, -30, CURRENT_TIMESTAMP), 0),
(8, '16:00:00', '17:00:00', 8, 1, TIMESTAMPADD(DAY, -30, CURRENT_TIMESTAMP), TIMESTAMPADD(DAY, -30, CURRENT_TIMESTAMP), 0);

-- ---------- 预约：覆盖 PENDING / APPROVED / REJECTED / CANCELLED / 逻辑删除 / 今日历史 ----------
INSERT INTO t_reservation
(id, user_id, room_id, slot_date, slot_id, status, occupancy_marker, reviewer_id, review_time, cancelled_by, cancelled_time, reject_reason, cancel_reason, create_time, update_time, deleted) VALUES
-- 明天：待审批 2 条（审批列表的主要工作对象）
(1, 2, 1, TIMESTAMPADD(DAY, 1, CURRENT_DATE), 1, 'PENDING',   1,    NULL, NULL,                                 NULL, NULL,                                 NULL,       NULL,                                 TIMESTAMPADD(HOUR, -5, CURRENT_TIMESTAMP), TIMESTAMPADD(HOUR, -5, CURRENT_TIMESTAMP), 0),
(5, 6, 3, TIMESTAMPADD(DAY, 1, CURRENT_DATE), 4, 'PENDING',   1,    NULL, NULL,                                 NULL, NULL,                                 NULL,       NULL,                                 TIMESTAMPADD(HOUR, -2, CURRENT_TIMESTAMP), TIMESTAMPADD(HOUR, -2, CURRENT_TIMESTAMP), 0),
-- 明天：已通过 2 条（占用演示）
(2, 3, 1, TIMESTAMPADD(DAY, 1, CURRENT_DATE), 2, 'APPROVED',  1,    1,    TIMESTAMPADD(HOUR, -3, CURRENT_TIMESTAMP), NULL, NULL,                                 NULL,       NULL,                                 TIMESTAMPADD(HOUR, -4, CURRENT_TIMESTAMP), TIMESTAMPADD(HOUR, -3, CURRENT_TIMESTAMP), 0),
(6, 2, 3, TIMESTAMPADD(DAY, 1, CURRENT_DATE), 5, 'APPROVED',  1,    1,    TIMESTAMPADD(HOUR, -2, CURRENT_TIMESTAMP), NULL, NULL,                                 NULL,       NULL,                                 TIMESTAMPADD(HOUR, -2, CURRENT_TIMESTAMP), TIMESTAMPADD(HOUR, -2, CURRENT_TIMESTAMP), 0),
-- 明天：已拒绝 1 条（时段已释放）
(3, 4, 2, TIMESTAMPADD(DAY, 1, CURRENT_DATE), 1, 'REJECTED',  NULL, 1,    TIMESTAMPADD(HOUR, -3, CURRENT_TIMESTAMP), NULL, NULL,                                 '场地临时维护', NULL,                             TIMESTAMPADD(HOUR, -4, CURRENT_TIMESTAMP), TIMESTAMPADD(HOUR, -3, CURRENT_TIMESTAMP), 0),
-- 明天：已取消 2 条（学生自己取消 / 管理员强制取消，时段已释放）
(4, 5, 2, TIMESTAMPADD(DAY, 1, CURRENT_DATE), 3, 'CANCELLED', NULL, NULL, NULL,                                 5,    TIMESTAMPADD(HOUR, -2, CURRENT_TIMESTAMP),   NULL,       '课程冲突',                        TIMESTAMPADD(HOUR, -3, CURRENT_TIMESTAMP), TIMESTAMPADD(HOUR, -2, CURRENT_TIMESTAMP), 0),
(7, 3, 4, TIMESTAMPADD(DAY, 1, CURRENT_DATE), 6, 'CANCELLED', NULL, NULL, NULL,                                 1,    TIMESTAMPADD(HOUR, -1, CURRENT_TIMESTAMP),   NULL,       '管理员强制取消',                  TIMESTAMPADD(HOUR, -2, CURRENT_TIMESTAMP), TIMESTAMPADD(HOUR, -1, CURRENT_TIMESTAMP), 0),
-- 今天：已通过 1 条（"我的预约"里可看到历史记录）
(9, 2, 1, CURRENT_DATE,                       1, 'APPROVED',  1,    1,    TIMESTAMPADD(HOUR, -26, CURRENT_TIMESTAMP), NULL, NULL,                                NULL,       NULL,                                 TIMESTAMPADD(HOUR, -28, CURRENT_TIMESTAMP), TIMESTAMPADD(HOUR, -26, CURRENT_TIMESTAMP), 0),
-- 明天：已取消且逻辑删除（演示 "deleted=1 时 occupancy_marker 必须为 NULL"）
(8, 4, 5, TIMESTAMPADD(DAY, 1, CURRENT_DATE), 7, 'CANCELLED', NULL, NULL, NULL,                                 4,    TIMESTAMPADD(HOUR, -1, CURRENT_TIMESTAMP),   NULL,       '误操作取消（逻辑删除演示）',      TIMESTAMPADD(HOUR, -2, CURRENT_TIMESTAMP), TIMESTAMPADD(HOUR, -1, CURRENT_TIMESTAMP), 1);

-- ---------- 自增起点对齐 ----------
-- 种子显式写入了 id（1~9）；H2 的 identity 在显式插入时不会自动前移，
-- 这里统一把自增起点抬到 100，避免新增记录（预约/场地/用户）与种子 id 冲突。
-- （MySQL 显式插入会前移 AUTO_INCREMENT；H2 需显式 RESTART，见 deploy/demo-test.md）
ALTER TABLE t_user        ALTER COLUMN id RESTART WITH 100;
ALTER TABLE t_room        ALTER COLUMN id RESTART WITH 100;
ALTER TABLE t_slot        ALTER COLUMN id RESTART WITH 100;
ALTER TABLE t_reservation ALTER COLUMN id RESTART WITH 100;
