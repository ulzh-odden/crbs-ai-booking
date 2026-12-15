-- =====================================================================
-- CRBS 演示模式（H2 文件库，MODE=MySQL）建表脚本
-- ---------------------------------------------------------------------
-- 与 sql/01_schema.sql 同构：4 张表（t_user / t_room / t_slot / t_reservation）、
-- 唯一索引 uk_reservation_active_slot(room_id, slot_date, slot_id, occupancy_marker)
-- 及各外键 / 索引；字段类型与种子数据保持一致（6 用户 / 5 开放+1 下线场地 /
-- 8 时段 / 8 条有效预约 + 1 条逻辑删除）。
--
-- 说明：
--   1) 每次应用启动由 spring.sql.init 执行本脚本：先 DROP 再 CREATE，
--      配合 data.sql 实现「每次启动自动重置演示数据」；
--   2) H2 不支持 MySQL 的 ON UPDATE CURRENT_TIMESTAMP —— 业务代码已在
--      Java 侧显式写入 update_time，表结构只需 DEFAULT CURRENT_TIMESTAMP；
--   3) 唯一索引对 NULL 按 SQL 标准「NULL 互不相等」处理（与 MySQL 一致）：
--      REJECTED / CANCELLED / 逻辑删除行 occupancy_marker = NULL，不参与去重，
--      同一场地/日期/时段可保留多条历史记录；有效占用（marker=1）仍唯一，
--      并发重复预约由数据库唯一索引兜底（DuplicateKeyException → 1004）。
-- =====================================================================

DROP TABLE IF EXISTS t_reservation;
DROP TABLE IF EXISTS t_slot;
DROP TABLE IF EXISTS t_room;
DROP TABLE IF EXISTS t_user;

-- ---------- 用户表（学生 / 管理员） ----------
CREATE TABLE t_user (
  id             BIGINT       NOT NULL AUTO_INCREMENT,
  username       VARCHAR(50)  NOT NULL,
  password_hash  VARCHAR(255) NOT NULL,
  role           VARCHAR(20)  NOT NULL DEFAULT 'STUDENT',
  real_name      VARCHAR(50)  NOT NULL,
  student_no     VARCHAR(30)  NULL,
  account_status VARCHAR(20)  NOT NULL DEFAULT 'ACTIVE',
  create_time    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  update_time    DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  deleted        TINYINT      NOT NULL DEFAULT 0,
  PRIMARY KEY (id),
  CONSTRAINT uk_user_username UNIQUE (username),
  CONSTRAINT uk_user_student_no UNIQUE (student_no)
);

-- ---------- 场地表 ----------
CREATE TABLE t_room (
  id          BIGINT       NOT NULL AUTO_INCREMENT,
  name        VARCHAR(100) NOT NULL,
  location    VARCHAR(200) NOT NULL,
  capacity    INT          NOT NULL,
  description VARCHAR(500) NULL,
  status      VARCHAR(20)  NOT NULL DEFAULT 'OPEN',
  create_time DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  update_time DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  deleted     TINYINT      NOT NULL DEFAULT 0,
  PRIMARY KEY (id)
);
CREATE INDEX idx_room_status ON t_room (status);

-- ---------- 时段字典表 ----------
CREATE TABLE t_slot (
  id          BIGINT   NOT NULL AUTO_INCREMENT,
  start_time  TIME     NOT NULL,
  end_time    TIME     NOT NULL,
  sort_order  SMALLINT NOT NULL,
  enabled     TINYINT  NOT NULL DEFAULT 1,
  create_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  update_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  deleted     TINYINT  NOT NULL DEFAULT 0,
  PRIMARY KEY (id),
  CONSTRAINT uk_slot_start_time UNIQUE (start_time),
  CONSTRAINT uk_slot_sort_order UNIQUE (sort_order)
);

-- ---------- 预约表（核心关联实体） ----------
CREATE TABLE t_reservation (
  id               BIGINT       NOT NULL AUTO_INCREMENT,
  user_id          BIGINT       NOT NULL,
  room_id          BIGINT       NOT NULL,
  slot_date        DATE         NOT NULL,
  slot_id          BIGINT       NOT NULL,
  status           VARCHAR(20)  NOT NULL DEFAULT 'PENDING',
  occupancy_marker TINYINT      NULL DEFAULT 1,
  reviewer_id      BIGINT       NULL,
  review_time      DATETIME     NULL,
  cancelled_by     BIGINT       NULL,
  cancelled_time   DATETIME     NULL,
  reject_reason    VARCHAR(200) NULL,
  cancel_reason    VARCHAR(200) NULL,
  create_time      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  update_time      DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  deleted          TINYINT      NOT NULL DEFAULT 0,
  PRIMARY KEY (id),
  -- 并发防重复的核心唯一索引：有效占用（occupancy_marker=1）同场地/日期/时段只允许一条；
  -- 拒绝/取消/逻辑删除时 occupancy_marker 置 NULL，NULL 互不相等 → 可保留多条历史记录
  CONSTRAINT uk_reservation_active_slot UNIQUE (room_id, slot_date, slot_id, occupancy_marker),
  CONSTRAINT fk_reservation_user FOREIGN KEY (user_id) REFERENCES t_user (id)
    ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT fk_reservation_room FOREIGN KEY (room_id) REFERENCES t_room (id)
    ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT fk_reservation_slot FOREIGN KEY (slot_id) REFERENCES t_slot (id)
    ON DELETE RESTRICT ON UPDATE RESTRICT,
  CONSTRAINT fk_reservation_reviewer FOREIGN KEY (reviewer_id) REFERENCES t_user (id)
    ON DELETE SET NULL ON UPDATE RESTRICT,
  CONSTRAINT fk_reservation_cancelled_by FOREIGN KEY (cancelled_by) REFERENCES t_user (id)
    ON DELETE SET NULL ON UPDATE RESTRICT
);
CREATE INDEX idx_reservation_user_time ON t_reservation (user_id, create_time);
CREATE INDEX idx_reservation_status_time ON t_reservation (status, create_time);
CREATE INDEX idx_reservation_slot ON t_reservation (slot_id);
CREATE INDEX idx_reservation_reviewer ON t_reservation (reviewer_id);
CREATE INDEX idx_reservation_cancelled_by ON t_reservation (cancelled_by);
