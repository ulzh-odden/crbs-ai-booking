package com.campus.booking.ai;

import com.campus.booking.common.BizException;
import org.springframework.stereotype.Component;

import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

/**
 * 内存限流（契约 §1）：防止 LLM 被刷。
 *
 * <p>按 key（parse 用 userId，qa 用 IP）做 60 秒滑动窗口计数，每窗口最多 20 次；
 * 超限抛 1004「请求过于频繁，请稍后再试」。单机内存计数即可，不引入 Redis（演示环境单用户/有限并发）。</p>
 */
@Component
public class AiRateLimiter {

    /** 每窗口允许的最大请求数 */
    public static final int LIMIT_PER_MINUTE = 20;
    /** 窗口长度（毫秒） */
    public static final long WINDOW_MS = 60_000L;

    private static final int CLEANUP_THRESHOLD = 5000;

    private final ConcurrentHashMap<String, Deque<Long>> hits = new ConcurrentHashMap<>();

    /**
     * 记录一次请求；超过限制时抛出 1004。
     *
     * @param key 限流维度（如 {@code parse:user:2}、{@code qa:ip:127.0.0.1}）
     */
    public void check(String key) {
        long now = System.currentTimeMillis();
        Deque<Long> queue = hits.computeIfAbsent(key, k -> new ArrayDeque<>());
        synchronized (queue) {
            while (!queue.isEmpty() && now - queue.peekFirst() >= WINDOW_MS) {
                queue.pollFirst();
            }
            if (queue.size() >= LIMIT_PER_MINUTE) {
                throw BizException.biz("请求过于频繁，请稍后再试");
            }
            queue.addLast(now);
        }
        if (hits.size() > CLEANUP_THRESHOLD) {
            cleanup(now);
        }
    }

    /** 清理已过窗口的空桶，避免长期运行时 map 无限增长。 */
    private void cleanup(long now) {
        for (Map.Entry<String, Deque<Long>> entry : hits.entrySet()) {
            Deque<Long> queue = entry.getValue();
            synchronized (queue) {
                Long last = queue.peekLast();
                if (last == null || now - last >= WINDOW_MS) {
                    hits.remove(entry.getKey(), queue);
                }
            }
        }
    }
}
