package com.campus.booking;

import org.mybatis.spring.annotation.MapperScan;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

/**
 * 校园自习室/场地分时段预约系统（CRBS）后端启动类。
 *
 * <p>实验十三 · 核心功能编码与联调。接口契约见 {@code docs/01_接口契约表.md}（终版 V1.0）。</p>
 */
@SpringBootApplication
@MapperScan("com.campus.booking.mapper")
public class BookingApplication {

    public static void main(String[] args) {
        SpringApplication.run(BookingApplication.class, args);
    }
}
