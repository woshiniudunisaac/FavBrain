use crate::config::DesktopConfig;
use crate::patterns::{build_bridge_prompt, extract_or_build_skill_md, get_pattern};
use serde::{Deserialize, Serialize};
use serde_json::json;
use std::time::{Duration, Instant};

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ConnectionTestResult {
    pub ok: bool,
    pub latency_ms: u64,
    pub message: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct AiAnalysisResult {
    pub analysis_md: String,
    pub skill_md: Option<String>,
}

/// Basic outbound URL hygiene: allow HTTPS, or localhost/127.0.0.1 HTTP for local Ollama/vLLM.
pub fn validate_outbound_url(raw: &str) -> Result<String, String> {
    let trimmed = raw.trim().trim_end_matches('/');
    if trimmed.is_empty() {
        return Err("API Base URL 不能为空".to_string());
    }
    let lower = trimmed.to_ascii_lowercase();
    if lower.starts_with("https://") {
        return Ok(trimmed.to_string());
    }
    if lower.starts_with("http://localhost")
        || lower.starts_with("http://127.0.0.1")
        || lower.starts_with("http://[::1]")
    {
        return Ok(trimmed.to_string());
    }
    Err("出于安全考虑，仅允许 https:// 接口地址（或本地 localhost / 127.0.0.1）".to_string())
}

pub async fn test_connection(
    base_url: &str,
    api_key: &str,
    model: &str,
) -> Result<ConnectionTestResult, String> {
    let clean_base = validate_outbound_url(base_url)?;
    let clean_key = api_key.trim();
    let clean_model = model.trim();

    if clean_model.is_empty() {
        return Err("请填写 Model 名称（如 doubao-1-5-pro-32k-250115 或 deepseek-chat）".to_string());
    }
    if clean_key.is_empty() && clean_base.starts_with("https://") {
        return Err("请先填写 API Key".to_string());
    }

    let endpoint = format!("{clean_base}/chat/completions");
    let client = reqwest::Client::builder()
        .timeout(Duration::from_secs(20))
        .build()
        .map_err(|e| format!("初始化 HTTP 客户端失败：{e}"))?;

    let started = Instant::now();
    let mut req = client.post(&endpoint).json(&json!({
        "model": clean_model,
        "messages": [
            { "role": "user", "content": "Reply with OK only." }
        ],
        "max_tokens": 12,
        "temperature": 0
    }));
    if !clean_key.is_empty() {
        req = req.bearer_auth(clean_key);
    }

    let resp = req
        .send()
        .await
        .map_err(|e| format!("网络请求失败：{e}"))?;
    let latency_ms = started.elapsed().as_millis() as u64;
    let status = resp.status();
    let body_text = resp.text().await.unwrap_or_default();

    if !status.is_success() {
        let snippet: String = body_text.chars().take(180).collect();
        return Ok(ConnectionTestResult {
            ok: false,
            latency_ms,
            message: format!("接口返回 HTTP {status}：{snippet}"),
        });
    }

    let parsed: serde_json::Value = serde_json::from_str(&body_text).unwrap_or(json!({}));
    let reply = parsed["choices"][0]["message"]["content"]
        .as_str()
        .unwrap_or("OK")
        .trim()
        .to_string();

    Ok(ConnectionTestResult {
        ok: true,
        latency_ms,
        message: format!("连通成功（{latency_ms} ms），模型响应：{reply}"),
    })
}

pub async fn run_byok_analysis(
    cfg: &DesktopConfig,
    pattern_id: &str,
    platform: &str,
    title: &str,
    author: &str,
    url: &str,
    raw_content: &str,
) -> Result<AiAnalysisResult, String> {
    let clean_base = validate_outbound_url(&cfg.api_base_url)?;
    let clean_key = cfg.api_key.trim();
    let clean_model = cfg.api_model.trim();

    if clean_model.is_empty() {
        return Err("尚未配置模型名称，请先在「⚙️ 设置」中完善 BYOK 配置。".to_string());
    }
    if clean_key.is_empty() && clean_base.starts_with("https://") {
        return Err("尚未配置 API Key，请先在「⚙️ 设置」中填入 Key，或使用「一键复制给豆包/Kimi」免费模式。".to_string());
    }

    let pat = get_pattern(pattern_id);
    let user_prompt = build_bridge_prompt(pattern_id, platform, title, author, url, raw_content);
    let endpoint = format!("{clean_base}/chat/completions");

    let client = reqwest::Client::builder()
        .timeout(Duration::from_secs(90))
        .build()
        .map_err(|e| format!("初始化 HTTP 客户端失败：{e}"))?;

    let mut req = client.post(&endpoint).json(&json!({
        "model": clean_model,
        "messages": [
            { "role": "system", "content": pat.system_prompt },
            { "role": "user", "content": user_prompt }
        ],
        "temperature": 0.3
    }));
    if !clean_key.is_empty() {
        req = req.bearer_auth(clean_key);
    }

    let resp = req
        .send()
        .await
        .map_err(|e| format!("调用 AI 接口失败：{e}"))?;
    let status = resp.status();
    let body_text = resp.text().await.unwrap_or_default();

    if !status.is_success() {
        let snippet: String = body_text.chars().take(220).collect();
        return Err(format!("AI 接口返回 HTTP {status}：{snippet}"));
    }

    let parsed: serde_json::Value =
        serde_json::from_str(&body_text).map_err(|e| format!("解析 AI 响应 JSON 失败：{e}"))?;
    let content = parsed["choices"][0]["message"]["content"]
        .as_str()
        .map(str::trim)
        .filter(|s| !s.is_empty())
        .ok_or_else(|| "AI 返回内容为空".to_string())?
        .to_string();

    let skill_md = extract_or_build_skill_md(title, platform, pattern_id, &content);
    Ok(AiAnalysisResult {
        analysis_md: content,
        skill_md,
    })
}
