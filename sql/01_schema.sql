-- =====================================================================
-- 实验十三 · 数据库初始化 01：建库建表（与实验三最终 DDL 完全一致）
-- 课程：Web 设计课程设计            实验：实验十三 核心功能编码与联调
-- DBMS：MySQL 8.0（InnoDB）         字符集：utf8mb4 / utf8mb4_unicode_ci
-- 依据：《实验三 数据库设计》01_最终建库脚本.sql（唯一事实来源，未做任何字段改动）
-- =====================================================================

SET NAMES utf8mb4;

CREATE DATABASE IF NOT EXISTS campus_booking
  DEFAULT CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE campus_booking;

SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS t_reservation;
DROP TABLE IF EXISTS t_slot;
DROP TABLE IF EXISTS t_room;
DROP TABLE IF EXISTS t_user;
SET FOREIGN_KEY_CHECKS = 1;

CREATE TABLE t_user (
  id            BIGINT       NOT NULL AUTO_INCREMENT COMMENT '主键，用户ID',
  username      VARCHAR(50)  NOT NULL COMMENT '登录账号，唯一',
  password_hash VARCHAR(255) NOT NULL COMMENT 'BCrypt 加盐哈希，禁止明文',
  role          VARCHAR(20)  NOT NULL DEFAULT 'STUDENT' COMMENT '角色：STUDENT-学生，ADMIN-管理员',
  real_name     VARCHAR(50)  NOT NULL COMMENT '真实姓名，统一认证返回',
  student_no    VARCHAR(30)  NULL COMMENT '学号；管理员为空。唯一索引允许多个 NULL',
  account_status VARCHAR(20) NOT NULL DEFAULT 'ACTIVE' COMMENT '账号状态：ACTIVE/DISABLED',
  create_time   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  update_time   DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  deleted       TINYINT      NOT NULL DEFAULT 0 COMMENT '逻辑删除：0-未删除，1-已删除',
  PRIMARY KEY (id),
  UNIQUE KEY uk_user_username (username),
  UNIQUE KEY uk_user_student_no (student_no)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='用户表（学生/管理员）';

CREATE TABLE t_room (
  id          BIGINT       NOT NULL AUTO_INCREMENT COMMENT '主键，场地ID',
  name        VARCHAR(100) NOT NULL COMMENT '场地名称',
  location    VARCHAR(200) NOT NULL COMMENT '场地位置',
  capacity    INT          NOT NULL COMMENT '容量（人），业务上应大于 0',
  description VARCHAR(500) NULL COMMENT '场地详情补充',
  status      VARCHAR(20)  NOT NULL DEFAULT 'OPEN' COMMENT '开放状态：OPEN-开放，CLOSED-关闭/维护',
  create_time DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  update_time DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  deleted     TINYINT      NOT NULL DEFAULT 0 COMMENT '逻辑删除：0-未删除，1-已删除',
  PRIMARY KEY (id),
  KEY idx_room_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='场地表';

CREATE TABLE t_slot (
  id          BIGINT     NOT NULL AUTO_INCREMENT COMMENT '主键，时段ID（slot_id）',
  start_time  TIME       NOT NULL COMMENT '开始时间',
  end_time    TIME       NOT NULL COMMENT '结束时间，固定为开始时间 + 1 小时',
  sort_order  SMALLINT   NOT NULL COMMENT '矩阵展示顺序',
  enabled     TINYINT    NOT NULL DEFAULT 1 COMMENT '是否启用：1-启用，0-停用',
  create_time DATETIME   NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间',
  update_time DATETIME   NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  deleted     TINYINT    NOT NULL DEFAULT 0 COMMENT '逻辑删除：0-未删除，1-已删除',
  PRIMARY KEY (id),
  UNIQUE KEY uk_slot_start_time (start_time),
  UNIQUE KEY uk_slot_sort_order (sort_order)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='时段字典表';

CREATE TABLE t_reservation (
  id               BIGINT      NOT NULL AUTO_INCREMENT COMMENT '主键，预约记录ID',
  user_id          BIGINT      NOT NULL COMMENT '预约人（t_user.id）',
  room_id          BIGINT      NOT NULL COMMENT '场地（t_room.id）',
  slot_date        DATE        NOT NULL COMMENT '预约日期，业务上限定未来 24 小时内（应用层校验）',
  slot_id          BIGINT      NOT NULL COMMENT '时段（t_slot.id）',
  status           VARCHAR(20) NOT NULL DEFAULT 'PENDING' COMMENT '状态：PENDING/APPROVED/REJECTED/CANCELLED',
  occupancy_marker TINYINT     NULL DEFAULT 1 COMMENT '有效占用标记：1-占用；拒绝/取消/逻辑删除时置 NULL',
  reviewer_id      BIGINT      NULL COMMENT '审批管理员（t_user.id）',
  review_time      DATETIME    NULL COMMENT '审批时间',
  cancelled_by     BIGINT      NULL COMMENT '取消人（t_user.id）',
  cancelled_time   DATETIME    NULL COMMENT '取消时间',
  reject_reason    VARCHAR(200) NULL COMMENT '拒绝原因',
  cancel_reason    VARCHAR(200) NULL COMMENT '取消原因',
  create_time      DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP COMMENT '创建时间/提交时间',
  update_time      DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP COMMENT '更新时间',
  deleted          TINYINT     NOT NULL DEFAULT 0 COMMENT '逻辑删除：0-未删除，1-已删除',
  PRIMARY KEY (id),
  UNIQUE KEY uk_reservation_active_slot (room_id, slot_date, slot_id, occupancy_marker),
  KEY idx_reservation_user_time (user_id, create_time),
  KEY idx_reservation_status_time (status, create_time),
  KEY idx_reservation_slot (slot_id),
  KEY idx_reservation_reviewer (reviewer_id),
  KEY idx_reservation_cancelled_by (cancelled_by),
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
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci COMMENT='预约表（核心关联实体）';

SELECT @@character_set_database AS db_charset,
       @@collation_database     AS db_collation;
SHOW TABLES;
