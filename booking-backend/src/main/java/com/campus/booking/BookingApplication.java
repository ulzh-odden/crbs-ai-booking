package com.campus.booking;

import org.mybatis.spring.annotation.MapperScan;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

import java.util.TimeZone;

/**
 * 校园自习室/场地分时段预约系统（CRBS）后端启动类。
 *
 * <p>实验十三 · 核心功能编码与联调。接口契约见 {@code docs/01_接口契约表.md}（终版 V1.0）。</p>
 *
 * <p>比赛版：强制 JVM 默认时区为 Asia/Shanghai。云端容器（Railway/Render 等）默认多为 UTC，
 * 而业务规则「24 小时窗口」「今天/明天」「H2 种子相对日期」都以北京时间计算；不设置会在
 * 晚间出现“当天已过的时段仍可预约 / 窗口跨日错位”的问题。这里在启动最早期设置，保证
 * Java 业务时间、H2 种子 CURRENT_DATE、日志时间一致（容器同时设置 TZ=Asia/Shanghai）。</p>
 */
@SpringBootApplication
@MapperScan("com.campus.booking.mapper")
public class BookingApplication {

    public static void main(String[] args) {
        TimeZone.setDefault(TimeZone.getTimeZone("Asia/Shanghai"));
        SpringApplication.run(BookingApplication.class, args);
    }
}
