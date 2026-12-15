package com.campus.booking.ai;

import com.campus.booking.ai.dto.AiStatusVO;
import com.campus.booking.ai.dto.AlternativesRequest;
import com.campus.booking.ai.dto.AlternativesResponse;
import com.campus.booking.ai.dto.ParseRequest;
import com.campus.booking.ai.dto.ParseResponse;
import com.campus.booking.ai.dto.PeakResponse;
import com.campus.booking.ai.dto.QaRequest;
import com.campus.booking.ai.dto.QaResponse;
import com.campus.booking.ai.dto.RecommendRequest;
import com.campus.booking.ai.dto.RecommendResponse;
import com.campus.booking.common.Result;
import com.campus.booking.common.UserContext;
import com.campus.booking.entity.User;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import javax.servlet.http.HttpServletRequest;
import javax.validation.Valid;
import java.util.ArrayList;
import java.util.Arrays;

/**
 * AI 智能功能接口（契约 §1）：AI-01 ~ AI-06。
 *
 * <table>
 *   <tr><th>编号</th><th>方法/路径</th><th>权限</th></tr>
 *   <tr><td>AI-01</td><td>GET /api/ai/status</td><td>匿名</td></tr>
 *   <tr><td>AI-02</td><td>POST /api/ai/parse-reservation</td><td>登录</td></tr>
 *   <tr><td>AI-03</td><td>POST /api/ai/recommend</td><td>登录</td></tr>
 *   <tr><td>AI-04</td><td>POST /api/ai/alternatives</td><td>登录</td></tr>
 *   <tr><td>AI-05</td><td>POST /api/ai/qa</td><td>匿名</td></tr>
 *   <tr><td>AI-06</td><td>GET /api/ai/peak?date=yyyy-MM-dd</td><td>匿名</td></tr>
 * </table>
 *
 * <p>匿名白名单在 {@code LoginInterceptor}（status/qa/peak）；其余接口既由拦截器保证登录，
 * 这里也调用 {@link UserContext#requireUser()} 做兜底。异常统一由 GlobalExceptionHandler 转成
 * {@code Result{code,msg,data}}（1001/1002/1003/1004/5000），AI 服务内部已消化 LLM 的全部失败。</p>
 *
 * <p>限流（契约 §1）：parse 按 userId、qa 按客户端 IP，每分钟 ≤ 20 次；超限返回 1004「请求过于频繁，请稍后再试」。</p>
 */
@RestController
@RequestMapping("/api/ai")
public class AiController {

    private static final String FEATURE_PARSE = "parse_reservation";
    private static final String FEATURE_RECOMMEND = "recommend";
    private static final String FEATURE_ALTERNATIVES = "alternatives";
    private static final String FEATURE_QA = "qa";
    private static final String FEATURE_PEAK = "peak";

    private final AiProperties properties;
    private final AiRateLimiter rateLimiter;
    private final ParseService parseService;
    private final RecommendService recommendService;
    private final AlternativeService alternativeService;
    private final FaqService faqService;
    private final PeakService peakService;

    public AiController(AiProperties properties, AiRateLimiter rateLimiter, ParseService parseService,
                        RecommendService recommendService, AlternativeService alternativeService,
                        FaqService faqService, PeakService peakService) {
        this.properties = properties;
        this.rateLimiter = rateLimiter;
        this.parseService = parseService;
        this.recommendService = recommendService;
        this.alternativeService = alternativeService;
        this.faqService = faqService;
        this.peakService = peakService;
    }

    /** AI-01 GET /api/ai/status（匿名）：当前是本地规则还是 LLM 增强。 */
    @GetMapping("/status")
    public Result<AiStatusVO> status() {
        boolean llm = properties.llmActive();
        AiStatusVO vo = new AiStatusVO();
        vo.setMode(llm ? "llm" : "local");
        vo.setLlmEnabled(llm);
        vo.setModel(llm ? properties.getModel() : null);
        vo.setProvider(properties.providerName());
        vo.setFeatures(new ArrayList<>(Arrays.asList(
                FEATURE_PARSE, FEATURE_RECOMMEND, FEATURE_ALTERNATIVES, FEATURE_QA, FEATURE_PEAK)));
        return Result.success(vo);
    }

    /** AI-02 POST /api/ai/parse-reservation（登录）：自然语言 → 结构化参数 + 候选方案（不直接提交）。 */
    @PostMapping("/parse-reservation")
    public Result<ParseResponse> parseReservation(@Valid @RequestBody ParseRequest request) {
        User user = UserContext.requireUser();
        rateLimiter.check("parse:user:" + user.getId());
        return Result.success(parseService.parse(request.getText(), user));
    }

    /** AI-03 POST /api/ai/recommend（登录）：按条件推荐场地/时段 + 推荐理由（始终本地计算）。 */
    @PostMapping("/recommend")
    public Result<RecommendResponse> recommend(@RequestBody RecommendRequest request) {
        UserContext.requireUser();
        return Result.success(recommendService.recommend(request));
    }

    /** AI-04 POST /api/ai/alternatives（登录）：预约冲突原因 + 替代方案（始终本地计算）。 */
    @PostMapping("/alternatives")
    public Result<AlternativesResponse> alternatives(@RequestBody AlternativesRequest request) {
        UserContext.requireUser();
        return Result.success(alternativeService.alternatives(request));
    }

    /** AI-05 POST /api/ai/qa（匿名）：预约规则问答（本地 FAQ 检索；可选 LLM 增强）。 */
    @PostMapping("/qa")
    public Result<QaResponse> qa(@Valid @RequestBody QaRequest request, HttpServletRequest httpRequest) {
        rateLimiter.check("qa:ip:" + clientIp(httpRequest));
        return Result.success(faqService.qa(request.getQuestion()));
    }

    /** AI-06 GET /api/ai/peak?date=yyyy-MM-dd（匿名）：高峰预测/提醒（真实库内统计）。 */
    @GetMapping("/peak")
    public Result<PeakResponse> peak(@RequestParam(name = "date", required = false) String date) {
        return Result.success(peakService.peak(date));
    }

    // ------------------------------------------------------------------

    /** 取客户端 IP（反向代理/隧道场景优先 X-Forwarded-For，其次 X-Real-IP，最后 remoteAddr）。 */
    private String clientIp(HttpServletRequest request) {
        if (request == null) {
            return "unknown";
        }
        String forwarded = request.getHeader("X-Forwarded-For");
        if (forwarded != null && !forwarded.trim().isEmpty()) {
            String first = forwarded.split(",")[0].trim();
            if (!first.isEmpty()) {
                return truncate(first, 64);
            }
        }
        String realIp = request.getHeader("X-Real-IP");
        if (realIp != null && !realIp.trim().isEmpty()) {
            return truncate(realIp.trim(), 64);
        }
        String remote = request.getRemoteAddr();
        return remote == null || remote.isEmpty() ? "unknown" : truncate(remote, 64);
    }

    private static String truncate(String value, int max) {
        return value.length() <= max ? value : value.substring(0, max);
    }
}
