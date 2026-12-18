// FavBrain Tauri v2 Native Desktop Frontend (Vanilla ESM, Zero Heavy Framework)
const invoke = (cmd, args = {}) => window.__TAURI__.core.invoke(cmd, args);
const listen = (event, cb) => window.__TAURI__.event.listen(event, cb);

const state = {
  version: "0.3.0",
  config: null,
  presets: [],
  patterns: [],
  tools: null,
  stats: null,
  agentPrompt: "",
  items: [],
  filterPlatform: "all",
  searchQuery: "",
  unreadOnly: false,
  selectedItem: null,
  selectedPattern: "viral_teardown",
  detectedClipboard: null,
};

const $ = (id) => document.getElementById(id);

let toastTimer = null;
function showToast(msg, ms = 2600) {
  const el = $("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.add("hidden"), ms);
}

function escapeHtml(str) {
  return String(str || "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
}

function renderSimpleMarkdown(md) {
  const raw = String(md || "").trim();
  if (!raw) {
    return `<p class="muted">尚未拆解。点击上方「📋 一键复制给豆包/Kimi」或「⚡ AI 一键自动拆解」开始。</p>`;
  }
  const lines = raw.split(/\r?\n/);
  let html = "";
  let inList = false;
  for (const line of lines) {
    const t = line.trim();
    if (!t) {
      if (inList) {
        html += "</ul>";
        inList = false;
      }
      continue;
    }
    if (t.startsWith("### ")) {
      if (inList) { html += "</ul>"; inList = false; }
      html += `<h3>${escapeHtml(t.slice(4))}</h3>`;
    } else if (t.startsWith("## ")) {
      if (inList) { html += "</ul>"; inList = false; }
      html += `<h2>${escapeHtml(t.slice(3))}</h2>`;
    } else if (t.startsWith("# ")) {
      if (inList) { html += "</ul>"; inList = false; }
      html += `<h2>${escapeHtml(t.slice(2))}</h2>`;
    } else if (t.startsWith("- ") || t.startsWith("* ")) {
      if (!inList) { html += "<ul>"; inList = true; }
      html += `<li>${escapeHtml(t.slice(2))}</li>`;
    } else {
      if (inList) { html += "</ul>"; inList = false; }
      html += `<p>${escapeHtml(t)}</p>`;
    }
  }
  if (inList) html += "</ul>";
  return html;
}

function platformLabel(p) {
  return p === "xiaohongshu" ? "小红书" : "抖音";
}

function platformBadgeClass(p) {
  return p === "xiaohongshu" ? "badge badge-xhs" : "badge badge-douyin";
}

function statusLabel(s) {
  if (s === "skilled") return "已成 Skill";
  if (s === "analyzed") return "已拆解";
  return "待拆解";
}

async function bootstrap() {
  const data = await invoke("get_bootstrap");
  state.version = data.version;
  state.config = data.config;
  state.presets = data.presets;
  state.patterns = data.patterns;
  state.tools = data.tools;
  state.stats = data.stats;
  state.agentPrompt = data.agent_prompt;

  renderPresets("ob-preset-row", (preset) => {
    $("ob-api-base").value = preset.base_url;
    $("ob-api-model").value = preset.default_model;
    state.config.ai_preset = preset.id;
  });
  renderPresets("set-preset-row", (preset) => {
    $("set-api-base").value = preset.base_url;
    $("set-api-model").value = preset.default_model;
    state.config.ai_preset = preset.id;
  });

  syncToolStatusUI();

  // First launch with empty library -> show 3-step onboarding (0 mock data!)
  if (!state.config.onboarding_completed && state.stats.total === 0) {
    openOnboarding();
  } else {
    showWorkbench();
    await reloadItems();
  }

  // Listen to native clipboard detection events from Rust backend
  await listen("clipboard-link-detected", (event) => {
    const detected = event.payload;
    if (!detected || !detected.url) return;
    state.detectedClipboard = detected;
    const badge = $("cb-platform-badge");
    badge.className = platformBadgeClass(detected.platform);
    badge.textContent = platformLabel(detected.platform);
    $("cb-preview").textContent = `${detected.suggested_title} (${detected.url})`;
    $("clipboard-banner").classList.remove("hidden");
  });
}

function renderPresets(containerId, onSelect) {
  const box = $(containerId);
  box.innerHTML = "";
  for (const preset of state.presets) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `preset-chip ${state.config.ai_preset === preset.id ? "active" : ""}`;
    btn.textContent = preset.label;
    btn.title = preset.hint;
    btn.addEventListener("click", () => {
      box.querySelectorAll(".preset-chip").forEach((c) => c.classList.remove("active"));
      btn.classList.add("active");
      onSelect(preset);
    });
    box.appendChild(btn);
  }
}

function syncToolStatusUI() {
  if (!state.tools) return;
  const dy = state.tools.douyin_cli;
  const xhs = state.tools.xhs_mcp;

  const dyBadge = $("ob-douyin-status");
  dyBadge.textContent = dy.installed ? "● 已安装（可一键拉取）" : "○ 未检测到";
  dyBadge.className = `status-dot ${dy.installed ? "ok" : "warn"}`;
  $("ob-douyin-hint").textContent = dy.installed
    ? `已检测到：${dy.path}。进入工作台可直接点击「🔄 拉取抖音」导入收藏。`
    : dy.install_hint;

  const xhsBadge = $("ob-xhs-status");
  xhsBadge.textContent = xhs.installed ? "● 已检测到 xiaohongshu-mcp" : "○ 0 爬虫安全模式";
  xhsBadge.className = `status-dot ${xhs.installed ? "ok" : "warn"}`;
  $("ob-xhs-hint").textContent = xhs.installed
    ? `已检测到：${xhs.path}（同时严守 0 爬虫不偷 Cookie 红线，支持粘贴链接与正文）。`
    : xhs.install_hint;

  // Toggle Douyin sync buttons in workbench
  $("sync-douyin-btn").classList.toggle("hidden", !dy.installed);
  $("empty-sync-douyin-btn").classList.toggle("hidden", !dy.installed);
}

/* ==================== Onboarding ==================== */
function openOnboarding() {
  $("workbench-view").classList.add("hidden");
  $("onboarding-view").classList.remove("hidden");

  const cfg = state.config;
  document.querySelectorAll('input[name="ob-ai-mode"]').forEach((r) => {
    r.checked = r.value === cfg.ai_mode;
  });
  updateObModeCards(cfg.ai_mode);
  $("ob-api-base").value = cfg.api_base_url;
  $("ob-api-model").value = cfg.api_model;
  $("ob-api-key").value = cfg.api_key;
  $("ob-vault-dir").value = cfg.vault_dir;
  $("ob-cb-watch").checked = cfg.clipboard_watch_enabled;
  $("ob-agent-vault-preview").textContent = cfg.vault_dir;
  $("ob-agent-prompt-preview").textContent = state.agentPrompt;

  goObStep(1);
}

function updateObModeCards(mode) {
  document.querySelectorAll(".mode-card").forEach((card) => {
    card.classList.toggle("selected", card.dataset.mode === mode);
  });
  $("ob-byok-box").classList.toggle("hidden", mode !== "byok");
  $("ob-agent-box").classList.toggle("hidden", mode !== "agent_host");
}

function goObStep(stepNum) {
  [1, 2, 3].forEach((n) => {
    $(`ob-step-${n}`).classList.toggle("hidden", n !== stepNum);
  });
  document.querySelectorAll(".step-pill").forEach((pill) => {
    pill.classList.toggle("active", Number(pill.dataset.step) === stepNum);
  });
}

async function completeOnboarding(skipped = false) {
  const selectedMode =
    document.querySelector('input[name="ob-ai-mode"]:checked')?.value || "free_bridge";
  const updated = {
    ...state.config,
    onboarding_completed: true,
    ai_mode: skipped ? state.config.ai_mode : selectedMode,
    api_base_url: $("ob-api-base").value.trim() || state.config.api_base_url,
    api_model: $("ob-api-model").value.trim() || state.config.api_model,
    api_key: $("ob-api-key").value.trim(),
    vault_dir: $("ob-vault-dir").value.trim() || state.config.vault_dir,
    clipboard_watch_enabled: $("ob-cb-watch").checked,
  };
  state.config = await invoke("save_desktop_config", { newConfig: updated });
  showWorkbench();
  await reloadItems();
}

/* ==================== Workbench ==================== */
function showWorkbench() {
  $("onboarding-view").classList.add("hidden");
  $("workbench-view").classList.remove("hidden");
  $("cb-watch-toggle").checked = !!state.config.clipboard_watch_enabled;
}

async function reloadItems() {
  const [items, stats] = await Promise.all([
    invoke("list_items", {
      platform: state.filterPlatform === "all" ? null : state.filterPlatform,
      query: state.searchQuery.trim() || null,
      unreadOnly: state.unreadOnly,
    }),
    invoke("get_stats"),
  ]);
  state.items = items;
  state.stats = stats;

  $("topbar-stats").textContent = `${stats.total} 条收藏 · ${stats.unread_count} 未读 · ${stats.skilled_count} Skill`;
  $("demo-banner").classList.toggle("hidden", stats.demo_count === 0);

  const grid = $("cards-grid");
  const empty = $("empty-state");

  if (stats.total === 0) {
    grid.innerHTML = "";
    empty.classList.remove("hidden");
    return;
  }

  empty.classList.add("hidden");
  if (items.length === 0) {
    grid.innerHTML = `<div class="muted" style="grid-column:1/-1;text-align:center;padding:40px 0;">当前筛选条件下没有匹配的收藏。</div>`;
    return;
  }

  grid.innerHTML = "";
  for (const item of items) {
    const card = document.createElement("article");
    card.className = `item-card ${item.is_read ? "is-read" : ""}`;
    const tagsHtml = (item.tags || [])
      .slice(0, 3)
      .map((t) => `<span class="tag-pill">#${escapeHtml(t)}</span>`)
      .join("");
    card.innerHTML = `
      <div class="card-top">
        <div class="card-badges">
          <span class="${platformBadgeClass(item.platform)}">${platformLabel(item.platform)}</span>
          <span class="status-badge ${item.status}">${statusLabel(item.status)}</span>
        </div>
        <button class="read-chip" data-toggle-read="${item.id}">${item.is_read ? "已读" : "未读"}</button>
      </div>
      <h4 class="card-title">${escapeHtml(item.title)}</h4>
      <p class="card-excerpt">${escapeHtml(item.analysis_md || item.raw_content || item.url || "暂无正文摘要")}</p>
      <div class="card-footer">
        <div class="card-tags">${tagsHtml || `<span>${escapeHtml(item.author || "未知作者")}</span>`}</div>
        <span>${escapeHtml(item.author || "")}</span>
      </div>
    `;
    card.addEventListener("click", (ev) => {
      if (ev.target.closest("[data-toggle-read]")) return;
      openDetailModal(item);
    });
    card.querySelector("[data-toggle-read]").addEventListener("click", async (ev) => {
      ev.stopPropagation();
      await invoke("toggle_item_read", { id: item.id });
      await reloadItems();
    });
    grid.appendChild(card);
  }
}

/* ==================== Detail Modal ==================== */
function openDetailModal(item) {
  state.selectedItem = item;
  state.selectedPattern = item.pattern_used || "viral_teardown";
  renderDetailModal();
  switchDetailTab("analysis");
  $("paste-back-box").classList.add("hidden");
  $("detail-modal").classList.remove("hidden");
}

function renderDetailModal() {
  const item = state.selectedItem;
  if (!item) return;

  const pBadge = $("detail-platform-badge");
  pBadge.className = platformBadgeClass(item.platform);
  pBadge.textContent = platformLabel(item.platform);

  const sBadge = $("detail-status-badge");
  sBadge.className = `status-badge ${item.status}`;
  sBadge.textContent = statusLabel(item.status);

  $("detail-author").textContent = item.author || "未知作者";
  $("detail-title").textContent = item.title;
  $("detail-toggle-read").textContent = item.is_read ? "标为未读" : "标记已读";
  $("detail-url").textContent = item.url || "（无链接）";
  $("detail-raw-content").textContent = item.raw_content || "（无正文）";
  $("detail-analysis-view").innerHTML = renderSimpleMarkdown(item.analysis_md);

  // Pattern pills
  const bar = $("detail-pattern-bar");
  bar.innerHTML = "";
  for (const pat of state.patterns) {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `pattern-pill ${state.selectedPattern === pat.id ? "active" : ""}`;
    btn.textContent = pat.name;
    btn.title = pat.description;
    btn.addEventListener("click", () => {
      state.selectedPattern = pat.id;
      bar.querySelectorAll(".pattern-pill").forEach((el) => el.classList.remove("active"));
      btn.classList.add("active");
    });
    bar.appendChild(btn);
  }

  // Skill tab
  const hasSkill = Boolean(item.skill_md && item.skill_md.trim());
  $("detail-skill-empty").classList.toggle("hidden", hasSkill);
  $("detail-skill-code").classList.toggle("hidden", !hasSkill);
  $("detail-skill-code").textContent = hasSkill ? item.skill_md : "";
}

function switchDetailTab(tabName) {
  document.querySelectorAll("[data-detail-tab]").forEach((b) => {
    b.classList.toggle("active", b.dataset.detailTab === tabName);
  });
  $("detail-tab-analysis").classList.toggle("hidden", tabName !== "analysis");
  $("detail-tab-skill").classList.toggle("hidden", tabName !== "skill");
}

/* ==================== Settings Modal ==================== */
function openSettingsModal() {
  const cfg = state.config;
  $("set-ai-mode").value = cfg.ai_mode;
  $("set-api-base").value = cfg.api_base_url;
  $("set-api-model").value = cfg.api_model;
  $("set-api-key").value = cfg.api_key;
  $("set-vault-dir").value = cfg.vault_dir;
  $("set-test-ai-msg").textContent = "";
  $("set-byok-section").classList.toggle("hidden", cfg.ai_mode !== "byok");
  $("settings-modal").classList.remove("hidden");
}

/* ==================== Event Bindings ==================== */
function bindEvents() {
  // Close modals
  document.querySelectorAll("[data-close]").forEach((el) => {
    el.addEventListener("click", () => $(el.dataset.close).classList.add("hidden"));
  });

  // Onboarding events
  document.querySelectorAll('input[name="ob-ai-mode"]').forEach((radio) => {
    radio.addEventListener("change", () => updateObModeCards(radio.value));
  });
  $("ob-skip-btn").addEventListener("click", () => completeOnboarding(true));
  $("ob-next-1").addEventListener("click", () => goObStep(2));
  $("ob-prev-2").addEventListener("click", () => goObStep(1));
  $("ob-next-2").addEventListener("click", () => goObStep(3));
  $("ob-prev-3").addEventListener("click", () => goObStep(2));
  $("ob-finish-btn").addEventListener("click", () => completeOnboarding(false));

  $("ob-recheck-tools").addEventListener("click", async () => {
    state.tools = await invoke("refresh_tools_check");
    syncToolStatusUI();
    showToast("已刷新本机工具状态");
  });

  $("ob-copy-agent-prompt").addEventListener("click", async () => {
    await invoke("copy_text_to_clipboard", { text: state.agentPrompt });
    showToast("已复制 Agent 接入指令到剪贴板");
  });

  $("ob-test-ai-btn").addEventListener("click", () =>
    runConnectionTest("ob-api-base", "ob-api-key", "ob-api-model", "ob-test-ai-msg", "ob-test-ai-btn")
  );
  $("set-test-ai-btn").addEventListener("click", () =>
    runConnectionTest("set-api-base", "set-api-key", "set-api-model", "set-test-ai-msg", "set-test-ai-btn")
  );

  // Clipboard banner actions
  $("cb-save-btn").addEventListener("click", async () => {
    const d = state.detectedClipboard;
    if (!d) return;
    await invoke("create_item", {
      input: {
        platform: d.platform,
        title: d.suggested_title,
        author: "",
        url: d.url,
        raw_content: d.raw_text,
        tags: ["剪贴板入夹"],
      },
    });
    $("clipboard-banner").classList.add("hidden");
    state.detectedClipboard = null;
    showToast("已一键存入收藏夹 ✓");
    await reloadItems();
  });
  $("cb-dismiss-btn").addEventListener("click", () => {
    $("clipboard-banner").classList.add("hidden");
    state.detectedClipboard = null;
  });

  // Topbar filters
  document.querySelectorAll(".filter-pills .pill").forEach((pill) => {
    pill.addEventListener("click", async () => {
      document.querySelectorAll(".filter-pills .pill").forEach((p) => p.classList.remove("active"));
      pill.classList.add("active");
      state.filterPlatform = pill.dataset.platform;
      await reloadItems();
    });
  });

  let searchDebounce = null;
  $("search-input").addEventListener("input", (e) => {
    state.searchQuery = e.target.value;
    clearTimeout(searchDebounce);
    searchDebounce = setTimeout(reloadItems, 180);
  });

  $("unread-toggle").addEventListener("click", async () => {
    state.unreadOnly = !state.unreadOnly;
    $("unread-toggle").classList.toggle("active", state.unreadOnly);
    await reloadItems();
  });

  $("cb-watch-toggle").addEventListener("change", async (e) => {
    const enabled = e.target.checked;
    state.config = await invoke("save_desktop_config", {
      newConfig: { ...state.config, clipboard_watch_enabled: enabled },
    });
    showToast(enabled ? "已开启剪贴板感知条" : "已关闭剪贴板监听");
  });

  // Sync Douyin via local CLI
  const handleSyncDouyin = async () => {
    showToast("正在调用本机 douyin-open-cli 拉取收藏…");
    try {
      const count = await invoke("sync_douyin_cli");
      showToast(`已成功导入 ${count} 条抖音收藏 ✓`);
      await reloadItems();
    } catch (err) {
      showToast(String(err), 5000);
    }
  };
  $("sync-douyin-btn").addEventListener("click", handleSyncDouyin);
  $("empty-sync-douyin-btn").addEventListener("click", handleSyncDouyin);

  // Add item modal
  const openAddModal = () => {
    $("add-url").value = "";
    $("add-title").value = "";
    $("add-author").value = "";
    $("add-content").value = "";
    $("add-tags").value = "";
    $("import-json-text").value = "";
    $("add-modal").classList.remove("hidden");
  };
  $("add-item-btn").addEventListener("click", openAddModal);
  $("empty-add-btn").addEventListener("click", openAddModal);

  document.querySelectorAll("[data-add-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const tab = btn.dataset.addTab;
      document.querySelectorAll("[data-add-tab]").forEach((b) => b.classList.toggle("active", b === btn));
      $("add-tab-manual").classList.toggle("hidden", tab !== "manual");
      $("add-tab-json").classList.toggle("hidden", tab !== "json");
    });
  });

  $("add-url").addEventListener("input", (e) => {
    const v = e.target.value.toLowerCase();
    if (v.includes("xiaohongshu.com") || v.includes("xhslink.com")) {
      $("add-platform").value = "xiaohongshu";
    } else if (v.includes("douyin.com") || v.includes("iesdouyin.com")) {
      $("add-platform").value = "douyin";
    }
  });

  $("save-new-item-btn").addEventListener("click", async () => {
    const title = $("add-title").value.trim();
    const url = $("add-url").value.trim();
    const rawContent = $("add-content").value.trim();
    if (!title && !url && !rawContent) {
      showToast("请至少填写标题、链接或正文之一");
      return;
    }
    const tags = $("add-tags")
      .value.split(/[,，]/)
      .map((s) => s.trim())
      .filter(Boolean);
    await invoke("create_item", {
      input: {
        platform: $("add-platform").value,
        title,
        author: $("add-author").value.trim(),
        url,
        raw_content: rawContent,
        tags,
      },
    });
    $("add-modal").classList.add("hidden");
    showToast("已保存收藏并同步至 Vault ✓");
    await reloadItems();
  });

  $("import-json-file").addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    $("import-json-text").value = await file.text();
  });

  $("run-import-json-btn").addEventListener("click", async () => {
    const jsonStr = $("import-json-text").value.trim();
    if (!jsonStr) {
      showToast("请先粘贴 JSON 或选择文件");
      return;
    }
    try {
      const count = await invoke("import_items_json", {
        jsonStr,
        defaultPlatform: $("import-default-platform").value,
      });
      $("add-modal").classList.add("hidden");
      showToast(`已成功导入 ${count} 条收藏 ✓`);
      await reloadItems();
    } catch (err) {
      showToast(String(err), 4500);
    }
  });

  // Demo seed & clear
  $("seed-demo-btn").addEventListener("click", async () => {
    await invoke("seed_demo_items");
    showToast("已载入 2 条体验示例（随时可一键清空）");
    await reloadItems();
  });
  $("clear-demo-btn").addEventListener("click", async () => {
    await invoke("clear_demo_items");
    showToast("已清空示例数据");
    await reloadItems();
  });

  // Detail modal tabs & actions
  document.querySelectorAll("[data-detail-tab]").forEach((btn) => {
    btn.addEventListener("click", () => switchDetailTab(btn.dataset.detailTab));
  });

  $("detail-toggle-read").addEventListener("click", async () => {
    if (!state.selectedItem) return;
    state.selectedItem = await invoke("toggle_item_read", { id: state.selectedItem.id });
    renderDetailModal();
    await reloadItems();
  });

  $("detail-delete-btn").addEventListener("click", async () => {
    if (!state.selectedItem) return;
    await invoke("delete_item", { id: state.selectedItem.id });
    $("detail-modal").classList.add("hidden");
    state.selectedItem = null;
    showToast("已删除该收藏");
    await reloadItems();
  });

  $("btn-copy-bridge").addEventListener("click", async () => {
    if (!state.selectedItem) return;
    const prompt = await invoke("build_prompt_for_item", {
      id: state.selectedItem.id,
      patternId: state.selectedPattern,
    });
    await invoke("copy_text_to_clipboard", { text: prompt });
    showToast("已复制给豆包/Kimi！粘贴生成后点「💾 粘贴写回结果」即可");
  });

  $("btn-open-paste").addEventListener("click", () => {
    $("paste-back-textarea").value = "";
    $("paste-back-box").classList.remove("hidden");
    $("paste-back-textarea").focus();
  });
  $("btn-cancel-paste").addEventListener("click", () => {
    $("paste-back-box").classList.add("hidden");
  });
  $("btn-save-paste").addEventListener("click", async () => {
    if (!state.selectedItem) return;
    const md = $("paste-back-textarea").value.trim();
    if (!md) {
      showToast("请先粘贴 AI 输出内容");
      return;
    }
    state.selectedItem = await invoke("save_pasted_analysis", {
      id: state.selectedItem.id,
      patternId: state.selectedPattern,
      analysisMd: md,
    });
    $("paste-back-box").classList.add("hidden");
    renderDetailModal();
    await reloadItems();
    showToast("已写回 SQLite 并同步到本地 Vault Markdown ✓");
  });

  $("btn-run-ai").addEventListener("click", async () => {
    if (!state.selectedItem) return;
    const cfg = state.config;
    if (!cfg.api_key && cfg.api_base_url.startsWith("https://")) {
      showToast("尚未配置 BYOK API Key，已为你打开设置（或使用免费的「一键复制给豆包」）", 4000);
      openSettingsModal();
      return;
    }
    const btn = $("btn-run-ai");
    btn.disabled = true;
    btn.textContent = "⏳ AI 拆解中…";
    try {
      state.selectedItem = await invoke("run_ai_analysis_for_item", {
        id: state.selectedItem.id,
        patternId: state.selectedPattern,
      });
      renderDetailModal();
      await reloadItems();
      showToast("AI 拆解完成并已同步本地 Vault ✓");
    } catch (err) {
      showToast(String(err), 5000);
    } finally {
      btn.disabled = false;
      btn.textContent = "⚡ AI 一键自动拆解";
    }
  });

  $("btn-copy-skill").addEventListener("click", async () => {
    if (!state.selectedItem?.skill_md) {
      showToast("当前条目尚未生成 SKILL.md");
      return;
    }
    await invoke("copy_text_to_clipboard", { text: state.selectedItem.skill_md });
    showToast("已复制 SKILL.md ✓");
  });

  $("btn-open-skills-dir").addEventListener("click", async () => {
    const dir = await invoke("open_vault_folder", { sub: "skills" });
    showToast(`已打开：${dir}`);
  });

  // Settings modal
  $("settings-btn").addEventListener("click", openSettingsModal);
  $("set-ai-mode").addEventListener("change", (e) => {
    $("set-byok-section").classList.toggle("hidden", e.target.value !== "byok");
  });
  $("set-open-vault-btn").addEventListener("click", async () => {
    const dir = await invoke("open_vault_folder", { sub: null });
    showToast(`已打开：${dir}`);
  });
  $("set-rerun-ob-btn").addEventListener("click", () => {
    $("settings-modal").classList.add("hidden");
    openOnboarding();
  });
  $("save-settings-btn").addEventListener("click", async () => {
    const updated = {
      ...state.config,
      ai_mode: $("set-ai-mode").value,
      api_base_url: $("set-api-base").value.trim() || state.config.api_base_url,
      api_model: $("set-api-model").value.trim() || state.config.api_model,
      api_key: $("set-api-key").value.trim(),
      vault_dir: $("set-vault-dir").value.trim() || state.config.vault_dir,
    };
    state.config = await invoke("save_desktop_config", { newConfig: updated });
    $("settings-modal").classList.add("hidden");
    showToast("设置已保存（Key 已按 chmod 600 本地加密权限存放）");
  });
}

async function runConnectionTest(baseId, keyId, modelId, msgId, btnId) {
  const btn = $(btnId);
  const msg = $(msgId);
  btn.disabled = true;
  msg.textContent = "正在测试连通性…";
  try {
    const res = await invoke("test_ai_config", {
      baseUrl: $(baseId).value.trim(),
      apiKey: $(keyId).value.trim(),
      model: $(modelId).value.trim(),
    });
    msg.textContent = res.ok ? `✅ ${res.message}` : `❌ ${res.message}`;
  } catch (err) {
    msg.textContent = `❌ ${String(err)}`;
  } finally {
    btn.disabled = false;
  }
}

window.addEventListener("DOMContentLoaded", () => {
  bindEvents();
  bootstrap().catch((err) => {
    console.error("Bootstrap error:", err);
    showToast(`初始化失败：${err}`, 6000);
  });
});
