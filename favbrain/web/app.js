// FavBrain Local Web Workbench UI (zero external dependencies, bilingual i18n, XSS-safe rendering)

const LANG_STORAGE_KEY = "favbrain_lang";

const I18N = {
  en: {
    "page.title": "FavBrain — Local AI-Native Bookmark-to-Skill Workbench",
    "topbar.addPlaceholder": "Paste article, video, or GitHub URL...",
    "topbar.patternTitle": "Select Pattern",
    "topbar.queueBtn": "+ Queue",
    "topbar.queueTitle": "Fast-capture into queue (no blocking)",
    "topbar.addBtn": "+ Add",
    "topbar.searchPlaceholder": "Search stashes & skills...",
    "topbar.unread": "Unread",
    "topbar.skillOnly": "⚡ Skill",
    "topbar.queuePillTitle": "Queue state summary",
    "topbar.processBtn": "Process Queue",
    "topbar.processBtnCount": "Process Queue ({n})",
    "topbar.processTitle": "Run AI pipeline on queued items",
    "topbar.retryBtn": "Retry Failed",
    "topbar.retryBtnCount": "Retry Failed ({n})",
    "topbar.retryTitle": "Retry failed and partial items in queue",
    "queue.queued": "{n} queued",
    "queue.processing": "{n} processing",
    "queue.partial": "{n} partial",
    "queue.failed": "{n} failed",
    "status.ready": "Ready",
    "status.processing": "Processing",
    "status.partial": "Partial",
    "status.failed": "Failed",
    "status.queued": "Queued",
    "topbar.themeTitle": "Toggle light/dark theme",
    "topbar.quitBtn": "Quit",
    "topbar.quitTitle": "Stop local FavBrain desktop server",
    "topbar.langToggle": "中文",
    "topbar.langTitle": "切换为简体中文",
    "topbar.statsPill": "{total} stashes · {unread} unread · {skills} skills",
    "platform.all": "All",
    "platform.xiaohongshu": "Xiaohongshu",
    "platform.douyin": "Douyin",
    "platform.bilibili": "Bilibili",
    "platform.podcast": "Podcast",
    "platform.github": "GitHub",
    "platform.web": "Web",
    "platform.x": "X",
    "view.folders": "📁 Folders",
    "view.items": "🃏 All Items",
    "view.skills": "⚡ Skills Library",
    "folders.title": "Folders",
    "folders.newBtn": "+ New Folder",
    "folders.statsItems": "{n} items",
    "folders.statsUnread": "· {n} unread",
    "folders.statsSkills": "· ⚡ {n} skills",
    "pagination.prev": "← Prev",
    "pagination.next": "Next →",
    "pagination.info": "Page {page} of {totalPages} ({total} total)",
    "filter.folderPrefix": "Filtered by folder:",
    "filter.clear": "Clear",
    "items.emptyTitle": "No stashes match this filter",
    "items.emptyHtml": "Paste a URL above, import bookmarks via CLI, or run <code>favbrain init --demo</code>.",
    "card.unreadDot": "Unread",
    "card.structured": "Structured",
    "card.pending": "Pending",
    "card.factChecked": "Fact-Checked",
    "card.skill": "⚡ Skill",
    "card.markRead": "Mark Read",
    "card.readDone": "Read ✓",
    "skills.title": "Agent Skills Library (SKILL.md)",
    "skills.compat": "Compatible with Cursor · Claude Code · Codex · OpenClaw",
    "skills.emptyTitle": "No skills distilled yet",
    "skills.emptyHtml": "Open any stashed item and click <strong>⚡ Distill Skill</strong> to generate a reusable <code>SKILL.md</code>.",
    "skills.copyBtn": "Copy SKILL.md",
    "skills.inspectBtn": "Inspect",
    "modal.folderLabel": "Folder:",
    "modal.markRead": "Mark Read",
    "modal.markUnread": "Mark Unread",
    "modal.runAiBtn": "Run Pattern",
    "modal.lastError": "Last Error:",
    "modal.distillBtn": "⚡ Distill Skill",
    "modal.openOriginal": "Open Original ↗",
    "modal.tabStructured": "📄 Structured",
    "modal.tabFactCheck": "🔍 Fact-Check",
    "modal.tabDeconstruct": "🔥 Structure",
    "modal.tabSkill": "⚡ Skill (SKILL.md)",
    "modal.folderLocked": "🔒 Folder Locked",
    "modal.skillReady": "⚡ Skill Ready",
    "modal.notGenerated": 'Not generated yet. Click <strong>Run AI</strong> above.',
    "modal.archivedTranscript": "Archived Transcript",
    "modal.capturedText": "Captured Source Text",
    "modal.noSkillTitle": "No SKILL.md distilled for this stash yet",
    "modal.noSkillHint": "Click <strong>⚡ Distill Skill</strong> in the toolbar above to synthesize a standalone agent skill.",
    "modal.copyModalSkill": "📋 1-Click Copy SKILL.md",
    "folderModal.title": "New Folder",
    "folderModal.iconLabel": "Icon",
    "folderModal.nameLabel": "Folder Name",
    "folderModal.namePlaceholder": "e.g. Prompt Engineering",
    "folderModal.cancel": "Cancel",
    "folderModal.create": "Create Folder",
    "toast.addedProcessed": "Added and processed URL!",
    "toast.addedProcessedPattern": "Added and processed ({pattern})!",
    "toast.enterUrl": "Enter a URL first.",
    "toast.queuedUrl": "Queued URL ({pattern})!",
    "toast.alreadyProcessing": "Item is already processing (not re-queued).",
    "toast.error": "Error: {msg}",
    "toast.processedBatch": "Processed {n} queued item(s).",
    "toast.processedPartial": "Queue: {s} ready, {p} partial, {f} failed.",
    "toast.copiedSlug": "Copied {slug}/SKILL.md to clipboard",
    "toast.copiedSkill": "Copied SKILL.md to clipboard!",
    "toast.folderUpdated": "Folder updated & locked.",
    "toast.runningAi": "Running pattern '{pattern}'...",
    "toast.aiComplete": "Pattern '{pattern}' complete!",
    "toast.distilling": "Distilling SKILL.md...",
    "toast.distilled": "SKILL.md distilled & exported!",
    "toast.createdFolder": 'Created folder "{name}"',
    "toast.shuttingDown": "FavBrain server stopped. You can close this tab.",
    "route.standard": "STANDARD",
    "route.podcast_long": "LONG PODCAST",
    "route.repo": "REPO",
  },
  zh: {
    "page.title": "FavBrain — 本地 AI 收藏夹整理与技能蒸馏工作台",
    "topbar.addPlaceholder": "粘贴小红书、抖音或 GitHub 链接...",
    "topbar.patternTitle": "选择拆解 Pattern",
    "topbar.queueBtn": "+ 秒收入队",
    "topbar.queueTitle": "毫秒级秒收入队（不阻塞等待解析）",
    "topbar.addBtn": "+ 添加",
    "topbar.searchPlaceholder": "全文检索收藏与技能...",
    "topbar.unread": "仅看未读",
    "topbar.skillOnly": "⚡ 仅看技能",
    "topbar.queuePillTitle": "队列状态汇总",
    "topbar.processBtn": "处理队列",
    "topbar.processBtnCount": "处理队列 ({n})",
    "topbar.processTitle": "串行处理队列中的待加工条目",
    "topbar.retryBtn": "重试失败",
    "topbar.retryBtnCount": "重试失败 ({n})",
    "topbar.retryTitle": "重试队列中失败或部分完成的条目",
    "queue.queued": "{n} 待加工",
    "queue.processing": "{n} 处理中",
    "queue.partial": "{n} 部分完成",
    "queue.failed": "{n} 失败",
    "status.ready": "已就绪",
    "status.processing": "处理中",
    "status.partial": "部分完成",
    "status.failed": "失败",
    "status.queued": "排队中",
    "topbar.themeTitle": "切换浅色/深色主题",
    "topbar.quitBtn": "退出服务",
    "topbar.quitTitle": "安全关闭本地 FavBrain 服务",
    "topbar.langToggle": "EN",
    "topbar.langTitle": "Switch to English",
    "topbar.statsPill": "{total} 条收藏 · {unread} 未读 · {skills} 个技能",
    "platform.all": "全部",
    "platform.xiaohongshu": "小红书",
    "platform.douyin": "抖音",
    "platform.bilibili": "B站",
    "platform.podcast": "播客",
    "platform.github": "GitHub",
    "platform.web": "网页",
    "platform.x": "X",
    "view.folders": "📁 文件夹",
    "view.items": "🃏 全部收藏",
    "view.skills": "⚡ 技能库",
    "folders.title": "文件夹",
    "folders.newBtn": "+ 新建文件夹",
    "folders.statsItems": "{n} 条收藏",
    "folders.statsUnread": "· {n} 未读",
    "folders.statsSkills": "· ⚡ {n} 个技能",
    "pagination.prev": "← 上一页",
    "pagination.next": "下一页 →",
    "pagination.info": "第 {page} / {totalPages} 页（共 {total} 条）",
    "filter.folderPrefix": "当前文件夹筛选：",
    "filter.clear": "清除",
    "items.emptyTitle": "暂无符合当前筛选条件的收藏",
    "items.emptyHtml": "可在顶部粘贴链接、通过 CLI 离线导入，或运行 <code>favbrain init --demo --lang zh</code> 体验示例。",
    "card.unreadDot": "未读",
    "card.structured": "已结构化",
    "card.pending": "待处理",
    "card.factChecked": "已核查真伪",
    "card.skill": "⚡ 已蒸馏 Skill",
    "card.markRead": "标记已读",
    "card.readDone": "已读 ✓",
    "skills.title": "Agent 技能库（SKILL.md）",
    "skills.compat": "兼容 Cursor · Claude Code · Codex · OpenClaw",
    "skills.emptyTitle": "暂未蒸馏任何技能",
    "skills.emptyHtml": "点开任意收藏卡片并点击 <strong>⚡ 蒸馏 Skill</strong>，即可生成可复用的 <code>SKILL.md</code>。",
    "skills.copyBtn": "复制 SKILL.md",
    "skills.inspectBtn": "查看详情",
    "modal.folderLabel": "所属文件夹：",
    "modal.markRead": "标记已读",
    "modal.markUnread": "标为未读",
    "modal.runAiBtn": "按 Pattern 运行",
    "modal.lastError": "最近报错：",
    "modal.distillBtn": "⚡ 蒸馏 Skill",
    "modal.openOriginal": "打开原文 ↗",
    "modal.tabStructured": "📄 原文结构",
    "modal.tabFactCheck": "🔍 真伪核查",
    "modal.tabDeconstruct": "🔥 爆款/内容拆解",
    "modal.tabSkill": "⚡ 蒸馏技能 (SKILL.md)",
    "modal.folderLocked": "🔒 分类已锁定",
    "modal.skillReady": "⚡ 已蒸馏 Skill",
    "modal.notGenerated": "尚未生成结构化结果，请点击上方 <strong>运行 AI</strong>。",
    "modal.archivedTranscript": "归档转写稿",
    "modal.capturedText": "已采集原文",
    "modal.noSkillTitle": "该收藏尚未蒸馏 SKILL.md",
    "modal.noSkillHint": "点击上方工具栏 <strong>⚡ 蒸馏 Skill</strong>，即可合成独立可复用的 Agent 技能。",
    "modal.copyModalSkill": "📋 一键复制 SKILL.md",
    "folderModal.title": "新建文件夹",
    "folderModal.iconLabel": "图标",
    "folderModal.nameLabel": "文件夹名称",
    "folderModal.namePlaceholder": "例如：提示词工程",
    "folderModal.cancel": "取消",
    "folderModal.create": "创建文件夹",
    "toast.addedProcessed": "已添加并完成 AI 处理！",
    "toast.addedProcessedPattern": "已添加并完成拆解（{pattern}）！",
    "toast.enterUrl": "请先输入链接。",
    "toast.queuedUrl": "已秒收入队（{pattern}）！",
    "toast.alreadyProcessing": "条目正在处理中（未重复入队）。",
    "toast.error": "出错：{msg}",
    "toast.processedBatch": "已完成 {n} 条队列收藏。",
    "toast.processedPartial": "队列处理完成：就绪 {s}、部分 {p}、失败 {f}。",
    "toast.copiedSlug": "已复制 {slug}/SKILL.md 到剪贴板",
    "toast.copiedSkill": "已复制 SKILL.md 到剪贴板！",
    "toast.folderUpdated": "文件夹已更新并锁定。",
    "toast.runningAi": "正在按 '{pattern}' 拆解...",
    "toast.aiComplete": "Pattern '{pattern}' 处理完成！",
    "toast.distilling": "正在蒸馏 SKILL.md...",
    "toast.distilled": "SKILL.md 已蒸馏并导出！",
    "toast.createdFolder": "已创建文件夹“{name}”",
    "toast.shuttingDown": "FavBrain 本地服务已安全退出，可关闭此标签页。",
    "route.standard": "标准拆解",
    "route.podcast_long": "长播客精读",
    "route.repo": "工程仓库",
  },
};

const FOLDER_ZH_MAP = {
  "ai-workflows": "AI 与工作流",
  "dev-open-source": "开发与开源",
  "content-growth": "内容与增长",
  "business-product": "商业与产品",
  "research-learning": "研究与学习",
  "inbox-misc": "收件箱",
};

const PLATFORM_META = {
  xiaohongshu: { en: "Xiaohongshu", zh: "小红书", badgeClass: "badge-xhs", coverClass: "cover-xhs", coverLabel: "XIAOHONGSHU", coverLabelZh: "小红书" },
  douyin: { en: "Douyin", zh: "抖音", badgeClass: "badge-douyin", coverClass: "cover-douyin", coverLabel: "DOUYIN", coverLabelZh: "抖音" },
  bilibili: { en: "Bilibili", zh: "B站", badgeClass: "badge-bilibili", coverClass: "cover-bilibili", coverLabel: "BILIBILI", coverLabelZh: "B站" },
  xiaoyuzhou: { en: "Podcast", zh: "播客", badgeClass: "badge-podcast", coverClass: "cover-podcast", coverLabel: "PODCAST", coverLabelZh: "小宇宙播客" },
  podcast_rss: { en: "Podcast", zh: "播客", badgeClass: "badge-podcast", coverClass: "cover-podcast", coverLabel: "PODCAST RSS", coverLabelZh: "播客 RSS" },
  github: { en: "GitHub", zh: "GitHub", badgeClass: "badge-github", coverClass: "cover-github", coverLabel: "GITHUB", coverLabelZh: "GITHUB" },
  youtube: { en: "YouTube", zh: "YouTube", badgeClass: "badge-youtube", coverClass: "cover-youtube", coverLabel: "YOUTUBE", coverLabelZh: "YOUTUBE" },
  x: { en: "X", zh: "X", badgeClass: "badge-x", coverClass: "cover-x", coverLabel: "X", coverLabelZh: "X" },
  web: { en: "Web", zh: "网页", badgeClass: "badge-accent", coverClass: "", coverLabel: "WEB", coverLabelZh: "网页" },
};

function detectInitialLang() {
  const paramLang = new URLSearchParams(window.location.search).get("lang");
  if (paramLang) {
    const low = paramLang.trim().toLowerCase();
    if (low === "zh" || low === "en") return low;
  }
  try {
    const saved = localStorage.getItem(LANG_STORAGE_KEY);
    if (saved === "zh" || saved === "en") return saved;
  } catch {
    // ignore storage errors
  }
  return String(navigator.language || "").toLowerCase().startsWith("zh") ? "zh" : "en";
}

const state = {
  lang: detectInitialLang(),
  view: "items",
  platform: "all",
  folderId: null,
  folderSlug: "",
  folderName: "",
  unreadOnly: false,
  hasSkill: false,
  query: "",
  limit: 24,
  offset: 0,
  total: 0,
  hasMore: false,
  skillLimit: 24,
  skillOffset: 0,
  skillTotal: 0,
  skillHasMore: false,
  overview: { total_items: 0, unread_items: 0, pending_items: 0, total_skills: 0 },
  folders: [],
  items: [],
  skills: [],
  patterns: [],
  queueCounts: null,
  activeItem: null,
  activeTab: "structured",
};

const $ = (id) => document.getElementById(id);

function t(key, vars = {}) {
  const dict = I18N[state.lang] || I18N.en;
  let str = dict[key] ?? I18N.en[key] ?? key;
  for (const [k, v] of Object.entries(vars)) {
    str = str.replaceAll(`{${k}}`, String(v));
  }
  return str;
}

function getPlatformMeta(platform) {
  const key = String(platform || "web").toLowerCase();
  if (PLATFORM_META[key]) return PLATFORM_META[key];
  return {
    en: key,
    zh: key,
    badgeClass: "badge-accent",
    coverClass: "",
    coverLabel: key.toUpperCase(),
    coverLabelZh: key.toUpperCase(),
  };
}

function getPlatformLabel(platform) {
  const meta = getPlatformMeta(platform);
  return state.lang === "zh" ? meta.zh : meta.en;
}

function getRouteLabel(route) {
  const r = String(route || "standard").toLowerCase();
  return t(`route.${r}`) !== `route.${r}` ? t(`route.${r}`) : r.toUpperCase();
}

function getFolderDisplayName(folderSlug, folderName) {
  if (state.lang === "zh" && folderSlug && FOLDER_ZH_MAP[folderSlug]) {
    return FOLDER_ZH_MAP[folderSlug];
  }
  return folderName || "";
}

function escapeHtml(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function safeHref(url) {
  const s = String(url || "").trim();
  if (/^https?:\/\//i.test(s)) return s;
  return "#";
}

function renderInlineMarkdown(escapedLine) {
  let out = escapedLine;
  out = out.replace(/`([^`]+)`/g, "<code>$1</code>");
  out = out.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  out = out.replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');
  return out;
}

function renderSafeMarkdown(rawMd) {
  const text = String(rawMd || "").replace(/\r\n/g, "\n");
  if (!text.trim()) {
    return `<p class="muted">${t("modal.notGenerated")}</p>`;
  }
  const lines = text.split("\n");
  let html = "";
  let inCode = false;
  let inUl = false;
  let inOl = false;

  const closeLists = () => {
    if (inUl) { html += "</ul>"; inUl = false; }
    if (inOl) { html += "</ol>"; inOl = false; }
  };

  for (const rawLine of lines) {
    if (rawLine.trim().startsWith("```")) {
      closeLists();
      if (!inCode) {
        html += "<pre><code>";
        inCode = true;
      } else {
        html += "</code></pre>";
        inCode = false;
      }
      continue;
    }
    if (inCode) {
      html += escapeHtml(rawLine) + "\n";
      continue;
    }
    const line = rawLine.trim();
    if (!line) {
      closeLists();
      continue;
    }
    if (line.startsWith("### ")) {
      closeLists();
      html += `<h3>${renderInlineMarkdown(escapeHtml(line.slice(4)))}</h3>`;
    } else if (line.startsWith("## ")) {
      closeLists();
      html += `<h2>${renderInlineMarkdown(escapeHtml(line.slice(3)))}</h2>`;
    } else if (line.startsWith("# ")) {
      closeLists();
      html += `<h1>${renderInlineMarkdown(escapeHtml(line.slice(2)))}</h1>`;
    } else if (line.startsWith("> ")) {
      closeLists();
      html += `<blockquote>${renderInlineMarkdown(escapeHtml(line.slice(2)))}</blockquote>`;
    } else if (/^[-*]\s+/.test(line)) {
      if (inOl) { html += "</ol>"; inOl = false; }
      if (!inUl) { html += "<ul>"; inUl = true; }
      html += `<li>${renderInlineMarkdown(escapeHtml(line.replace(/^[-*]\s+/, "")))}</li>`;
    } else if (/^\d+\.\s+/.test(line)) {
      if (inUl) { html += "</ul>"; inUl = false; }
      if (!inOl) { html += "<ol>"; inOl = true; }
      html += `<li>${renderInlineMarkdown(escapeHtml(line.replace(/^\d+\.\s+/, "")))}</li>`;
    } else {
      closeLists();
      html += `<p>${renderInlineMarkdown(escapeHtml(line))}</p>`;
    }
  }
  closeLists();
  if (inCode) html += "</code></pre>";
  return `<div class="md-view">${html}</div>`;
}

function showToast(msg, durationMs = 2800) {
  const el = $("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => el.classList.add("hidden"), durationMs);
}

async function api(path, options = {}) {
  const resp = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await resp.json().catch(() => ({}));
  if (!resp.ok) {
    throw new Error(data.error || `HTTP ${resp.status}`);
  }
  return data;
}

function statusBadgeHtml(rawStatus) {
  const s = String(rawStatus || "queued").toLowerCase();
  if (s === "ready" || s === "processed") {
    return `<span class="badge badge-success">${escapeHtml(t("status.ready"))}</span>`;
  }
  if (s === "processing") {
    return `<span class="badge badge-accent">${escapeHtml(t("status.processing"))}</span>`;
  }
  if (s === "partial") {
    return `<span class="badge badge-warn">${escapeHtml(t("status.partial"))}</span>`;
  }
  if (s === "failed" || s === "error") {
    return `<span class="badge badge-danger">${escapeHtml(t("status.failed"))}</span>`;
  }
  return `<span class="badge">${escapeHtml(t("status.queued"))}</span>`;
}

function populatePatternSelect(selectEl, selectedName = "default") {
  if (!selectEl) return;
  selectEl.replaceChildren();
  const list = state.patterns.length
    ? state.patterns
    : [{ name: "default", title: "Default (5-Step Full Pipeline)", source: "builtin" }];
  for (const p of list) {
    const opt = document.createElement("option");
    opt.value = p.name;
    opt.textContent = p.source === "custom" ? `${p.name} (custom)` : p.name;
    opt.title = p.description || p.title || p.name;
    if (p.name === selectedName) opt.selected = true;
    selectEl.appendChild(opt);
  }
}

async function loadPatterns() {
  const data = await api("/api/patterns");
  state.patterns = data.patterns || [];
  populatePatternSelect($("add-pattern-select"), $("add-pattern-select")?.value || "default");
  if (state.activeItem) {
    populatePatternSelect($("modal-pattern-select"), state.activeItem.pattern || "default");
  } else {
    populatePatternSelect($("modal-pattern-select"), "default");
  }
}

function renderQueueControls(counts) {
  if (!counts) return;
  state.queueCounts = counts;
  const queued = Number(counts.queued || 0);
  const processing = Number(counts.processing || 0);
  const failed = Number(counts.failed || 0);
  const partial = Number(counts.partial || 0);

  const pill = $("queue-status-pill");
  if (pill) {
    if (queued > 0 || processing > 0 || failed > 0 || partial > 0) {
      const parts = [];
      if (queued > 0) parts.push(t("queue.queued", { n: queued }));
      if (processing > 0) parts.push(t("queue.processing", { n: processing }));
      if (partial > 0) parts.push(t("queue.partial", { n: partial }));
      if (failed > 0) parts.push(t("queue.failed", { n: failed }));
      pill.textContent = parts.join(" · ");
      pill.classList.remove("hidden");
    } else {
      pill.textContent = "";
      pill.classList.add("hidden");
    }
  }

  $("process-pending-btn").textContent = queued > 0
    ? t("topbar.processBtnCount", { n: queued })
    : t("topbar.processBtn");

  const retryBtn = $("retry-failed-btn");
  if (retryBtn) {
    const retryTotal = failed + partial;
    if (retryTotal > 0) {
      retryBtn.textContent = t("topbar.retryBtnCount", { n: retryTotal });
      retryBtn.classList.remove("hidden");
    } else {
      retryBtn.classList.add("hidden");
    }
  }
}

async function loadQueue() {
  const q = await api("/api/queue");
  renderQueueControls(q.counts || {});
}

function renderOverviewHeader() {
  const ov = state.overview || { total_items: 0, unread_items: 0, pending_items: 0, total_skills: 0 };
  $("stats-pill").textContent = t("topbar.statsPill", {
    total: ov.total_items || 0,
    unread: ov.unread_items || 0,
    skills: ov.total_skills || 0,
  });
  renderQueueControls(state.queueCounts || ov.queue || {
    queued: ov.pending_items || 0,
    processing: ov.processing_items || 0,
    partial: ov.partial_items || 0,
    failed: ov.failed_items || 0,
  });
}

function applyLanguage() {
  document.documentElement.setAttribute("lang", state.lang === "zh" ? "zh-CN" : "en");
  document.title = t("page.title");

  document.querySelectorAll("[data-i18n]").forEach((el) => {
    el.textContent = t(el.dataset.i18n);
  });
  document.querySelectorAll("[data-i18n-placeholder]").forEach((el) => {
    el.setAttribute("placeholder", t(el.dataset.i18nPlaceholder));
  });
  document.querySelectorAll("[data-i18n-title]").forEach((el) => {
    el.setAttribute("title", t(el.dataset.i18nTitle));
  });

  $("items-empty-desc").innerHTML = t("items.emptyHtml");
  $("skills-empty-desc").innerHTML = t("skills.emptyHtml");

  const langBtn = $("lang-toggle-btn");
  langBtn.textContent = t("topbar.langToggle");
  langBtn.setAttribute("title", t("topbar.langTitle"));

  renderOverviewHeader();
  renderFolders();
  renderItems();
  renderPagination();
  renderFilterBar();
  renderSkills();
  renderSkillPagination();
  if (!$("detail-modal").classList.contains("hidden") && state.activeItem) {
    renderDetailModal();
  }
}

async function loadOverview() {
  const ov = await api("/api/overview");
  state.overview = ov;
  state.folders = ov.folders || [];
  if (ov.queue) {
    state.queueCounts = ov.queue;
  }
  renderOverviewHeader();
  renderFolders();
}

async function loadItems() {
  const params = new URLSearchParams();
  if (state.platform && state.platform !== "all") params.set("platform", state.platform);
  if (state.folderId) params.set("folder_id", String(state.folderId));
  if (state.unreadOnly) params.set("unread", "1");
  if (state.hasSkill) params.set("has_skill", "1");
  if (state.query) params.set("q", state.query);
  params.set("limit", String(state.limit));
  params.set("offset", String(state.offset));
  const data = await api(`/api/items?${params.toString()}`);
  state.items = data.items || [];
  state.total = Number(data.total ?? state.items.length);
  state.hasMore = Boolean(data.has_more);
  renderItems();
  renderPagination();
  renderFilterBar();
}

function renderPagination() {
  const bar = $("items-pagination");
  if (!bar) return;
  if (state.total <= state.limit && state.offset === 0) {
    bar.classList.add("hidden");
    return;
  }
  bar.classList.remove("hidden");
  const currentPage = Math.floor(state.offset / state.limit) + 1;
  const totalPages = Math.max(1, Math.ceil(state.total / state.limit));
  $("page-info").textContent = t("pagination.info", { page: currentPage, totalPages, total: state.total });
  $("page-prev-btn").disabled = state.offset <= 0;
  $("page-next-btn").disabled = !state.hasMore;
}

async function loadSkills() {
  const params = new URLSearchParams();
  if (state.query) params.set("q", state.query);
  params.set("limit", String(state.skillLimit));
  params.set("offset", String(state.skillOffset));
  const data = await api(`/api/skills?${params.toString()}`);
  state.skills = data.skills || [];
  state.skillTotal = Number(data.total ?? state.skills.length);
  state.skillHasMore = Boolean(data.has_more);
  renderSkills();
  renderSkillPagination();
}

function renderSkillPagination() {
  const bar = $("skills-pagination");
  if (!bar) return;
  if (state.skillTotal <= state.skillLimit && state.skillOffset === 0) {
    bar.classList.add("hidden");
    return;
  }
  bar.classList.remove("hidden");
  const currentPage = Math.floor(state.skillOffset / state.skillLimit) + 1;
  const totalPages = Math.max(1, Math.ceil(state.skillTotal / state.skillLimit));
  $("skill-page-info").textContent = t("pagination.info", { page: currentPage, totalPages, total: state.skillTotal });
  $("skill-prev-btn").disabled = state.skillOffset <= 0;
  $("skill-next-btn").disabled = !state.skillHasMore;
}

function renderFilterBar() {
  const bar = $("active-filter-bar");
  if (!state.folderId) {
    bar.classList.add("hidden");
    return;
  }
  const displayFolder = getFolderDisplayName(state.folderSlug, state.folderName);
  bar.classList.remove("hidden");
  bar.innerHTML = `
    <span>${escapeHtml(t("filter.folderPrefix"))} <strong>${escapeHtml(displayFolder)}</strong></span>
    <button type="button" class="btn btn-ghost" id="clear-folder-filter">${escapeHtml(t("filter.clear"))}</button>
  `;
  $("clear-folder-filter").onclick = () => {
    state.folderId = null;
    state.folderSlug = "";
    state.folderName = "";
    state.offset = 0;
    loadItems();
  };
}

function renderFolders() {
  const grid = $("folder-grid");
  grid.innerHTML = state.folders.map((f) => {
    const label = getFolderDisplayName(f.slug, f.name);
    return `
      <div class="folder-card" data-folder-id="${f.id}" data-folder-slug="${escapeHtml(f.slug || "")}" data-folder-name="${escapeHtml(f.name)}">
        <div class="folder-card-head">
          <span>${escapeHtml(f.icon || "📁")}</span>
          <span>${escapeHtml(label)}</span>
        </div>
        <div class="folder-card-stats">
          <span>${escapeHtml(t("folders.statsItems", { n: f.item_count || 0 }))}</span>
          <span>${escapeHtml(t("folders.statsUnread", { n: f.unread_count || 0 }))}</span>
          <span>${escapeHtml(t("folders.statsSkills", { n: f.skill_count || 0 }))}</span>
        </div>
      </div>
    `;
  }).join("");

  grid.querySelectorAll(".folder-card").forEach((card) => {
    card.onclick = () => {
      state.folderId = Number(card.dataset.folderId);
      state.folderSlug = card.dataset.folderSlug || "";
      state.folderName = card.dataset.folderName || "";
      state.offset = 0;
      switchView("items");
      loadItems();
    };
  });
}

function renderItems() {
  const grid = $("item-grid");
  const empty = $("items-empty");
  if (!state.items.length) {
    grid.innerHTML = "";
    empty.classList.remove("hidden");
    return;
  }
  empty.classList.add("hidden");
  grid.innerHTML = state.items.map((item) => {
    const pMeta = getPlatformMeta(item.platform);
    const pLabel = getPlatformLabel(item.platform);
    const coverLabel = state.lang === "zh" ? pMeta.coverLabelZh : pMeta.coverLabel;
    const routeLabel = getRouteLabel(item.content_route || "standard");
    const folderDisplay = getFolderDisplayName(item.folder_slug, item.folder_name);
    const coverHtml = item.cover_url && /^https?:\/\//i.test(item.cover_url)
      ? `<img src="${escapeHtml(item.cover_url)}" alt="" loading="lazy" />`
      : `<span class="cover-typo">${escapeHtml(coverLabel)} · ${escapeHtml(routeLabel)}</span>`;
    return `
      <article class="item-card" data-id="${item.id}" data-platform="${escapeHtml(item.platform)}" data-has-skill="${item.has_skill ? "1" : "0"}">
        <div class="card-cover ${pMeta.coverClass}" data-open="${item.id}">${coverHtml}</div>
        <div class="card-body">
          <div class="card-top-row">
            <span class="badge ${pMeta.badgeClass}">${escapeHtml(pLabel)}</span>
            <span class="card-top-right">
              ${folderDisplay ? `<span class="badge">${escapeHtml(item.folder_icon || "📁")} ${escapeHtml(folderDisplay)}</span>` : ""}
              ${!item.is_read ? `<span class="unread-dot" title="${escapeHtml(t("card.unreadDot"))}"></span>` : ""}
            </span>
          </div>
          <h3 class="card-title" data-open="${item.id}">${escapeHtml(item.title)}</h3>
          <p class="card-summary">${escapeHtml(item.summary || item.url)}</p>
          ${(item.last_error && (item.status === "failed" || item.status === "error" || item.status === "partial"))
            ? `<p class="card-error">${escapeHtml(item.last_error)}</p>`
            : ""}
          <div class="card-footer">
            <div class="card-statuses">
              ${statusBadgeHtml(item.status)}
              ${item.pattern && item.pattern !== "default" ? `<span class="badge">🧩 ${escapeHtml(item.pattern)}</span>` : ""}
              ${item.has_fact_check ? `<span class="badge">${escapeHtml(t("card.factChecked"))}</span>` : ""}
              ${item.has_skill ? `<span class="badge badge-warn">${escapeHtml(t("card.skill"))}</span>` : ""}
            </div>
            <button type="button" class="btn btn-ghost btn-mark-read" data-read-id="${item.id}" data-is-read="${item.is_read ? "1" : "0"}">
              ${escapeHtml(item.is_read ? t("card.readDone") : t("card.markRead"))}
            </button>
          </div>
        </div>
      </article>
    `;
  }).join("");

  grid.querySelectorAll("[data-open]").forEach((el) => {
    el.onclick = () => openItemModal(Number(el.dataset.open));
  });
  grid.querySelectorAll(".btn-mark-read").forEach((btn) => {
    btn.onclick = async (e) => {
      e.stopPropagation();
      const id = Number(btn.dataset.readId);
      const nextRead = btn.dataset.isRead !== "1";
      await api(`/api/items/${id}`, { method: "PATCH", body: JSON.stringify({ is_read: nextRead }) });
      await Promise.all([loadOverview(), loadItems()]);
    };
  });
}

function renderSkills() {
  const grid = $("skill-grid");
  const empty = $("skills-empty");
  if (!state.skills.length) {
    grid.innerHTML = "";
    empty.classList.remove("hidden");
    return;
  }
  empty.classList.add("hidden");
  grid.innerHTML = state.skills.map((s) => `
    <article class="skill-card">
      <div class="card-body">
        <div class="card-top-row">
          <span class="badge badge-warn">⚡ SKILL.md</span>
          <span class="muted">${escapeHtml(s.slug)}</span>
        </div>
        <h3 class="card-title">${escapeHtml(s.name)}</h3>
        <p class="card-summary">${escapeHtml(s.description)}</p>
        <div class="muted skill-path">${escapeHtml(s.export_path || "")}</div>
        <div class="card-footer">
          <button type="button" class="btn btn-primary btn-copy-skill" data-slug="${escapeHtml(s.slug)}">${escapeHtml(t("skills.copyBtn"))}</button>
          ${s.item_id ? `<button type="button" class="btn btn-secondary btn-open-skill-item" data-item-id="${s.item_id}">${escapeHtml(t("skills.inspectBtn"))}</button>` : ""}
        </div>
      </div>
    </article>
  `).join("");

  grid.querySelectorAll(".btn-copy-skill").forEach((btn) => {
    btn.onclick = async () => {
      const skill = state.skills.find((x) => x.slug === btn.dataset.slug);
      if (!skill) return;
      await navigator.clipboard.writeText(skill.markdown);
      showToast(t("toast.copiedSlug", { slug: skill.slug }));
    };
  });
  grid.querySelectorAll(".btn-open-skill-item").forEach((btn) => {
    btn.onclick = () => openItemModal(Number(btn.dataset.itemId), "skill");
  });
}

async function openItemModal(itemId, initialTab = "structured") {
  const data = await api(`/api/items/${itemId}`);
  state.activeItem = data.item;
  state.activeTab = initialTab;
  renderDetailModal();
  $("detail-modal").classList.remove("hidden");
}

function renderDetailModal() {
  const item = state.activeItem;
  if (!item) return;

  const pMeta = getPlatformMeta(item.platform);
  const pLabel = getPlatformLabel(item.platform);
  const routeLabel = getRouteLabel(item.content_route || "standard");

  $("modal-badges").innerHTML = `
    <span class="badge ${pMeta.badgeClass}">${escapeHtml(pLabel)}</span>
    ${statusBadgeHtml(item.status)}
    <span class="badge">🧩 ${escapeHtml(item.pattern || "default")}</span>
    <span class="badge">${escapeHtml(routeLabel)}</span>
    ${item.folder_locked ? `<span class="badge badge-warn">${escapeHtml(t("modal.folderLocked"))}</span>` : ""}
    ${item.skill ? `<span class="badge badge-success">${escapeHtml(t("modal.skillReady"))}</span>` : ""}
  `;
  $("modal-title").textContent = item.title;
  $("modal-meta").textContent = [item.author, item.url].filter(Boolean).join(" · ");

  populatePatternSelect($("modal-pattern-select"), item.pattern || "default");

  const sel = $("modal-folder-select");
  sel.innerHTML = state.folders.map((f) => {
    const fLabel = getFolderDisplayName(f.slug, f.name);
    return `<option value="${f.id}" ${f.id === item.folder_id ? "selected" : ""}>${escapeHtml(f.icon || "📁")} ${escapeHtml(fLabel)}</option>`;
  }).join("");

  $("modal-read-btn").textContent = item.is_read ? t("modal.markUnread") : t("modal.markRead");
  const openUrl = $("modal-open-url");
  openUrl.href = safeHref(item.url);

  $("modal-tabs").querySelectorAll(".modal-tab").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.tab === state.activeTab);
  });

  const body = $("modal-body");
  const errBanner = item.last_error
    ? `<div class="error-banner">${escapeHtml(t("modal.lastError"))} ${escapeHtml(item.last_error)}</div>`
    : "";
  if (state.activeTab === "structured") {
    let html = errBanner + renderSafeMarkdown(item.structured_md);
    if (item.transcript_md) {
      html += `<hr /><h3>${escapeHtml(t("modal.archivedTranscript"))}</h3>${renderSafeMarkdown(item.transcript_md)}`;
    } else if (item.raw_text) {
      html += `<hr /><h3>${escapeHtml(t("modal.capturedText"))}</h3><div class="md-view"><p>${escapeHtml(item.raw_text).slice(0, 6000)}</p></div>`;
    }
    body.innerHTML = html;
  } else if (state.activeTab === "fact_check") {
    body.innerHTML = errBanner + renderSafeMarkdown(item.fact_check_md);
  } else if (state.activeTab === "deconstruct") {
    body.innerHTML = errBanner + renderSafeMarkdown(item.deconstruct_md);
  } else if (state.activeTab === "skill") {
    if (!item.skill) {
      body.innerHTML = `
        <div class="empty-state">
          <h3>${escapeHtml(t("modal.noSkillTitle"))}</h3>
          <p>${t("modal.noSkillHint")}</p>
        </div>
      `;
    } else {
      body.innerHTML = `
        <div class="skill-export-bar">
          <div>
            <strong>${escapeHtml(item.skill.slug)}/SKILL.md</strong>
            <div class="muted">${escapeHtml(item.skill.export_path || "")}</div>
          </div>
          <button type="button" class="btn btn-primary" id="copy-modal-skill-btn">${escapeHtml(t("modal.copyModalSkill"))}</button>
        </div>
        ${renderSafeMarkdown(item.skill.markdown)}
        <textarea class="skill-raw-box" readonly>${escapeHtml(item.skill.markdown)}</textarea>
      `;
      $("copy-modal-skill-btn").onclick = async () => {
        await navigator.clipboard.writeText(item.skill.markdown);
        showToast(t("toast.copiedSkill"));
      };
    }
  }
}

function switchView(viewName) {
  state.view = viewName;
  $("view-switcher").querySelectorAll(".view-btn").forEach((b) => {
    b.classList.toggle("active", b.dataset.view === viewName);
  });
  $("view-folders").classList.toggle("hidden", viewName !== "folders");
  $("view-items").classList.toggle("hidden", viewName !== "items");
  $("view-skills").classList.toggle("hidden", viewName !== "skills");
  if (viewName === "skills") loadSkills();
  if (viewName === "folders") loadOverview();
}

function initEvents() {
  // Language toggle
  $("lang-toggle-btn").onclick = () => {
    state.lang = state.lang === "zh" ? "en" : "zh";
    try {
      localStorage.setItem(LANG_STORAGE_KEY, state.lang);
    } catch {
      // ignore storage errors
    }
    const url = new URL(window.location.href);
    if (url.searchParams.has("lang")) {
      url.searchParams.set("lang", state.lang);
      window.history.replaceState({}, "", url.toString());
    }
    applyLanguage();
  };

  // Theme toggle
  const savedTheme = localStorage.getItem("favbrain-theme") || "light";
  document.documentElement.setAttribute("data-theme", savedTheme);
  $("theme-toggle-btn").textContent = savedTheme === "dark" ? "☀️" : "🌙";
  $("theme-toggle-btn").onclick = () => {
    const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    localStorage.setItem("favbrain-theme", next);
    $("theme-toggle-btn").textContent = next === "dark" ? "☀️" : "🌙";
  };

  // Add URL (immediate process) or fast-capture Queue
  $("add-url-form").onsubmit = async (e) => {
    e.preventDefault();
    const url = $("add-url-input").value.trim();
    if (!url) return;
    const pattern = $("add-pattern-select")?.value || "default";
    $("add-url-btn").disabled = true;
    $("queue-url-btn").disabled = true;
    try {
      const resp = await api("/api/items", { method: "POST", body: JSON.stringify({ url, pattern, process: true }) });
      $("add-url-input").value = "";
      if (resp.hint) {
        showToast(resp.hint, 5500);
      } else {
        showToast(t("toast.addedProcessedPattern", { pattern }));
      }
      await Promise.all([loadOverview(), loadItems(), loadSkills()]);
    } catch (err) {
      showToast(t("toast.error", { msg: err.message }));
    } finally {
      $("add-url-btn").disabled = false;
      $("queue-url-btn").disabled = false;
    }
  };

  $("queue-url-btn").onclick = async () => {
    const url = $("add-url-input").value.trim();
    if (!url) {
      showToast(t("toast.enterUrl"));
      return;
    }
    const pattern = $("add-pattern-select")?.value || "default";
    $("queue-url-btn").disabled = true;
    try {
      const resp = await api("/api/items", { method: "POST", body: JSON.stringify({ url, pattern, queue: true }) });
      if (resp?.already_processing) {
        showToast(t("toast.alreadyProcessing"));
      } else {
        $("add-url-input").value = "";
        showToast(t("toast.queuedUrl", { pattern }));
      }
      await Promise.all([loadOverview(), loadItems()]);
    } catch (err) {
      showToast(t("toast.error", { msg: err.message }));
    } finally {
      $("queue-url-btn").disabled = false;
    }
  };

  // Search debounce
  let searchTimer = null;
  $("search-input").oninput = (e) => {
    state.query = e.target.value.trim();
    state.offset = 0;
    state.skillOffset = 0;
    clearTimeout(searchTimer);
    searchTimer = setTimeout(() => {
      loadItems();
      if (state.view === "skills") loadSkills();
    }, 180);
  };

  $("toggle-unread").onchange = (e) => { state.unreadOnly = e.target.checked; state.offset = 0; loadItems(); };
  $("toggle-skill").onchange = (e) => { state.hasSkill = e.target.checked; state.offset = 0; loadItems(); };

  $("page-prev-btn").onclick = () => {
    state.offset = Math.max(0, state.offset - state.limit);
    loadItems();
  };
  $("page-next-btn").onclick = () => {
    if (state.hasMore) {
      state.offset += state.limit;
      loadItems();
    }
  };
  $("skill-prev-btn").onclick = () => {
    state.skillOffset = Math.max(0, state.skillOffset - state.skillLimit);
    loadSkills();
  };
  $("skill-next-btn").onclick = () => {
    if (state.skillHasMore) {
      state.skillOffset += state.skillLimit;
      loadSkills();
    }
  };

  async function triggerQueueProcess(retryFailed) {
    try {
      const res = await api("/api/queue/process", {
        method: "POST",
        body: JSON.stringify({ retry_failed: retryFailed }),
      });
      const msg = res.partial || res.failed
        ? t("toast.processedPartial", { s: res.succeeded, p: res.partial, f: res.failed })
        : t("toast.processedBatch", { n: res.succeeded });
      showToast(msg);
      await Promise.all([loadOverview(), loadItems(), loadSkills()]);
    } catch (err) {
      showToast(t("toast.error", { msg: err.message }));
    }
  }

  $("process-pending-btn").onclick = () => triggerQueueProcess(false);
  $("retry-failed-btn").onclick = () => triggerQueueProcess(true);

  const quitBtn = $("quit-server-btn");
  if (quitBtn) {
    quitBtn.onclick = async () => {
      quitBtn.disabled = true;
      try {
        await api("/api/shutdown", { method: "POST", body: JSON.stringify({}) });
        showToast(t("toast.shuttingDown"));
      } catch (err) {
        quitBtn.disabled = false;
        showToast(t("toast.error", { msg: err.message }));
      }
    };
  }

  $("platform-tabs").querySelectorAll(".tab-btn").forEach((btn) => {
    btn.onclick = () => {
      state.platform = btn.dataset.platform;
      state.offset = 0;
      $("platform-tabs").querySelectorAll(".tab-btn").forEach((b) => b.classList.toggle("active", b === btn));
      loadItems();
    };
  });

  $("view-switcher").querySelectorAll(".view-btn").forEach((btn) => {
    btn.onclick = () => switchView(btn.dataset.view);
  });

  // Detail modal controls
  $("modal-close-btn").onclick = () => $("detail-modal").classList.add("hidden");
  $("detail-modal").onclick = (e) => { if (e.target === $("detail-modal")) $("detail-modal").classList.add("hidden"); };

  $("modal-tabs").querySelectorAll(".modal-tab").forEach((btn) => {
    btn.onclick = () => { state.activeTab = btn.dataset.tab; renderDetailModal(); };
  });

  $("modal-folder-select").onchange = async (e) => {
    if (!state.activeItem) return;
    await api(`/api/items/${state.activeItem.id}`, {
      method: "PATCH",
      body: JSON.stringify({ folder_id: Number(e.target.value) }),
    });
    showToast(t("toast.folderUpdated"));
    await Promise.all([loadOverview(), loadItems(), openItemModal(state.activeItem.id, state.activeTab)]);
  };

  $("modal-read-btn").onclick = async () => {
    if (!state.activeItem) return;
    await api(`/api/items/${state.activeItem.id}`, {
      method: "PATCH",
      body: JSON.stringify({ is_read: !state.activeItem.is_read }),
    });
    await Promise.all([loadOverview(), loadItems(), openItemModal(state.activeItem.id, state.activeTab)]);
  };

  $("modal-process-btn").onclick = async () => {
    if (!state.activeItem) return;
    const pattern = $("modal-pattern-select")?.value || "default";
    showToast(t("toast.runningAi", { pattern }));
    try {
      await api(`/api/items/${state.activeItem.id}/process`, {
        method: "POST",
        body: JSON.stringify({ pattern }),
      });
      await Promise.all([loadOverview(), loadItems(), loadSkills(), openItemModal(state.activeItem.id, state.activeTab)]);
      showToast(t("toast.aiComplete", { pattern }));
    } catch (err) {
      showToast(t("toast.error", { msg: err.message }));
      await Promise.all([loadOverview(), loadItems(), openItemModal(state.activeItem.id, state.activeTab)]);
    }
  };

  $("modal-distill-btn").onclick = async () => {
    if (!state.activeItem) return;
    showToast(t("toast.distilling"));
    await api(`/api/items/${state.activeItem.id}/distill`, { method: "POST", body: JSON.stringify({}) });
    await Promise.all([loadOverview(), loadItems(), loadSkills(), openItemModal(state.activeItem.id, "skill")]);
    showToast(t("toast.distilled"));
  };

  // New folder modal
  $("new-folder-btn").onclick = () => $("folder-modal").classList.remove("hidden");
  $("folder-modal-close").onclick = () => $("folder-modal").classList.add("hidden");
  $("folder-cancel-btn").onclick = () => $("folder-modal").classList.add("hidden");
  $("folder-create-form").onsubmit = async (e) => {
    e.preventDefault();
    const name = $("new-folder-name").value.trim();
    const icon = $("new-folder-icon").value.trim() || "📁";
    if (!name) return;
    await api("/api/folders", { method: "POST", body: JSON.stringify({ name, icon }) });
    $("new-folder-name").value = "";
    $("folder-modal").classList.add("hidden");
    showToast(t("toast.createdFolder", { name }));
    await loadOverview();
  };
}

async function loadHealth() {
  const quitBtn = $("quit-server-btn");
  if (!quitBtn) return;
  try {
    const data = await api("/api/health");
    quitBtn.classList.toggle("hidden", !data.shutdown_enabled);
  } catch (_) {
    quitBtn.classList.add("hidden");
  }
}

async function boot() {
  initEvents();
  applyLanguage();
  await Promise.all([loadHealth(), loadPatterns(), loadOverview(), loadQueue(), loadItems(), loadSkills()]);
}

boot();
