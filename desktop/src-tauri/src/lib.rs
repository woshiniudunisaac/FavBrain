pub mod ai;
pub mod config;
pub mod db;
pub mod patterns;
pub mod tools;

use crate::ai::{run_byok_analysis, test_connection, ConnectionTestResult};
use crate::config::{
    builtin_presets, default_data_dir, load_config, save_config, AiPresetInfo, DesktopConfig,
};
use crate::db::{sync_item_to_vault, BookmarkItem, CreateItemInput, Database, LibraryStats};
use crate::patterns::{
    build_agent_host_prompt, build_bridge_prompt, builtin_patterns, extract_or_build_skill_md,
    PatternSpec,
};
use crate::tools::{
    check_local_tools, detect_clipboard_link, fetch_douyin_favorites_via_cli, parse_imported_json,
    ToolsSelfCheck,
};
use serde::Serialize;
use std::path::PathBuf;
use std::process::Command;
use std::sync::atomic::{AtomicBool, Ordering};
use std::sync::{Arc, Mutex};
use std::time::Duration;
use tauri::menu::{Menu, MenuItem};
use tauri::tray::{MouseButton, MouseButtonState, TrayIconBuilder, TrayIconEvent};
use tauri::{Emitter, Manager, State};
use uuid::Uuid;

pub struct AppState {
    pub data_dir: PathBuf,
    pub db: Mutex<Database>,
    pub config: Mutex<DesktopConfig>,
    pub clipboard_enabled: Arc<AtomicBool>,
}

#[derive(Debug, Serialize)]
pub struct BootstrapPayload {
    pub version: String,
    pub config: DesktopConfig,
    pub presets: Vec<AiPresetInfo>,
    pub patterns: Vec<PatternSpec>,
    pub tools: ToolsSelfCheck,
    pub stats: LibraryStats,
    pub agent_prompt: String,
}

#[tauri::command]
fn get_bootstrap(state: State<'_, AppState>) -> Result<BootstrapPayload, String> {
    let cfg = state
        .config
        .lock()
        .map_err(|_| "Config lock poisoned".to_string())?
        .clone();
    let stats = state
        .db
        .lock()
        .map_err(|_| "DB lock poisoned".to_string())?
        .stats()?;
    let agent_prompt = build_agent_host_prompt(&cfg.vault_dir);

    Ok(BootstrapPayload {
        version: env!("CARGO_PKG_VERSION").to_string(),
        config: cfg,
        presets: builtin_presets(),
        patterns: builtin_patterns(),
        tools: check_local_tools(),
        stats,
        agent_prompt,
    })
}

#[tauri::command]
fn save_desktop_config(
    state: State<'_, AppState>,
    new_config: DesktopConfig,
) -> Result<DesktopConfig, String> {
    save_config(&state.data_dir, &new_config)?;
    state
        .clipboard_enabled
        .store(new_config.clipboard_watch_enabled, Ordering::Relaxed);
    let mut guard = state
        .config
        .lock()
        .map_err(|_| "Config lock poisoned".to_string())?;
    *guard = new_config.clone();
    Ok(new_config)
}

#[tauri::command]
fn refresh_tools_check() -> ToolsSelfCheck {
    check_local_tools()
}

#[tauri::command]
fn list_items(
    state: State<'_, AppState>,
    platform: Option<String>,
    query: Option<String>,
    unread_only: bool,
) -> Result<Vec<BookmarkItem>, String> {
    let db = state
        .db
        .lock()
        .map_err(|_| "DB lock poisoned".to_string())?;
    db.list_items(platform.as_deref(), query.as_deref(), unread_only)
}

#[tauri::command]
fn get_stats(state: State<'_, AppState>) -> Result<LibraryStats, String> {
    let db = state
        .db
        .lock()
        .map_err(|_| "DB lock poisoned".to_string())?;
    db.stats()
}

#[tauri::command]
fn create_item(state: State<'_, AppState>, input: CreateItemInput) -> Result<BookmarkItem, String> {
    let item = {
        let db = state
            .db
            .lock()
            .map_err(|_| "DB lock poisoned".to_string())?;
        db.create_item(input, false)?
    };
    let vault_dir = {
        let cfg = state
            .config
            .lock()
            .map_err(|_| "Config lock poisoned".to_string())?;
        PathBuf::from(&cfg.vault_dir)
    };
    let _ = sync_item_to_vault(&vault_dir, &item);
    Ok(item)
}

#[tauri::command]
fn import_items_json(
    state: State<'_, AppState>,
    json_str: String,
    default_platform: String,
) -> Result<usize, String> {
    let drafts = parse_imported_json(&json_str, &default_platform)?;
    let vault_dir = {
        let cfg = state
            .config
            .lock()
            .map_err(|_| "Config lock poisoned".to_string())?;
        PathBuf::from(&cfg.vault_dir)
    };
    let db = state
        .db
        .lock()
        .map_err(|_| "DB lock poisoned".to_string())?;
    let mut imported = 0usize;
    for d in drafts {
        let item = db.create_item(
            CreateItemInput {
                platform: d.platform,
                title: d.title,
                author: d.author,
                url: d.url,
                raw_content: d.raw_content,
                tags: d.tags,
            },
            false,
        )?;
        let _ = sync_item_to_vault(&vault_dir, &item);
        imported += 1;
    }
    Ok(imported)
}

#[tauri::command]
fn sync_douyin_cli(state: State<'_, AppState>) -> Result<usize, String> {
    let drafts = fetch_douyin_favorites_via_cli()?;
    let vault_dir = {
        let cfg = state
            .config
            .lock()
            .map_err(|_| "Config lock poisoned".to_string())?;
        PathBuf::from(&cfg.vault_dir)
    };
    let db = state
        .db
        .lock()
        .map_err(|_| "DB lock poisoned".to_string())?;
    let mut imported = 0usize;
    for d in drafts {
        let item = db.create_item(
            CreateItemInput {
                platform: d.platform,
                title: d.title,
                author: d.author,
                url: d.url,
                raw_content: d.raw_content,
                tags: d.tags,
            },
            false,
        )?;
        let _ = sync_item_to_vault(&vault_dir, &item);
        imported += 1;
    }
    Ok(imported)
}

#[tauri::command]
fn toggle_item_read(state: State<'_, AppState>, id: String) -> Result<BookmarkItem, String> {
    let db = state
        .db
        .lock()
        .map_err(|_| "DB lock poisoned".to_string())?;
    db.toggle_read(&id)
}

#[tauri::command]
fn delete_item(state: State<'_, AppState>, id: String) -> Result<(), String> {
    let db = state
        .db
        .lock()
        .map_err(|_| "DB lock poisoned".to_string())?;
    db.delete_item(&id)
}

#[tauri::command]
fn build_prompt_for_item(
    state: State<'_, AppState>,
    id: String,
    pattern_id: String,
) -> Result<String, String> {
    let item = {
        let db = state
            .db
            .lock()
            .map_err(|_| "DB lock poisoned".to_string())?;
        db.get_item(&id)?
            .ok_or_else(|| "未找到该收藏条目".to_string())?
    };
    Ok(build_bridge_prompt(
        &pattern_id,
        &item.platform,
        &item.title,
        &item.author,
        &item.url,
        &item.raw_content,
    ))
}

#[tauri::command]
fn copy_text_to_clipboard(text: String) -> Result<(), String> {
    let mut cb = arboard::Clipboard::new().map_err(|e| format!("无法访问系统剪贴板：{e}"))?;
    cb.set_text(text)
        .map_err(|e| format!("写入系统剪贴板失败：{e}"))
}

#[tauri::command]
fn save_pasted_analysis(
    state: State<'_, AppState>,
    id: String,
    pattern_id: String,
    analysis_md: String,
) -> Result<BookmarkItem, String> {
    let existing = {
        let db = state
            .db
            .lock()
            .map_err(|_| "DB lock poisoned".to_string())?;
        db.get_item(&id)?
            .ok_or_else(|| "未找到该收藏条目".to_string())?
    };
    let extracted_skill =
        extract_or_build_skill_md(&existing.title, &existing.platform, &pattern_id, &analysis_md);

    let updated = {
        let db = state
            .db
            .lock()
            .map_err(|_| "DB lock poisoned".to_string())?;
        db.save_analysis(&id, &pattern_id, &analysis_md, extracted_skill.as_deref())?
    };

    let vault_dir = {
        let cfg = state
            .config
            .lock()
            .map_err(|_| "Config lock poisoned".to_string())?;
        PathBuf::from(&cfg.vault_dir)
    };
    let _ = sync_item_to_vault(&vault_dir, &updated);
    Ok(updated)
}

#[tauri::command]
async fn test_ai_config(
    base_url: String,
    api_key: String,
    model: String,
) -> Result<ConnectionTestResult, String> {
    test_connection(&base_url, &api_key, &model).await
}

#[tauri::command]
async fn run_ai_analysis_for_item(
    state: State<'_, AppState>,
    id: String,
    pattern_id: String,
) -> Result<BookmarkItem, String> {
    let (cfg, item) = {
        let cfg = state
            .config
            .lock()
            .map_err(|_| "Config lock poisoned".to_string())?
            .clone();
        let db = state
            .db
            .lock()
            .map_err(|_| "DB lock poisoned".to_string())?;
        let item = db
            .get_item(&id)?
            .ok_or_else(|| "未找到该收藏条目".to_string())?;
        (cfg, item)
    };

    let res = run_byok_analysis(
        &cfg,
        &pattern_id,
        &item.platform,
        &item.title,
        &item.author,
        &item.url,
        &item.raw_content,
    )
    .await?;

    let updated = {
        let db = state
            .db
            .lock()
            .map_err(|_| "DB lock poisoned".to_string())?;
        db.save_analysis(&id, &pattern_id, &res.analysis_md, res.skill_md.as_deref())?
    };
    let _ = sync_item_to_vault(&PathBuf::from(&cfg.vault_dir), &updated);
    Ok(updated)
}

#[tauri::command]
fn seed_demo_items(state: State<'_, AppState>) -> Result<Vec<BookmarkItem>, String> {
    let items = {
        let db = state
            .db
            .lock()
            .map_err(|_| "DB lock poisoned".to_string())?;
        db.seed_demo_items()?
    };
    let vault_dir = {
        let cfg = state
            .config
            .lock()
            .map_err(|_| "Config lock poisoned".to_string())?;
        PathBuf::from(&cfg.vault_dir)
    };
    for item in &items {
        let _ = sync_item_to_vault(&vault_dir, item);
    }
    Ok(items)
}

#[tauri::command]
fn clear_demo_items(state: State<'_, AppState>) -> Result<usize, String> {
    let db = state
        .db
        .lock()
        .map_err(|_| "DB lock poisoned".to_string())?;
    db.clear_demo_items()
}

#[tauri::command]
fn open_vault_folder(state: State<'_, AppState>, sub: Option<String>) -> Result<String, String> {
    let vault_dir = {
        let cfg = state
            .config
            .lock()
            .map_err(|_| "Config lock poisoned".to_string())?;
        PathBuf::from(&cfg.vault_dir)
    };
    let target = match sub.as_deref() {
        Some("skills") => vault_dir.join("skills"),
        Some("notes") => vault_dir.join("notes"),
        _ => vault_dir,
    };
    std::fs::create_dir_all(&target).map_err(|e| format!("无法创建目录：{e}"))?;

    #[cfg(target_os = "macos")]
    let _ = Command::new("open").arg(&target).spawn();
    #[cfg(target_os = "windows")]
    let _ = Command::new("explorer").arg(&target).spawn();
    #[cfg(all(unix, not(target_os = "macos")))]
    let _ = Command::new("xdg-open").arg(&target).spawn();

    Ok(target.to_string_lossy().to_string())
}

/// Headless smoke verification invoked when `FAVBRAIN_SMOKE=1` is set.
pub fn run_smoke_check() -> Result<(), String> {
    let tmp_dir = std::env::temp_dir().join(format!("favbrain_smoke_{}", Uuid::new_v4()));
    let vault_dir = tmp_dir.join("vault");
    std::fs::create_dir_all(&tmp_dir).map_err(|e| format!("smoke mkdir failed: {e}"))?;

    let mut cfg = DesktopConfig::default();
    cfg.vault_dir = vault_dir.to_string_lossy().to_string();
    save_config(&tmp_dir, &cfg)?;
    let loaded = load_config(&tmp_dir);
    if loaded.ai_mode != "free_bridge" || loaded.onboarding_completed {
        return Err("smoke config round-trip mismatch".to_string());
    }

    let db = Database::open(&tmp_dir.join("desktop.sqlite3"))?;
    let initial_stats = db.stats()?;
    if initial_stats.total != 0 {
        return Err(format!(
            "smoke expected 0 mock items on clean init, got {}",
            initial_stats.total
        ));
    }

    let created = db.create_item(
        CreateItemInput {
            platform: "douyin".to_string(),
            title: "Smoke Test Douyin Video".to_string(),
            author: "tester".to_string(),
            url: "https://v.douyin.com/smoke123/".to_string(),
            raw_content: "测试口播内容".to_string(),
            tags: vec!["smoke".to_string()],
        },
        false,
    )?;
    let prompt = build_bridge_prompt(
        "viral_teardown",
        &created.platform,
        &created.title,
        &created.author,
        &created.url,
        &created.raw_content,
    );
    if !prompt.contains("爆款拆解") {
        return Err("smoke prompt missing expected pattern header".to_string());
    }
    let detected = detect_clipboard_link("看这个 https://v.douyin.com/smoke123/ 复制打开抖音");
    if detected.as_ref().map(|d| d.platform.as_str()) != Some("douyin") {
        return Err("smoke clipboard regex failed".to_string());
    }
    let note_path = sync_item_to_vault(&vault_dir, &created)?;
    if !note_path.exists() {
        return Err("smoke vault markdown export failed".to_string());
    }

    let _ = std::fs::remove_dir_all(&tmp_dir);
    println!("FAVBRAIN_SMOKE=OK (0-mock DB, config, clipboard regex, prompt, vault markdown verified)");
    Ok(())
}

pub fn run() {
    if std::env::var("FAVBRAIN_SMOKE").as_deref() == Ok("1") {
        if let Err(err) = run_smoke_check() {
            eprintln!("FAVBRAIN_SMOKE=FAIL: {err}");
            std::process::exit(1);
        }
        return;
    }

    let data_dir = default_data_dir();
    let cfg = load_config(&data_dir);
    let db = Database::open(&data_dir.join("desktop.sqlite3"))
        .expect("Failed to open FavBrain desktop SQLite database");
    let clipboard_enabled = Arc::new(AtomicBool::new(cfg.clipboard_watch_enabled));

    let state = AppState {
        data_dir,
        db: Mutex::new(db),
        config: Mutex::new(cfg),
        clipboard_enabled: clipboard_enabled.clone(),
    };

    tauri::Builder::default()
        .manage(state)
        .setup(move |app| {
            // Native system tray menu (Show/Hide, Quit)
            let toggle_item =
                MenuItem::with_id(app, "toggle", "显示 / 隐藏 FavBrain", true, None::<&str>)?;
            let quit_item = MenuItem::with_id(app, "quit", "退出 FavBrain", true, None::<&str>)?;
            let menu = Menu::with_items(app, &[&toggle_item, &quit_item])?;

            let mut tray_builder = TrayIconBuilder::with_id("favbrain-tray")
                .menu(&menu)
                .tooltip("FavBrain — 抖音 & 小红书知识工作台")
                .on_menu_event(|app_handle, event| match event.id.as_ref() {
                    "toggle" => toggle_main_window(app_handle),
                    "quit" => app_handle.exit(0),
                    _ => {}
                })
                .on_tray_icon_event(|tray, event| {
                    if let TrayIconEvent::Click {
                        button: MouseButton::Left,
                        button_state: MouseButtonState::Up,
                        ..
                    } = event
                    {
                        toggle_main_window(tray.app_handle());
                    }
                });

            if let Some(icon) = app.default_window_icon() {
                tray_builder = tray_builder.icon(icon.clone());
            }
            let _ = tray_builder.build(app);

            // Lightweight 1.5s clipboard watcher (only emits when enabled & content changes)
            let app_handle = app.handle().clone();
            let watch_flag = clipboard_enabled.clone();
            std::thread::spawn(move || {
                let mut last_seen = String::new();
                loop {
                    std::thread::sleep(Duration::from_millis(1500));
                    if !watch_flag.load(Ordering::Relaxed) {
                        continue;
                    }
                    let Ok(mut cb) = arboard::Clipboard::new() else {
                        continue;
                    };
                    let Ok(text) = cb.get_text() else {
                        continue;
                    };
                    let trimmed = text.trim().to_string();
                    if trimmed.is_empty() || trimmed == last_seen {
                        continue;
                    }
                    last_seen = trimmed.clone();
                    if let Some(detected) = detect_clipboard_link(&trimmed) {
                        let _ = app_handle.emit("clipboard-link-detected", detected);
                    }
                }
            });

            Ok(())
        })
        .invoke_handler(tauri::generate_handler![
            get_bootstrap,
            save_desktop_config,
            refresh_tools_check,
            list_items,
            get_stats,
            create_item,
            import_items_json,
            sync_douyin_cli,
            toggle_item_read,
            delete_item,
            build_prompt_for_item,
            copy_text_to_clipboard,
            save_pasted_analysis,
            test_ai_config,
            run_ai_analysis_for_item,
            seed_demo_items,
            clear_demo_items,
            open_vault_folder
        ])
        .run(tauri::generate_context!())
        .expect("error while running FavBrain desktop application");
}

fn toggle_main_window(app_handle: &tauri::AppHandle) {
    if let Some(win) = app_handle.get_webview_window("main") {
        let visible = win.is_visible().unwrap_or(true);
        if visible {
            let _ = win.hide();
        } else {
            let _ = win.show();
            let _ = win.set_focus();
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use tempfile::TempDir;

    #[test]
    fn test_clean_db_has_zero_mock_items_and_fts_search() {
        let tmp = TempDir::new().unwrap();
        let db = Database::open(&tmp.path().join("desktop.sqlite3")).unwrap();
        let stats = db.stats().unwrap();
        assert_eq!(stats.total, 0, "Fresh DB must have 0 mock items");

        let item = db
            .create_item(
                CreateItemInput {
                    platform: "xiaohongshu".to_string(),
                    title: "小红书防踩坑指南：如何识别软广".to_string(),
                    author: "林同学".to_string(),
                    url: "https://www.xiaohongshu.com/explore/abc123".to_string(),
                    raw_content: "正文包含实战复盘与反常识拆解".to_string(),
                    tags: vec!["审暗广".to_string()],
                },
                false,
            )
            .unwrap();
        assert_eq!(item.platform, "xiaohongshu");
        assert_eq!(item.status, "pending");

        let found = db
            .list_items(Some("xiaohongshu"), Some("反常识"), true)
            .unwrap();
        assert_eq!(found.len(), 1);
        assert_eq!(found[0].id, item.id);

        let toggled = db.toggle_read(&item.id).unwrap();
        assert!(toggled.is_read);
        let unread = db.list_items(None, None, true).unwrap();
        assert_eq!(unread.len(), 0);
    }

    #[test]
    fn test_demo_seed_and_clear() {
        let tmp = TempDir::new().unwrap();
        let db = Database::open(&tmp.path().join("desktop.sqlite3")).unwrap();
        let seeded = db.seed_demo_items().unwrap();
        assert_eq!(seeded.len(), 2);
        assert_eq!(db.stats().unwrap().demo_count, 2);

        let cleared = db.clear_demo_items().unwrap();
        assert_eq!(cleared, 2);
        assert_eq!(db.stats().unwrap().total, 0);
    }

    #[test]
    fn test_clipboard_link_detection_douyin_and_xhs() {
        let dy = detect_clipboard_link(
            "6.48 复制打开抖音，看看【好内容】 https://v.douyin.com/iRNBho6u/ 02/11",
        )
        .expect("should detect douyin link");
        assert_eq!(dy.platform, "douyin");
        assert_eq!(dy.url, "https://v.douyin.com/iRNBho6u/");

        let xhs = detect_clipboard_link("这篇笔记很干货 http://xhslink.com/a/K9x8y7z6，快看！")
            .expect("should detect xhslink");
        assert_eq!(xhs.platform, "xiaohongshu");
        assert_eq!(xhs.url, "http://xhslink.com/a/K9x8y7z6");

        assert!(detect_clipboard_link("普通聊天文本不含链接").is_none());
        assert!(detect_clipboard_link("https://example.com/not-supported").is_none());
    }

    #[test]
    fn test_pattern_prompt_and_skill_extraction() {
        let prompt = build_bridge_prompt(
            "fact_check",
            "xiaohongshu",
            "月入十万副业揭秘",
            "博主A",
            "https://www.xiaohongshu.com/explore/123",
            "评论区扣666领取资料",
        );
        assert!(prompt.contains("去水分审暗广"));
        assert!(prompt.contains("小红书"));
        assert!(prompt.contains("评论区扣666领取资料"));

        let extracted = extract_or_build_skill_md(
            "钩子模板",
            "douyin",
            "skill_distill",
            "摘要\n```markdown\n---\nname: hook-gen\ndescription: test\n---\n# Hook\n```",
        )
        .expect("should extract fenced SKILL.md");
        assert!(extracted.starts_with("---"));
        assert!(extracted.contains("name: hook-gen"));
    }

    #[test]
    fn test_config_persistence_and_permissions() {
        let tmp = TempDir::new().unwrap();
        let mut cfg = DesktopConfig::default();
        cfg.onboarding_completed = true;
        cfg.ai_mode = "byok".to_string();
        cfg.api_key = "sk-test-local-only".to_string();
        let saved_path = save_config(tmp.path(), &cfg).unwrap();
        let loaded = load_config(tmp.path());
        assert!(loaded.onboarding_completed);
        assert_eq!(loaded.ai_mode, "byok");
        assert_eq!(loaded.api_key, "sk-test-local-only");

        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            let mode = std::fs::metadata(&saved_path).unwrap().permissions().mode() & 0o777;
            assert_eq!(mode, 0o600, "desktop_config.json must be chmod 600");
        }
    }

    #[test]
    fn test_outbound_url_validation() {
        assert!(ai::validate_outbound_url("https://api.deepseek.com/v1").is_ok());
        assert!(ai::validate_outbound_url("http://127.0.0.1:11434/v1").is_ok());
        assert!(ai::validate_outbound_url("http://evil.example.com/v1").is_err());
        assert!(ai::validate_outbound_url("file:///etc/passwd").is_err());
    }

    #[test]
    fn test_import_json_parsing_and_vault_sync() {
        let raw = r#"{"items":[{"title":"抖音口播技巧","author":"作者甲","url":"https://www.douyin.com/video/1","content":"第一句讲结果"}]}"#;
        let drafts = parse_imported_json(raw, "douyin").unwrap();
        assert_eq!(drafts.len(), 1);
        assert_eq!(drafts[0].platform, "douyin");

        let tmp = TempDir::new().unwrap();
        let db = Database::open(&tmp.path().join("desktop.sqlite3")).unwrap();
        let item = db
            .create_item(
                CreateItemInput {
                    platform: drafts[0].platform.clone(),
                    title: drafts[0].title.clone(),
                    author: drafts[0].author.clone(),
                    url: drafts[0].url.clone(),
                    raw_content: drafts[0].raw_content.clone(),
                    tags: vec!["口播".to_string()],
                },
                false,
            )
            .unwrap();
        let updated = db
            .save_analysis(
                &item.id,
                "skill_distill",
                "## 核心洞察\n先给结论",
                Some("---\nname: test-skill\ndescription: demo\n---\n# Demo"),
            )
            .unwrap();
        let vault = tmp.path().join("Vault");
        let note_file = sync_item_to_vault(&vault, &updated).unwrap();
        assert!(note_file.exists());
        assert!(vault.join("skills").exists());
    }
}
