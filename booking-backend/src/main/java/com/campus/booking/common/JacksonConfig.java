package com.campus.booking.common;

import com.fasterxml.jackson.datatype.jsr310.deser.LocalDateDeserializer;
import com.fasterxml.jackson.datatype.jsr310.deser.LocalDateTimeDeserializer;
import com.fasterxml.jackson.datatype.jsr310.deser.LocalTimeDeserializer;
import com.fasterxml.jackson.datatype.jsr310.ser.LocalDateSerializer;
import com.fasterxml.jackson.datatype.jsr310.ser.LocalDateTimeSerializer;
import com.fasterxml.jackson.datatype.jsr310.ser.LocalTimeSerializer;
import org.springframework.boot.autoconfigure.jackson.Jackson2ObjectMapperBuilderCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

import java.time.format.DateTimeFormatter;

/**
 * Jackson 日期时间格式（契约 §0）：DATE → {@code yyyy-MM-dd}，
 * TIME → {@code HH:mm:ss}，DATETIME → {@code yyyy-MM-dd HH:mm:ss}。
 *
 * <p>字段命名策略（snake_case）在 {@code application.yml} 里通过
 * {@code spring.jackson.property-naming-strategy: SNAKE_CASE} 全局生效。</p>
 */
@Configuration
public class JacksonConfig {

    public static final String DATE_TIME_PATTERN = "yyyy-MM-dd HH:mm:ss";
    public static final String TIME_PATTERN = "HH:mm:ss";
    public static final String DATE_PATTERN = "yyyy-MM-dd";

    public static final DateTimeFormatter DATETIME_FORMATTER = DateTimeFormatter.ofPattern(DATE_TIME_PATTERN);
    public static final DateTimeFormatter TIME_FORMATTER = DateTimeFormatter.ofPattern(TIME_PATTERN);
    public static final DateTimeFormatter DATE_FORMATTER = DateTimeFormatter.ofPattern(DATE_PATTERN);

    @Bean
    public Jackson2ObjectMapperBuilderCustomizer javaTimeCustomizer() {
        return builder -> {
            // 序列化：Java 时间对象 -> JSON 字符串
            builder.serializers(
                    new LocalDateTimeSerializer(DATETIME_FORMATTER),
                    new LocalTimeSerializer(TIME_FORMATTER),
                    new LocalDateSerializer(DATE_FORMATTER)
            );
            // 反序列化：JSON 字符串 -> Java 时间对象（请求体里的 slot_date / review_time 等）
            builder.deserializers(
                    new LocalDateTimeDeserializer(DATETIME_FORMATTER),
                    new LocalTimeDeserializer(TIME_FORMATTER),
                    new LocalDateDeserializer(DATE_FORMATTER)
            );
        };
    }
}
