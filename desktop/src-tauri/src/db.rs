use chrono::Utc;
use rusqlite::{params, Connection};
use serde::{Deserialize, Serialize};
use std::fs;
use std::path::{Path, PathBuf};
use uuid::Uuid;

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct BookmarkItem {
    pub id: String,
    pub platform: String, // "douyin" | "xiaohongshu"
    pub title: String,
    pub author: String,
    pub url: String,
    pub raw_content: String,
    pub tags: Vec<String>,
    pub status: String, // "pending" | "analyzed" | "skilled"
    pub is_read: bool,
    pub is_demo: bool,
    pub pattern_used: String,
    pub analysis_md: String,
    pub skill_md: String,
    pub created_at: String,
    pub updated_at: String,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct CreateItemInput {
    pub platform: String,
    pub title: String,
    pub author: String,
    pub url: String,
    pub raw_content: String,
    pub tags: Vec<String>,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct LibraryStats {
    pub total: usize,
    pub douyin_count: usize,
    pub xhs_count: usize,
    pub unread_count: usize,
    pub skilled_count: usize,
    pub demo_count: usize,
}

pub struct Database {
    conn: Connection,
}

impl Database {
    pub fn open(db_path: &Path) -> Result<Self, String> {
        if let Some(parent) = db_path.parent() {
            fs::create_dir_all(parent).map_err(|e| format!("Failed to create DB dir: {e}"))?;
        }
        let conn = Connection::open(db_path).map_err(|e| format!("Failed to open SQLite: {e}"))?;
        conn.execute_batch(
            "PRAGMA journal_mode = WAL;
             PRAGMA synchronous = NORMAL;
             PRAGMA foreign_keys = ON;

             CREATE TABLE IF NOT EXISTS items (
                 id TEXT PRIMARY KEY,
                 platform TEXT NOT NULL,
                 title TEXT NOT NULL,
                 author TEXT NOT NULL DEFAULT '',
                 url TEXT NOT NULL DEFAULT '',
                 raw_content TEXT NOT NULL DEFAULT '',
                 tags_json TEXT NOT NULL DEFAULT '[]',
                 status TEXT NOT NULL DEFAULT 'pending',
                 is_read INTEGER NOT NULL DEFAULT 0,
                 is_demo INTEGER NOT NULL DEFAULT 0,
                 pattern_used TEXT NOT NULL DEFAULT '',
                 analysis_md TEXT NOT NULL DEFAULT '',
                 skill_md TEXT NOT NULL DEFAULT '',
                 created_at TEXT NOT NULL,
                 updated_at TEXT NOT NULL
             );

             CREATE VIRTUAL TABLE IF NOT EXISTS items_fts USING fts5(
                 item_id UNINDEXED,
                 title,
                 author,
                 raw_content,
                 analysis_md,
                 tags_text
             );

             CREATE TRIGGER IF NOT EXISTS items_ai AFTER INSERT ON items BEGIN
                 INSERT INTO items_fts(item_id, title, author, raw_content, analysis_md, tags_text)
                 VALUES (new.id, new.title, new.author, new.raw_content, new.analysis_md, new.tags_json);
             END;

             CREATE TRIGGER IF NOT EXISTS items_ad AFTER DELETE ON items BEGIN
                 DELETE FROM items_fts WHERE item_id = old.id;
             END;

             CREATE TRIGGER IF NOT EXISTS items_au AFTER UPDATE ON items BEGIN
                 DELETE FROM items_fts WHERE item_id = old.id;
                 INSERT INTO items_fts(item_id, title, author, raw_content, analysis_md, tags_text)
                 VALUES (new.id, new.title, new.author, new.raw_content, new.analysis_md, new.tags_json);
             END;",
        )
        .map_err(|e| format!("Failed to initialize schema: {e}"))?;

        Ok(Self { conn })
    }

    pub fn stats(&self) -> Result<LibraryStats, String> {
        let mut stmt = self
            .conn
            .prepare(
                "SELECT
                    COUNT(*),
                    COALESCE(SUM(CASE WHEN platform = 'douyin' THEN 1 ELSE 0 END), 0),
                    COALESCE(SUM(CASE WHEN platform = 'xiaohongshu' THEN 1 ELSE 0 END), 0),
                    COALESCE(SUM(CASE WHEN is_read = 0 THEN 1 ELSE 0 END), 0),
                    COALESCE(SUM(CASE WHEN status = 'skilled' THEN 1 ELSE 0 END), 0),
                    COALESCE(SUM(CASE WHEN is_demo = 1 THEN 1 ELSE 0 END), 0)
                 FROM items",
            )
            .map_err(|e| format!("Failed to query stats: {e}"))?;

        stmt.query_row([], |row| {
            Ok(LibraryStats {
                total: row.get::<_, i64>(0)? as usize,
                douyin_count: row.get::<_, i64>(1)? as usize,
                xhs_count: row.get::<_, i64>(2)? as usize,
                unread_count: row.get::<_, i64>(3)? as usize,
                skilled_count: row.get::<_, i64>(4)? as usize,
                demo_count: row.get::<_, i64>(5)? as usize,
            })
        })
        .map_err(|e| format!("Failed to read stats: {e}"))
    }

    pub fn create_item(&self, input: CreateItemInput, is_demo: bool) -> Result<BookmarkItem, String> {
        let platform = normalize_platform(&input.platform, &input.url);
        let title = if input.title.trim().is_empty() {
            if !input.raw_content.trim().is_empty() {
                input.raw_content.trim().chars().take(48).collect()
            } else if !input.url.trim().is_empty() {
                input.url.trim().to_string()
            } else {
                "未命名收藏".to_string()
            }
        } else {
            input.title.trim().to_string()
        };

        let id = Uuid::new_v4().to_string();
        let now = Utc::now().to_rfc3339();
        let tags: Vec<String> = input
            .tags
            .into_iter()
            .map(|t| t.trim().to_string())
            .filter(|t| !t.is_empty())
            .collect();
        let tags_json = serde_json::to_string(&tags).unwrap_or_else(|_| "[]".to_string());

        self.conn
            .execute(
                "INSERT INTO items
                 (id, platform, title, author, url, raw_content, tags_json, status, is_read, is_demo, pattern_used, analysis_md, skill_md, created_at, updated_at)
                 VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, 'pending', 0, ?8, '', '', '', ?9, ?9)",
                params![
                    id,
                    platform,
                    title,
                    input.author.trim(),
                    input.url.trim(),
                    input.raw_content.trim(),
                    tags_json,
                    if is_demo { 1 } else { 0 },
                    now
                ],
            )
            .map_err(|e| format!("Failed to insert item: {e}"))?;

        self.get_item(&id)?
            .ok_or_else(|| "Item inserted but could not be loaded".to_string())
    }

    pub fn list_items(
        &self,
        platform_filter: Option<&str>,
        query: Option<&str>,
        unread_only: bool,
    ) -> Result<Vec<BookmarkItem>, String> {
        let plat = platform_filter
            .map(str::trim)
            .filter(|s| !s.is_empty() && *s != "all");
        let q = query.map(str::trim).filter(|s| !s.is_empty());

        let mut sql = String::from(
            "SELECT id, platform, title, author, url, raw_content, tags_json, status, is_read, is_demo, pattern_used, analysis_md, skill_md, created_at, updated_at
             FROM items WHERE 1=1",
        );
        let mut bind_values: Vec<String> = Vec::new();

        if let Some(p) = plat {
            sql.push_str(" AND platform = ?");
            bind_values.push(p.to_string());
        }
        if unread_only {
            sql.push_str(" AND is_read = 0");
        }
        if let Some(kw) = q {
            // Hybrid FTS5 + LIKE match so both English tokens and Chinese substrings always work.
            let like_pat = format!("%{kw}%");
            let fts_query = sanitize_fts_query(kw);
            if !fts_query.is_empty() {
                sql.push_str(
                    " AND (id IN (SELECT item_id FROM items_fts WHERE items_fts MATCH ?)
                           OR title LIKE ? OR author LIKE ? OR raw_content LIKE ? OR analysis_md LIKE ? OR tags_json LIKE ?)",
                );
                bind_values.push(fts_query);
                bind_values.push(like_pat.clone());
                bind_values.push(like_pat.clone());
                bind_values.push(like_pat.clone());
                bind_values.push(like_pat.clone());
                bind_values.push(like_pat);
            } else {
                sql.push_str(
                    " AND (title LIKE ? OR author LIKE ? OR raw_content LIKE ? OR analysis_md LIKE ? OR tags_json LIKE ?)",
                );
                bind_values.push(like_pat.clone());
                bind_values.push(like_pat.clone());
                bind_values.push(like_pat.clone());
                bind_values.push(like_pat.clone());
                bind_values.push(like_pat);
            }
        }

        sql.push_str(" ORDER BY updated_at DESC, created_at DESC LIMIT 300");

        let mut stmt = self
            .conn
            .prepare(&sql)
            .map_err(|e| format!("Failed to prepare list query: {e}"))?;
        let params_refs: Vec<&dyn rusqlite::ToSql> =
            bind_values.iter().map(|s| s as &dyn rusqlite::ToSql).collect();

        let rows = stmt
            .query_map(params_refs.as_slice(), row_to_item)
            .map_err(|e| format!("Failed to execute list query: {e}"))?;

        let mut items = Vec::new();
        for row in rows {
            items.push(row.map_err(|e| format!("Failed to decode item row: {e}"))?);
        }
        Ok(items)
    }

    pub fn get_item(&self, id: &str) -> Result<Option<BookmarkItem>, String> {
        let mut stmt = self
            .conn
            .prepare(
                "SELECT id, platform, title, author, url, raw_content, tags_json, status, is_read, is_demo, pattern_used, analysis_md, skill_md, created_at, updated_at
                 FROM items WHERE id = ?1",
            )
            .map_err(|e| format!("Failed to prepare get_item: {e}"))?;

        let mut rows = stmt
            .query_map(params![id], row_to_item)
            .map_err(|e| format!("Failed to query item: {e}"))?;

        match rows.next() {
            Some(Ok(item)) => Ok(Some(item)),
            Some(Err(e)) => Err(format!("Failed to decode item: {e}")),
            None => Ok(None),
        }
    }

    pub fn toggle_read(&self, id: &str) -> Result<BookmarkItem, String> {
        let now = Utc::now().to_rfc3339();
        let changed = self
            .conn
            .execute(
                "UPDATE items SET is_read = CASE WHEN is_read = 0 THEN 1 ELSE 0 END, updated_at = ?2 WHERE id = ?1",
                params![id, now],
            )
            .map_err(|e| format!("Failed to toggle read: {e}"))?;
        if changed == 0 {
            return Err("未找到该收藏条目".to_string());
        }
        self.get_item(id)?
            .ok_or_else(|| "未找到该收藏条目".to_string())
    }

    pub fn delete_item(&self, id: &str) -> Result<(), String> {
        self.conn
            .execute("DELETE FROM items WHERE id = ?1", params![id])
            .map_err(|e| format!("Failed to delete item: {e}"))?;
        Ok(())
    }

    pub fn save_analysis(
        &self,
        id: &str,
        pattern_id: &str,
        analysis_md: &str,
        skill_md: Option<&str>,
    ) -> Result<BookmarkItem, String> {
        let now = Utc::now().to_rfc3339();
        let existing = self
            .get_item(id)?
            .ok_or_else(|| "未找到该收藏条目".to_string())?;
        let final_skill = match skill_md {
            Some(s) if !s.trim().is_empty() => s.trim().to_string(),
            _ => existing.skill_md,
        };
        let status = if !final_skill.trim().is_empty() {
            "skilled"
        } else if !analysis_md.trim().is_empty() {
            "analyzed"
        } else {
            "pending"
        };

        self.conn
            .execute(
                "UPDATE items
                 SET pattern_used = ?2, analysis_md = ?3, skill_md = ?4, status = ?5, updated_at = ?6
                 WHERE id = ?1",
                params![id, pattern_id, analysis_md.trim(), final_skill, status, now],
            )
            .map_err(|e| format!("Failed to save analysis: {e}"))?;

        self.get_item(id)?
            .ok_or_else(|| "保存后未能读取条目".to_string())
    }

    /// Explicitly triggered by user clicking "想先看效果？点此体验 2 条示例".
    /// Never called automatically on startup!
    pub fn seed_demo_items(&self) -> Result<Vec<BookmarkItem>, String> {
        let existing_demo: i64 = self
            .conn
            .query_row("SELECT COUNT(*) FROM items WHERE is_demo = 1", [], |r| r.get(0))
            .unwrap_or(0);
        if existing_demo > 0 {
            return self.list_items(None, None, false);
        }

        let item1 = self.create_item(
            CreateItemInput {
                platform: "douyin".to_string(),
                title: "【示例】30秒短视频前3秒留人钩子：为什么“反常识痛点+结果前置”完播翻倍".to_string(),
                author: "示例创作者 · 抖音".to_string(),
                url: "https://www.douyin.com/video/example-hook-demo".to_string(),
                raw_content: "很多人拍口播前3秒喜欢说“大家好今天聊聊…”，80%的人直接划走。实测把结果和反常识痛点放在第一句，比如“你收藏了300条干货却从没看过，不是懒，是缺一个3步转化动作”，5秒完播率从22%涨到49%。".to_string(),
                tags: vec!["示例".to_string(), "口播钩子".to_string(), "短视频".to_string()],
            },
            true,
        )?;
        let item1 = self.save_analysis(
            &item1.id,
            "viral_teardown",
            "## 一句话核心价值\n用「反常识痛点 + 场景共鸣」替代寒暄开场，直接拉升前 5 秒留存。\n\n## 开头 3 秒钩子机制\n- 否定常见归因（“不是你懒”）降低观众防御心理\n- 给出具体数字锚点（300 条收藏 / 3 步动作）建立可信预期\n\n## 可直接套用的复用模板\n「你 [高频痛点行为]，其实不是因为 [常见借口]，而是少了 [具体可量化动作]。」",
            Some("---\nname: douyin-3s-hook-rewriter\ndescription: 把口播草稿的前 3 秒改写成「反常识痛点 + 结果前置」高完播开场。\n---\n\n# 抖音前 3 秒钩子改写器\n\n## 触发场景\n写短视频口播开头、觉得第一句太平淡时触发。\n\n## 执行步骤\n1. 删掉所有“大家好/今天分享/其实我觉得”等寒暄词。\n2. 用「你[高频痛点]，不是因为[常见归因]，而是少了[具体动作]」产出 3 个备选开场。\n3. 控制每条开场在 18–26 个汉字以内（3 秒内能念完）。\n"),
        )?;

        let item2 = self.create_item(
            CreateItemInput {
                platform: "xiaohongshu".to_string(),
                title: "【示例】独立开发副业避坑：先验证 10 个真实付费意愿再写第一行代码".to_string(),
                author: "示例笔记 · 小红书".to_string(),
                url: "https://www.xiaohongshu.com/explore/example-indie-demo".to_string(),
                raw_content: "做独立产品最贵的成本不是写代码，而是闭门造车3个月上线后发现没人需要。我的最小验证法：先用1张原型图去评论区找20个同类痛点用户私聊，看有没有至少3个人愿意留联系方式或付9.9元早鸟预约。评论区顺便卖课的慎入！".to_string(),
                tags: vec!["示例".to_string(), "独立开发".to_string(), "MVP验证".to_string()],
            },
            true,
        )?;
        let item2 = self.save_analysis(
            &item2.id,
            "fact_check",
            "## 可信度结论（高）\n方法论符合精益创业基本常识，无明显夸大收入截图或焦虑贩卖。\n\n## 暗广 / 软广 / 引流信号审计\n- 未发现强导流私域卖课话术；属于实操复盘型笔记。\n\n## 真正值得留下的干货\n1. 用「1 张原型图 + 20 次痛点访谈」替代盲目开发。\n2. 以「真实预约/付费承诺」而非「点赞夸奖」作为立项门槛。",
            None,
        )?;

        Ok(vec![item1, item2])
    }

    pub fn clear_demo_items(&self) -> Result<usize, String> {
        self.conn
            .execute("DELETE FROM items WHERE is_demo = 1", [])
            .map_err(|e| format!("Failed to clear demo items: {e}"))
    }
}

pub fn sync_item_to_vault(vault_dir: &Path, item: &BookmarkItem) -> Result<PathBuf, String> {
    let notes_dir = vault_dir.join("notes");
    fs::create_dir_all(&notes_dir).map_err(|e| format!("Failed to create notes dir: {e}"))?;

    let short_id: String = item.id.chars().take(8).collect();
    let slug = sanitize_filename(&item.title);
    let note_path = notes_dir.join(format!("{slug}-{short_id}.md"));

    let tags_yaml = if item.tags.is_empty() {
        "[]".to_string()
    } else {
        format!(
            "[{}]",
            item.tags
                .iter()
                .map(|t| format!("\"{}\"", t.replace('"', "")))
                .collect::<Vec<_>>()
                .join(", ")
        )
    };

    let mut md = format!(
        "---\nid: {id}\nplatform: {platform}\ntitle: \"{title}\"\nauthor: \"{author}\"\nurl: \"{url}\"\ntags: {tags}\nstatus: {status}\nupdated_at: {updated_at}\n---\n\n\
# {title}\n\n\
- 平台：{platform}\n\
- 作者：{author}\n\
- 链接：{url}\n\n\
## 原文内容\n\n{raw}\n",
        id = item.id,
        platform = item.platform,
        title = item.title.replace('"', "'"),
        author = item.author.replace('"', "'"),
        url = item.url,
        tags = tags_yaml,
        status = item.status,
        updated_at = item.updated_at,
        raw = item.raw_content
    );

    if !item.analysis_md.trim().is_empty() {
        md.push_str("\n## 结构化拆解\n\n");
        md.push_str(item.analysis_md.trim());
        md.push('\n');
    }

    fs::write(&note_path, md).map_err(|e| format!("Failed to write note markdown: {e}"))?;

    if !item.skill_md.trim().is_empty() {
        let skill_dir = vault_dir.join("skills").join(format!("{slug}-{short_id}"));
        fs::create_dir_all(&skill_dir).map_err(|e| format!("Failed to create skill dir: {e}"))?;
        let skill_path = skill_dir.join("SKILL.md");
        fs::write(&skill_path, item.skill_md.trim())
            .map_err(|e| format!("Failed to write SKILL.md: {e}"))?;
    }

    Ok(note_path)
}

fn normalize_platform(platform: &str, url: &str) -> String {
    let p = platform.trim().to_ascii_lowercase();
    if p == "xiaohongshu" || p == "xhs" || p == "小红书" {
        return "xiaohongshu".to_string();
    }
    if p == "douyin" || p == "dy" || p == "抖音" {
        return "douyin".to_string();
    }
    let u = url.to_ascii_lowercase();
    if u.contains("xiaohongshu.com") || u.contains("xhslink.com") {
        "xiaohongshu".to_string()
    } else {
        "douyin".to_string()
    }
}

fn sanitize_fts_query(raw: &str) -> String {
    let cleaned: String = raw
        .chars()
        .map(|c| {
            if c.is_alphanumeric() || ('\u{4e00}'..='\u{9fff}').contains(&c) {
                c
            } else {
                ' '
            }
        })
        .collect();
    let terms: Vec<String> = cleaned
        .split_whitespace()
        .filter(|s| !s.is_empty())
        .map(|s| format!("\"{s}\"*"))
        .collect();
    terms.join(" ")
}

fn sanitize_filename(input: &str) -> String {
    let mut out = String::new();
    for ch in input.chars() {
        if ch.is_alphanumeric() || ('\u{4e00}'..='\u{9fff}').contains(&ch) {
            out.push(ch);
        } else if ch == ' ' || ch == '-' || ch == '_' {
            if !out.ends_with('-') && !out.is_empty() {
                out.push('-');
            }
        }
        if out.chars().count() >= 36 {
            break;
        }
    }
    let trimmed = out.trim_matches('-').to_string();
    if trimmed.is_empty() {
        "favbrain-note".to_string()
    } else {
        trimmed
    }
}

fn row_to_item(row: &rusqlite::Row<'_>) -> rusqlite::Result<BookmarkItem> {
    let tags_raw: String = row.get(6)?;
    let tags: Vec<String> = serde_json::from_str(&tags_raw).unwrap_or_default();
    Ok(BookmarkItem {
        id: row.get(0)?,
        platform: row.get(1)?,
        title: row.get(2)?,
        author: row.get(3)?,
        url: row.get(4)?,
        raw_content: row.get(5)?,
        tags,
        status: row.get(7)?,
        is_read: row.get::<_, i64>(8)? != 0,
        is_demo: row.get::<_, i64>(9)? != 0,
        pattern_used: row.get(10)?,
        analysis_md: row.get(11)?,
        skill_md: row.get(12)?,
        created_at: row.get(13)?,
        updated_at: row.get(14)?,
    })
}
