package com.campus.booking.ai;

import com.campus.booking.ai.dto.FaqItem;
import com.campus.booking.ai.dto.QaResponse;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.core.io.ClassPathResource;
import org.springframework.stereotype.Service;

import java.io.InputStream;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/**
 * AI-05 规则问答服务（契约 §2 AI-05）。
 *
 * <p>FAQ 来源：{@code classpath:ai/faq.json}（15 条，只写已实现事实，出处指向 SRS / 接口契约 / 实现位置）。
 * 检索 = 关键词命中（权重高，0.30/个，封顶 0.90）+ 中文二元组重合（权重低，0.50 × 重合率）；
 * Top3 按 score 降序；最高分低于阈值（0.35）视为未匹配，返回未找到说明 + 3 条热门问题建议。</p>
 *
 * <p>LLM 可选增强：仅配置 Key 时，把 Top3 FAQ 作为唯一事实来源放入 system prompt；
 * LLM 失败/超时/无 Key 时回退本地 FAQ 原文答案，失败时 degraded=true + degraded_reason。
 * 无 Key 时 source="local"，degraded=false。</p>
 */
@Service
public class FaqService {

    private static final Logger log = LoggerFactory.getLogger(FaqService.class);

    /** 命中阈值：低于该分数视为未匹配（调优后：相关问法 ≥ 0.5，无关问法 < 0.4） */
    private static final double MATCH_THRESHOLD = 0.40;
    /** 每个关键词命中权重 */
    private static final double KEYWORD_WEIGHT = 0.30;
    /** 关键词得分上限（避免只靠堆关键词拿满分） */
    private static final double KEYWORD_CAP = 0.90;
    /** 二元组重合权重 */
    private static final double BIGRAM_WEIGHT = 0.50;
    /** 最多返回的命中 FAQ 数 */
    private static final int TOP_K = 3;
    /** 推荐问题数量 */
    private static final int SUGGESTION_COUNT = 3;
    /** 热门问题（FAQ id，按展示顺序） */
    private static final List<String> HOT_FAQ_IDS = Arrays.asList(
            "faq-24h-window", "faq-approve", "faq-duplicate");

    private static final String UNMATCHED_ANSWER =
            "抱歉，我暂时没有找到与该问题匹配的规则说明。你可以换一种问法，或从下面的常见问题中选择；"
                    + "如需人工帮助，请联系系统管理员，或通过项目 README / 演示环境说明中的反馈渠道反馈。";

    private final List<FaqItem> faqs = new ArrayList<>();
    private final ObjectMapper objectMapper;
    private final LlmClient llmClient;
    private final AiProperties properties;

    public FaqService(ObjectMapper objectMapper, LlmClient llmClient, AiProperties properties) {
        this.objectMapper = objectMapper;
        this.llmClient = llmClient;
        this.properties = properties;
        loadFaqs();
    }

    private void loadFaqs() {
        try (InputStream in = new ClassPathResource("ai/faq.json").getInputStream()) {
            List<FaqItem> loaded = objectMapper.readValue(in, new TypeReference<List<FaqItem>>() {
            });
            if (loaded != null) {
                for (FaqItem item : loaded) {
                    if (item != null && item.getId() != null && item.getAnswer() != null) {
                        faqs.add(item);
                    }
                }
            }
            log.info("[AI-05] FAQ 加载完成：{} 条", faqs.size());
        } catch (Exception e) {
            log.error("[AI-05] 加载 ai/faq.json 失败，规则问答将仅返回未匹配提示：{}", e.getMessage());
        }
    }

    /**
     * 规则问答入口。
     */
    public QaResponse qa(String question) {
        String normalized = normalize(question);
        Set<String> questionBigrams = bigrams(normalized);

        List<Scored> scored = new ArrayList<>();
        for (int i = 0; i < faqs.size(); i++) {
            FaqItem item = faqs.get(i);
            double score = score(item, normalized, questionBigrams);
            if (score > 0) {
                scored.add(new Scored(item, score, i));
            }
        }
        scored.sort(Comparator.comparingDouble((Scored s) -> s.score).reversed().thenComparingInt(s -> s.index));
        List<Scored> matched = new ArrayList<>();
        for (Scored s : scored) {
            if (s.score >= MATCH_THRESHOLD && matched.size() < TOP_K) {
                matched.add(s);
            }
        }

        QaResponse resp = new QaResponse();
        resp.setSuggestions(suggestions(matched));
        if (matched.isEmpty()) {
            resp.setAnswer(UNMATCHED_ANSWER);
            resp.setSource("local");
            resp.setDegraded(false);
            resp.setDegradedReason(null);
            resp.setMatched(new ArrayList<>());
            return resp;
        }

        List<QaResponse.Matched> matchedVos = new ArrayList<>();
        for (Scored s : matched) {
            QaResponse.Matched vo = new QaResponse.Matched();
            vo.setId(s.item.getId());
            vo.setQuestion(s.item.getQuestion());
            vo.setSource(s.item.getSource());
            vo.setScore(s.score);
            matchedVos.add(vo);
        }
        resp.setMatched(matchedVos);

        // 本地 FAQ 原文作为兜底答案
        String answer = matched.get(0).item.getAnswer();
        String source = "local";
        boolean degraded = false;
        String degradedReason = null;

        if (properties.llmActive()) {
            LlmClient.Outcome outcome = llmClient.chat(buildQaSystemPrompt(matched), question);
            if (!outcome.isOk()) {
                degraded = true;
                degradedReason = outcome.getReason();
                log.warn("[AI-05] LLM 不可用，回退本地 FAQ 答案：reason={}", outcome.getReason());
            } else {
                String content = llmClient.stripCodeFence(outcome.getContent());
                if (content == null || content.trim().isEmpty()) {
                    degraded = true;
                    degradedReason = LlmClient.REASON_INVALID_OUTPUT;
                    log.warn("[AI-05] LLM 返回空答案，回退本地 FAQ 答案");
                } else {
                    answer = content.trim();
                    source = "llm";
                    log.info("[AI-05] LLM 增强回答成功：matchedTop={} chars={}", matched.get(0).item.getId(), answer.length());
                }
            }
        }

        resp.setAnswer(answer);
        resp.setSource(source);
        resp.setDegraded(degraded);
        resp.setDegradedReason(degradedReason);
        return resp;
    }

    // ==================================================================
    // 检索评分
    // ==================================================================

    private double score(FaqItem item, String normalizedQuestion, Set<String> questionBigrams) {
        double keywordScore = 0.0;
        if (item.getKeywords() != null) {
            for (String raw : item.getKeywords()) {
                String keyword = normalize(raw);
                if (!keyword.isEmpty() && normalizedQuestion.contains(keyword)) {
                    keywordScore += KEYWORD_WEIGHT;
                    if (keywordScore >= KEYWORD_CAP) {
                        keywordScore = KEYWORD_CAP;
                        break;
                    }
                }
            }
        }
        StringBuilder corpus = new StringBuilder(item.getQuestion() == null ? "" : item.getQuestion());
        if (item.getKeywords() != null) {
            for (String raw : item.getKeywords()) {
                corpus.append(' ').append(raw == null ? "" : raw);
            }
        }
        Set<String> faqBigrams = bigrams(normalize(corpus.toString()));
        int overlap = 0;
        for (String bg : questionBigrams) {
            if (faqBigrams.contains(bg)) {
                overlap++;
            }
        }
        double bigramScore = questionBigrams.isEmpty() ? 0.0 : BIGRAM_WEIGHT * overlap / questionBigrams.size();
        return round2(Math.min(1.0, keywordScore + bigramScore));
    }

    /** 归一化：转小写并只保留中文、字母、数字（去掉标点与空白）。 */
    static String normalize(String text) {
        if (text == null) {
            return "";
        }
        return text.toLowerCase(Locale.ROOT).replaceAll("[^\\u4e00-\\u9fa5a-z0-9]", "");
    }

    /** 连续二元组集合（长度 < 2 返回空集）。 */
    static Set<String> bigrams(String normalized) {
        Set<String> result = new HashSet<>();
        if (normalized == null || normalized.length() < 2) {
            return result;
        }
        for (int i = 0; i + 2 <= normalized.length(); i++) {
            result.add(normalized.substring(i, i + 2));
        }
        return result;
    }

    private static double round2(double value) {
        return Math.round(value * 100.0) / 100.0;
    }

    /** 推荐问题：热门问题优先，排除已命中项，再按 FAQ 顺序补齐 3 条。 */
    private List<String> suggestions(List<Scored> matched) {
        Set<String> matchedIds = new HashSet<>();
        for (Scored s : matched) {
            matchedIds.add(s.item.getId());
        }
        List<String> result = new ArrayList<>();
        Set<String> added = new HashSet<>();
        for (String id : HOT_FAQ_IDS) {
            FaqItem item = byId(id);
            if (item != null && !matchedIds.contains(id) && added.add(id)) {
                result.add(item.getQuestion());
            }
        }
        for (FaqItem item : faqs) {
            if (result.size() >= SUGGESTION_COUNT) {
                break;
            }
            if (!matchedIds.contains(item.getId()) && added.add(item.getId())) {
                result.add(item.getQuestion());
            }
        }
        return result.size() > SUGGESTION_COUNT ? new ArrayList<>(result.subList(0, SUGGESTION_COUNT)) : result;
    }

    private FaqItem byId(String id) {
        for (FaqItem item : faqs) {
            if (id.equals(item.getId())) {
                return item;
            }
        }
        return null;
    }

    private String buildQaSystemPrompt(List<Scored> matched) {
        StringBuilder sb = new StringBuilder();
        sb.append("你是校园场地预约系统（CRBS）的规则问答助手。你只能依据下面提供的 FAQ 事实回答，")
                .append("不得编造或补充 FAQ 之外的政策、数字或流程。请用简洁中文回答，并在回答末尾用「（出处：...）」标注来源；")
                .append("如果下面的事实不足以回答用户问题，请直接说明未找到依据并建议联系管理员。\n\n【唯一事实来源】\n");
        int index = 1;
        for (Scored s : matched) {
            sb.append('[').append(index++).append("] 问题：").append(s.item.getQuestion()).append('\n')
                    .append("答案：").append(s.item.getAnswer()).append('\n')
                    .append("出处：").append(s.item.getSource()).append("\n\n");
        }
        return sb.toString();
    }

    /** 评分中间结构。 */
    private static final class Scored {
        final FaqItem item;
        final double score;
        final int index;

        Scored(FaqItem item, double score, int index) {
            this.item = item;
            this.score = score;
            this.index = index;
        }
    }
}
