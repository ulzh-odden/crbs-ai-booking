package com.campus.booking.ai.dto;

import com.fasterxml.jackson.annotation.JsonIgnoreProperties;
import lombok.AllArgsConstructor;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.util.List;

/**
 * FAQ 条目（对应 classpath:ai/faq.json，契约 §2 AI-05）。
 *
 * <p>字段：id / question / keywords[] / answer / source。</p>
 */
@Data
@NoArgsConstructor
@AllArgsConstructor
@JsonIgnoreProperties(ignoreUnknown = true)
public class FaqItem {

    private String id;
    private String question;
    private List<String> keywords;
    private String answer;
    /** 事实出处：SRS 章节 / 接口契约编号 / 实现位置（不得编造） */
    private String source;
}
