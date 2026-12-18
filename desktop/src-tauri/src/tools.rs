use regex::Regex;
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::env;
use std::path::PathBuf;
use std::process::Command;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct LocalToolStatus {
    pub name: String,
    pub installed: bool,
    pub path: Option<String>,
    pub install_hint: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ToolsSelfCheck {
    pub douyin_cli: LocalToolStatus,
    pub xhs_mcp: LocalToolStatus,
}

#[derive(Debug, Clone, Serialize, Deserialize, PartialEq, Eq)]
pub struct DetectedLink {
    pub platform: String,
    pub url: String,
    pub raw_text: String,
    pub suggested_title: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct ImportedItemDraft {
    pub platform: String,
    pub title: String,
    pub author: String,
    pub url: String,
    pub raw_content: String,
    pub tags: Vec<String>,
}

/// Pure-Rust cross-platform PATH executable lookup (no shell spawned).
pub fn find_in_path(bin_name: &str) -> Option<PathBuf> {
    let path_var = env::var_os("PATH")?;
    let candidates: Vec<String> = if cfg!(windows) {
        vec![
            format!("{bin_name}.exe"),
            format!("{bin_name}.cmd"),
            format!("{bin_name}.bat"),
            bin_name.to_string(),
        ]
    } else {
        vec![bin_name.to_string()]
    };

    for dir in env::split_paths(&path_var) {
        for cand in &candidates {
            let full = dir.join(cand);
            if full.is_file() {
                return Some(full);
            }
        }
    }
    None
}

pub fn check_local_tools() -> ToolsSelfCheck {
    let douyin_path = find_in_path("douyin-open-cli");
    let xhs_path = find_in_path("xiaohongshu-mcp");

    ToolsSelfCheck {
        douyin_cli: LocalToolStatus {
            name: "douyin-open-cli".to_string(),
            installed: douyin_path.is_some(),
            path: douyin_path.map(|p| p.to_string_lossy().to_string()),
            install_hint: "npm i -g douyin-open-cli && douyin-open-cli auth login（未装也可直接粘贴抖音分享口令/链接或导入 JSON）".to_string(),
        },
        xhs_mcp: LocalToolStatus {
            name: "xiaohongshu-mcp".to_string(),
            installed: xhs_path.is_some(),
            path: xhs_path.map(|p| p.to_string_lossy().to_string()),
            install_hint: "严守 0 爬虫不偷 Cookie 红线：推荐直接粘贴小红书分享链接+正文、微信转发文本或离线 JSON；可选配合本机 xiaohongshu-mcp".to_string(),
        },
    }
}

/// Detect Douyin or Xiaohongshu share links from clipboard text.
pub fn detect_clipboard_link(text: &str) -> Option<DetectedLink> {
    let trimmed = text.trim();
    if trimmed.is_empty() || trimmed.len() > 8000 {
        return None;
    }

    let url_re = Regex::new(
        r"(?i)https?://(?:[a-z0-9-]+\.)?(?:douyin\.com|iesdouyin\.com|xiaohongshu\.com|xhslink\.com)/[^\s\u{3000}\u{ff0c}\u{3002}》】」\x22'<>]*",
    )
    .ok()?;

    let matched = url_re.find(trimmed)?;
    let url = matched
        .as_str()
        .trim_end_matches(|c: char| matches!(c, '.' | ',' | ';' | ')' | ']' | '!' | '?'))
        .to_string();

    let lower = url.to_ascii_lowercase();
    let platform = if lower.contains("douyin.com") || lower.contains("iesdouyin.com") {
        "douyin"
    } else if lower.contains("xiaohongshu.com") || lower.contains("xhslink.com") {
        "xiaohongshu"
    } else {
        return None;
    };

    // Extract a clean suggested title by stripping the URL and noisy Douyin/XHS boilerplate
    let stripped = trimmed.replace(&url, " ");
    let cleaned = stripped
        .lines()
        .map(str::trim)
        .filter(|l| !l.is_empty())
        .collect::<Vec<_>>()
        .join(" ");
    let suggested_title = if cleaned.is_empty() {
        if platform == "douyin" {
            "抖音分享链接".to_string()
        } else {
            "小红书分享笔记".to_string()
        }
    } else {
        cleaned.chars().take(60).collect::<String>()
    };

    Some(DetectedLink {
        platform: platform.to_string(),
        url,
        raw_text: trimmed.to_string(),
        suggested_title,
    })
}

/// Parse flexible JSON arrays/objects (including douyin-open-cli JSON output) into item drafts.
pub fn parse_imported_json(
    json_str: &str,
    default_platform: &str,
) -> Result<Vec<ImportedItemDraft>, String> {
    let val: Value =
        serde_json::from_str(json_str).map_err(|e| format!("JSON 格式解析失败：{e}"))?;

    let arr: Vec<&Value> = if let Some(list) = val.as_array() {
        list.iter().collect()
    } else if let Some(list) = val.get("items").and_then(Value::as_array) {
        list.iter().collect()
    } else if let Some(list) = val.get("data").and_then(Value::as_array) {
        list.iter().collect()
    } else if let Some(list) = val
        .get("data")
        .and_then(|d| d.get("list"))
        .and_then(Value::as_array)
    {
        list.iter().collect()
    } else if val.is_object() {
        vec![&val]
    } else {
        return Err("未在 JSON 中找到有效的收藏列表（支持数组或 {items/data: [...]}）".to_string());
    };

    let mut drafts = Vec::new();
    for entry in arr {
        let Some(obj) = entry.as_object() else {
            continue;
        };

        let pick_str = |keys: &[&str]| -> String {
            for k in keys {
                if let Some(s) = obj.get(*k).and_then(Value::as_str) {
                    let t = s.trim();
                    if !t.is_empty() {
                        return t.to_string();
                    }
                }
            }
            String::new()
        };

        let url = pick_str(&["url", "share_url", "link", "note_url", "video_url"]);
        let raw_platform = pick_str(&["platform", "source"]).to_ascii_lowercase();
        let platform = if raw_platform.contains("xhs") || raw_platform.contains("xiaohongshu") || raw_platform.contains("小红书") {
            "xiaohongshu".to_string()
        } else if raw_platform.contains("douyin") || raw_platform.contains("抖音") {
            "douyin".to_string()
        } else if url.contains("xiaohongshu.com") || url.contains("xhslink.com") {
            "xiaohongshu".to_string()
        } else if url.contains("douyin.com") || url.contains("iesdouyin.com") {
            "douyin".to_string()
        } else if default_platform == "xiaohongshu" {
            "xiaohongshu".to_string()
        } else {
            "douyin".to_string()
        };

        let title = pick_str(&["title", "desc", "name", "note_title"]);
        let raw_content = pick_str(&["raw_content", "content", "text", "desc", "transcript", "body"]);
        let author = pick_str(&["author", "nickname", "author_name", "creator"]);

        let final_title = if !title.is_empty() {
            title
        } else if !raw_content.is_empty() {
            raw_content.chars().take(48).collect()
        } else if !url.is_empty() {
            url.clone()
        } else {
            continue;
        };

        let tags: Vec<String> = obj
            .get("tags")
            .and_then(Value::as_array)
            .map(|a| {
                a.iter()
                    .filter_map(Value::as_str)
                    .map(|s| s.trim().to_string())
                    .filter(|s| !s.is_empty())
                    .collect()
            })
            .unwrap_or_default();

        drafts.push(ImportedItemDraft {
            platform,
            title: final_title,
            author,
            url,
            raw_content,
            tags,
        });
    }

    if drafts.is_empty() {
        return Err("JSON 中未解析出任何有效收藏条目（至少需包含 title / desc / content / url 之一）".to_string());
    }
    Ok(drafts)
}

/// Safely invoke locally installed `douyin-open-cli` to pull favorites JSON.
pub fn fetch_douyin_favorites_via_cli() -> Result<Vec<ImportedItemDraft>, String> {
    let Some(bin_path) = find_in_path("douyin-open-cli") else {
        return Err(
            "未检测到本机 douyin-open-cli。请先安装并扫码授权，或直接粘贴抖音分享链接/导入离线 JSON。"
                .to_string(),
        );
    };

    // Try standard JSON export subcommands of douyin-open-cli
    let attempts: &[&[&str]] = &[
        &["favorites", "list", "--json"],
        &["favorite", "list", "--json"],
        &["videos", "list", "--json"],
    ];

    let mut last_err = String::new();
    for args in attempts {
        let output = Command::new(&bin_path).args(*args).output();
        match output {
            Ok(out) if out.status.success() => {
                let stdout = String::from_utf8_lossy(&out.stdout).trim().to_string();
                if stdout.is_empty() {
                    last_err = "douyin-open-cli 返回空内容，请确认是否已登录授权并有收藏内容。".to_string();
                    continue;
                }
                if let Ok(drafts) = parse_imported_json(&stdout, "douyin") {
                    return Ok(drafts);
                } else {
                    last_err = format!(
                        "已调用 douyin-open-cli，但输出不是标准收藏 JSON（片段：{}）。请检查 CLI 版本或改用导入 JSON。",
                        stdout.chars().take(120).collect::<String>()
                    );
                }
            }
            Ok(out) => {
                let stderr = String::from_utf8_lossy(&out.stderr).trim().to_string();
                last_err = if stderr.is_empty() {
                    format!("douyin-open-cli 退出码 {:?}", out.status.code())
                } else {
                    stderr.chars().take(180).collect()
                };
            }
            Err(e) => {
                last_err = format!("无法启动 douyin-open-cli：{e}");
            }
        }
    }

    Err(format!(
        "拉取抖音收藏未成功：{last_err}\n提示：若尚未授权，请先在终端运行 `douyin-open-cli auth login`；或随时直接粘贴抖音分享口令/链接入夹。"
    ))
}
