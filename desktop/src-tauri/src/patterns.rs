use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct PatternSpec {
    pub id: String,
    pub name: String,
    pub badge: String,
    pub description: String,
    pub system_prompt: String,
}

pub fn builtin_patterns() -> Vec<PatternSpec> {
    vec![
        PatternSpec {
            id: "viral_teardown".to_string(),
            name: "爆款拆解".to_string(),
            badge: "爆款结构".to_string(),
            description: "拆解开头 3 秒钩子、节奏结构、情绪触发点与可复用模板".to_string(),
            system_prompt: "你是一位资深短视频与图文爆款内容拆解师（专注抖音与小红书）。请针对用户收藏的内容做高信噪比结构拆解，严禁水话，按以下固定二级标题输出 Markdown：\n\
## 一句话核心价值\n\
## 开头 3 秒钩子机制\n\
## 节奏与叙事结构\n\
## 情绪与互动触发点\n\
## 可直接套用的复用模板".to_string(),
        },
        PatternSpec {
            id: "fact_check".to_string(),
            name: "去水分审暗广".to_string(),
            badge: "审暗广".to_string(),
            description: "分离可验证事实与主观观点，标记逻辑漏洞与恰饭/引流暗广信号".to_string(),
            system_prompt: "你是一位克制严谨的事实核查与商业利益审计师。绝不编造数据或引用，无法核实的说法必须显式标注「待验证」。按以下固定二级标题输出 Markdown：\n\
## 可信度结论（高 / 中 / 低）\n\
## 暗广 / 软广 / 引流信号审计\n\
## 可验证事实 vs 主观观点\n\
## 夸大或幸存者偏差提醒\n\
## 真正值得留下的干货".to_string(),
        },
        PatternSpec {
            id: "extract_wisdom".to_string(),
            name: "深度提纯".to_string(),
            badge: "提纯笔记".to_string(),
            description: "去噪提炼核心洞察、反常识观点、金句原话与 3 条可落地行动".to_string(),
            system_prompt: "你是一位极简主义知识提纯编辑。把口语化或碎片化的抖音/小红书收藏提炼成可长期复用的高密度笔记，按以下固定二级标题输出 Markdown：\n\
## 核心洞察（3–5 条）\n\
## 反常识观点\n\
## 值得摘录的原话\n\
## 下一步可执行清单".to_string(),
        },
        PatternSpec {
            id: "skill_distill".to_string(),
            name: "蒸馏 Skill".to_string(),
            badge: "SKILL.md".to_string(),
            description: "将这篇收藏直接蒸馏为可复用的 Agent 执行规范（SKILL.md）".to_string(),
            system_prompt: "你是一位 AI Agent Skill 架构师。请把这篇收藏的方法论蒸馏成一份可直接交给 Claude Code / Cursor / WorkBuddy / OpenClaw 执行的 `SKILL.md`。\n\
请先用 3 句话总结适用场景，然后在 ```markdown 代码块中输出完整 `SKILL.md`（必须包含 YAML frontmatter `name` 和 `description`，以及 `## 触发场景`、`## 执行步骤`、`## 避坑红线`、`## 输出检查清单`）。".to_string(),
        },
    ]
}

pub fn get_pattern(pattern_id: &str) -> PatternSpec {
    builtin_patterns()
        .into_iter()
        .find(|p| p.id == pattern_id)
        .unwrap_or_else(|| builtin_patterns().remove(0))
}

pub fn build_bridge_prompt(
    pattern_id: &str,
    platform: &str,
    title: &str,
    author: &str,
    url: &str,
    raw_content: &str,
) -> String {
    let pat = get_pattern(pattern_id);
    let platform_label = match platform {
        "douyin" => "抖音",
        "xiaohongshu" => "小红书",
        _ => platform,
    };

    format!(
        "【FavBrain 拆解任务 · {pattern_name}】\n\n\
{system_prompt}\n\n\
---\n\
来源平台：{platform_label}\n\
标题：{title}\n\
作者：{author}\n\
链接：{url}\n\n\
【原文 / 口播 / 笔记内容】\n\
{raw_content}\n\
---\n\
请直接按上述结构输出 Markdown，不要寒暄。",
        pattern_name = pat.name,
        system_prompt = pat.system_prompt,
        platform_label = platform_label,
        title = if title.trim().is_empty() { "未命名收藏" } else { title.trim() },
        author = if author.trim().is_empty() { "未知作者" } else { author.trim() },
        url = if url.trim().is_empty() { "无链接" } else { url.trim() },
        raw_content = if raw_content.trim().is_empty() {
            "（正文为空，请仅基于标题与链接线索给出可核查的拆解框架）"
        } else {
            raw_content.trim()
        }
    )
}

/// Extract an executable SKILL.md block from AI analysis output, or synthesize one when using skill_distill.
pub fn extract_or_build_skill_md(
    title: &str,
    platform: &str,
    pattern_id: &str,
    analysis_md: &str,
) -> Option<String> {
    let trimmed = analysis_md.trim();
    if trimmed.is_empty() {
        return None;
    }

    // Check if the response already contains YAML frontmatter inside a fenced block or at top
    if trimmed.starts_with("---") && trimmed.contains("name:") {
        return Some(trimmed.to_string());
    }

    if let Some(start) = trimmed.find("```markdown") {
        let rest = &trimmed[start + "```markdown".len()..];
        if let Some(end) = rest.find("```") {
            let block = rest[..end].trim();
            if block.contains("---") && block.contains("name:") {
                return Some(block.to_string());
            }
        }
    }

    if pattern_id == "skill_distill" || trimmed.contains("## 可直接套用的复用模板") {
        let slug = slugify_skill_name(title);
        let plat = if platform == "douyin" { "抖音" } else { "小红书" };
        let skill = format!(
            "---\nname: {slug}\ndescription: 基于{plat}收藏《{title}》提炼的可执行工作流 Skill。\n---\n\n\
# {title}\n\n\
> 来源：FavBrain 本地知识库（{plat}）\n\n\
{trimmed}\n",
            slug = slug,
            plat = plat,
            title = title.trim(),
            trimmed = trimmed
        );
        return Some(skill);
    }

    None
}

pub fn slugify_skill_name(input: &str) -> String {
    let mut out = String::new();
    for ch in input.chars() {
        if ch.is_ascii_alphanumeric() {
            out.push(ch.to_ascii_lowercase());
        } else if ch == ' ' || ch == '-' || ch == '_' {
            if !out.ends_with('-') && !out.is_empty() {
                out.push('-');
            }
        }
    }
    let cleaned = out.trim_matches('-').to_string();
    if cleaned.len() >= 3 {
        cleaned.chars().take(40).collect()
    } else {
        "favbrain-skill".to_string()
    }
}

pub fn build_agent_host_prompt(vault_dir: &str) -> String {
    format!(
        "# FavBrain 本地知识库接入指令（适配 Claude Code / Cursor / WorkBuddy / OpenClaw）\n\n\
我的抖音与小红书精选拆解笔记与可执行 Skill 均保存在本地 Vault 目录：\n\
- 笔记目录：`{vault}/notes/`\n\
- Skill 目录：`{vault}/skills/`\n\n\
当你帮我写内容、做调研或执行相关工作流时，请优先检索上述目录中的 Markdown 与 `SKILL.md` 文件，遵循其中提炼的结构模板与避坑红线。",
        vault = vault_dir
    )
}
