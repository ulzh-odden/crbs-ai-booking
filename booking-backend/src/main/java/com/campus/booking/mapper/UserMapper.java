package com.campus.booking.mapper;

import com.baomidou.mybatisplus.core.mapper.BaseMapper;
import com.campus.booking.entity.User;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;

import java.util.List;

/**
 * 用户 Mapper。
 *
 * <p>默认查询走 MyBatis-Plus 的逻辑删除过滤（自动加 {@code deleted = 0}）；
 * 注册查重需要看"已逻辑删除"的历史账号（唯一索引不区分 deleted），所以用自定义 SQL
 * 显式绕过逻辑删除。</p>
 */
public interface UserMapper extends BaseMapper<User> {

    /** 登录名是否已存在（含逻辑删除的历史数据，与 uk_user_username 唯一索引口径一致）。 */
    @Select("SELECT COUNT(*) FROM t_user WHERE username = #{username}")
    int countByUsernameIncludeDeleted(@Param("username") String username);

    /** 学号是否已存在（含逻辑删除的历史数据，与 uk_user_student_no 唯一索引口径一致）。 */
    @Select("SELECT COUNT(*) FROM t_user WHERE student_no = #{studentNo}")
    int countByStudentNoIncludeDeleted(@Param("studentNo") String studentNo);

    /** 管理端用户列表：deleted = 0，按 id 升序（API-18）。 */
    @Select("SELECT id, username, password_hash, role, real_name, student_no, account_status, "
            + "create_time, update_time, deleted FROM t_user WHERE deleted = 0 ORDER BY id ASC")
    List<User> selectAllActive();
}
