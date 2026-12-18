use serde::{Deserialize, Serialize};
use std::fs;
use std::path::{Path, PathBuf};

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(default)]
pub struct DesktopConfig {
    pub onboarding_completed: bool,
    /// "free_bridge" | "byok" | "agent_host"
    pub ai_mode: String,
    /// "doubao_ark" | "deepseek" | "openai"
    pub ai_preset: String,
    pub api_base_url: String,
    pub api_key: String,
    pub api_model: String,
    pub vault_dir: String,
    pub clipboard_watch_enabled: bool,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct AiPresetInfo {
    pub id: String,
    pub label: String,
    pub base_url: String,
    pub default_model: String,
    pub hint: String,
}

pub fn default_data_dir() -> PathBuf {
    if let Ok(custom) = std::env::var("FAVBRAIN_HOME") {
        let trimmed = custom.trim();
        if !trimmed.is_empty() {
            return PathBuf::from(trimmed);
        }
    }
    dirs::home_dir()
        .unwrap_or_else(|| PathBuf::from("."))
        .join(".favbrain")
}

pub fn default_vault_dir() -> PathBuf {
    if let Ok(custom) = std::env::var("FAVBRAIN_VAULT_DIR") {
        let trimmed = custom.trim();
        if !trimmed.is_empty() {
            return PathBuf::from(trimmed);
        }
    }
    dirs::home_dir()
        .unwrap_or_else(|| PathBuf::from("."))
        .join("FavBrain-Vault")
}

impl Default for DesktopConfig {
    fn default() -> Self {
        Self {
            onboarding_completed: false,
            ai_mode: "free_bridge".to_string(),
            ai_preset: "doubao_ark".to_string(),
            api_base_url: "https://ark.cn-beijing.volces.com/api/v3".to_string(),
            api_key: String::new(),
            api_model: "doubao-1-5-pro-32k-250115".to_string(),
            vault_dir: default_vault_dir().to_string_lossy().to_string(),
            clipboard_watch_enabled: true,
        }
    }
}

pub fn builtin_presets() -> Vec<AiPresetInfo> {
    vec![
        AiPresetInfo {
            id: "doubao_ark".to_string(),
            label: "火山方舟（豆包 API）".to_string(),
            base_url: "https://ark.cn-beijing.volces.com/api/v3".to_string(),
            default_model: "doubao-1-5-pro-32k-250115".to_string(),
            hint: "在火山方舟控制台创建推理接入点或填写 Doubao 模型 ID".to_string(),
        },
        AiPresetInfo {
            id: "deepseek".to_string(),
            label: "DeepSeek 官方".to_string(),
            base_url: "https://api.deepseek.com/v1".to_string(),
            default_model: "deepseek-chat".to_string(),
            hint: "高性价比中文长文拆解与审暗广推荐".to_string(),
        },
        AiPresetInfo {
            id: "openai".to_string(),
            label: "OpenAI 兼容接口".to_string(),
            base_url: "https://api.openai.com/v1".to_string(),
            default_model: "gpt-4o-mini".to_string(),
            hint: "支持任何 OpenAI Chat Completions 兼容中转或本地 Ollama".to_string(),
        },
    ]
}

pub fn config_path(data_dir: &Path) -> PathBuf {
    data_dir.join("desktop_config.json")
}

pub fn load_config(data_dir: &Path) -> DesktopConfig {
    let path = config_path(data_dir);
    if !path.exists() {
        return DesktopConfig::default();
    }
    match fs::read_to_string(&path) {
        Ok(raw) => serde_json::from_str::<DesktopConfig>(&raw).unwrap_or_default(),
        Err(_) => DesktopConfig::default(),
    }
}

pub fn save_config(data_dir: &Path, cfg: &DesktopConfig) -> Result<PathBuf, String> {
    fs::create_dir_all(data_dir).map_err(|e| format!("Failed to create config dir: {e}"))?;
    let path = config_path(data_dir);
    let payload =
        serde_json::to_string_pretty(cfg).map_err(|e| format!("Failed to serialize config: {e}"))?;
    fs::write(&path, payload).map_err(|e| format!("Failed to write config: {e}"))?;

    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        let perms = fs::Permissions::from_mode(0o600);
        fs::set_permissions(&path, perms)
            .map_err(|e| format!("Failed to chmod 600 config file: {e}"))?;
    }

    Ok(path)
}
