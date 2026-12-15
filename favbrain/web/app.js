// FavBrain Local Web Workbench UI (zero external dependencies, XSS-safe rendering)

const state = {
  view: "items",
  platform: "all",
  folderId: null,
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
  folders: [],
  items: [],
  skills: [],
  patterns: [],
  queueCounts: null,
  activeItem: null,
  activeTab: "structured",
};

const $ = (id) => document.getElementById(id);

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
    return '<p class="muted">Not generated yet. Click <strong>Run AI</strong> above.</p>';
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

function showToast(msg) {
  const el = $("toast");
  el.textContent = msg;
  el.classList.remove("hidden");
  clearTimeout(showToast._timer);
  showToast._timer = setTimeout(() => el.classList.add("hidden"), 2800);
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
    return '<span class="badge badge-success">Ready</span>';
  }
  if (s === "processing") {
    return '<span class="badge badge-accent">Processing</span>';
  }
  if (s === "partial") {
    return '<span class="badge badge-warn">Partial</span>';
  }
  if (s === "failed" || s === "error") {
    return '<span class="badge badge-danger">Failed</span>';
  }
  return '<span class="badge">Queued</span>';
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
      if (queued > 0) parts.push(`${queued} queued`);
      if (processing > 0) parts.push(`${processing} processing`);
      if (partial > 0) parts.push(`${partial} partial`);
      if (failed > 0) parts.push(`${failed} failed`);
      pill.textContent = parts.join(" · ");
      pill.classList.remove("hidden");
    } else {
      pill.textContent = "";
      pill.classList.add("hidden");
    }
  }

  $("process-pending-btn").textContent = queued > 0 ? `Process Queue (${queued})` : "Process Queue";

  const retryBtn = $("retry-failed-btn");
  if (retryBtn) {
    const retryTotal = failed + partial;
    if (retryTotal > 0) {
      retryBtn.textContent = `Retry Failed (${retryTotal})`;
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

async function loadOverview() {
  const ov = await api("/api/overview");
  state.folders = ov.folders || [];
  $("stats-pill").textContent = `${ov.total_items} stashes · ${ov.unread_items} unread · ${ov.total_skills} skills`;
  renderQueueControls(ov.queue || {
    queued: ov.pending_items || 0,
    processing: ov.processing_items || 0,
    partial: ov.partial_items || 0,
    failed: ov.failed_items || 0,
  });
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
  $("page-info").textContent = `Page ${currentPage} of ${totalPages} (${state.total} total)`;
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
  $("skill-page-info").textContent = `Page ${currentPage} of ${totalPages} (${state.skillTotal} total)`;
  $("skill-prev-btn").disabled = state.skillOffset <= 0;
  $("skill-next-btn").disabled = !state.skillHasMore;
}

function renderFilterBar() {
  const bar = $("active-filter-bar");
  if (!state.folderId) {
    bar.classList.add("hidden");
    return;
  }
  bar.classList.remove("hidden");
  bar.innerHTML = `
    <span>Filtered by folder: <strong>${escapeHtml(state.folderName)}</strong></span>
    <button type="button" class="btn btn-ghost" id="clear-folder-filter">Clear</button>
  `;
  $("clear-folder-filter").onclick = () => {
    state.folderId = null;
    state.folderName = "";
    state.offset = 0;
    loadItems();
  };
}

function renderFolders() {
  const grid = $("folder-grid");
  grid.innerHTML = state.folders.map((f) => `
    <div class="folder-card" data-folder-id="${f.id}" data-folder-name="${escapeHtml(f.name)}">
      <div class="folder-card-head">
        <span>${escapeHtml(f.icon || "📁")}</span>
        <span>${escapeHtml(f.name)}</span>
      </div>
      <div class="folder-card-stats">
        <span>${f.item_count || 0} items</span>
        <span>· ${f.unread_count || 0} unread</span>
        <span>· ⚡ ${f.skill_count || 0} skills</span>
      </div>
    </div>
  `).join("");

  grid.querySelectorAll(".folder-card").forEach((card) => {
    card.onclick = () => {
      state.folderId = Number(card.dataset.folderId);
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
    const coverHtml = item.cover_url && /^https?:\/\//i.test(item.cover_url)
      ? `<img src="${escapeHtml(item.cover_url)}" alt="" loading="lazy" />`
      : `<span class="cover-typo">${escapeHtml(item.platform)} · ${escapeHtml(item.content_route || "standard")}</span>`;
    return `
      <article class="item-card" data-id="${item.id}">
        <div class="card-cover" data-open="${item.id}">${coverHtml}</div>
        <div class="card-body">
          <div class="card-top-row">
            <span class="badge badge-accent">${escapeHtml(item.platform)}</span>
            <span>
              ${item.folder_name ? `<span class="badge">${escapeHtml(item.folder_icon || "📁")} ${escapeHtml(item.folder_name)}</span>` : ""}
              ${!item.is_read ? '<span class="unread-dot" title="Unread"></span>' : ""}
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
              ${item.has_fact_check ? '<span class="badge">Fact-Checked</span>' : ""}
              ${item.has_skill ? '<span class="badge badge-warn">⚡ Skill</span>' : ""}
            </div>
            <button type="button" class="btn btn-ghost btn-mark-read" data-read-id="${item.id}" data-is-read="${item.is_read ? "1" : "0"}">
              ${item.is_read ? "Read ✓" : "Mark Read"}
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
        <div class="muted" style="font-size:0.75rem; word-break:break-all;">${escapeHtml(s.export_path || "")}</div>
        <div class="card-footer">
          <button type="button" class="btn btn-primary btn-copy-skill" data-slug="${escapeHtml(s.slug)}">Copy SKILL.md</button>
          ${s.item_id ? `<button type="button" class="btn btn-secondary btn-open-skill-item" data-item-id="${s.item_id}">Inspect</button>` : ""}
        </div>
      </div>
    </article>
  `).join("");

  grid.querySelectorAll(".btn-copy-skill").forEach((btn) => {
    btn.onclick = async () => {
      const skill = state.skills.find((x) => x.slug === btn.dataset.slug);
      if (!skill) return;
      await navigator.clipboard.writeText(skill.markdown);
      showToast(`Copied ${skill.slug}/SKILL.md to clipboard`);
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

  $("modal-badges").innerHTML = `
    <span class="badge badge-accent">${escapeHtml(item.platform)}</span>
    ${statusBadgeHtml(item.status)}
    <span class="badge">🧩 ${escapeHtml(item.pattern || "default")}</span>
    <span class="badge">${escapeHtml(item.content_route || "standard")}</span>
    ${item.folder_locked ? '<span class="badge badge-warn">🔒 Folder Locked</span>' : ""}
    ${item.skill ? '<span class="badge badge-success">⚡ Skill Ready</span>' : ""}
  `;
  $("modal-title").textContent = item.title;
  $("modal-meta").textContent = [item.author, item.url].filter(Boolean).join(" · ");

  populatePatternSelect($("modal-pattern-select"), item.pattern || "default");

  const sel = $("modal-folder-select");
  sel.innerHTML = state.folders.map((f) =>
    `<option value="${f.id}" ${f.id === item.folder_id ? "selected" : ""}>${escapeHtml(f.icon || "📁")} ${escapeHtml(f.name)}</option>`
  ).join("");

  $("modal-read-btn").textContent = item.is_read ? "Mark Unread" : "Mark Read";
  const openUrl = $("modal-open-url");
  openUrl.href = safeHref(item.url);

  $("modal-tabs").querySelectorAll(".modal-tab").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.tab === state.activeTab);
  });

  const body = $("modal-body");
  const errBanner = item.last_error
    ? `<div class="error-banner">Last Error: ${escapeHtml(item.last_error)}</div>`
    : "";
  if (state.activeTab === "structured") {
    let html = errBanner + renderSafeMarkdown(item.structured_md);
    if (item.transcript_md) {
      html += `<hr /><h3>Archived Transcript</h3>${renderSafeMarkdown(item.transcript_md)}`;
    } else if (item.raw_text) {
      html += `<hr /><h3>Captured Source Text</h3><div class="md-view"><p>${escapeHtml(item.raw_text).slice(0, 6000)}</p></div>`;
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
          <h3>No SKILL.md distilled for this stash yet</h3>
          <p>Click <strong>⚡ Distill Skill</strong> in the toolbar above to synthesize a standalone agent skill.</p>
        </div>
      `;
    } else {
      body.innerHTML = `
        <div class="skill-export-bar">
          <div>
            <strong>${escapeHtml(item.skill.slug)}/SKILL.md</strong>
            <div class="muted">${escapeHtml(item.skill.export_path || "")}</div>
          </div>
          <button type="button" class="btn btn-primary" id="copy-modal-skill-btn">📋 1-Click Copy SKILL.md</button>
        </div>
        ${renderSafeMarkdown(item.skill.markdown)}
        <textarea class="skill-raw-box" readonly>${escapeHtml(item.skill.markdown)}</textarea>
      `;
      $("copy-modal-skill-btn").onclick = async () => {
        await navigator.clipboard.writeText(item.skill.markdown);
        showToast("Copied SKILL.md to clipboard!");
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
      await api("/api/items", { method: "POST", body: JSON.stringify({ url, pattern, process: true }) });
      $("add-url-input").value = "";
      showToast(`Added and processed (${pattern})!`);
      await Promise.all([loadOverview(), loadItems(), loadSkills()]);
    } catch (err) {
      showToast(`Error: ${err.message}`);
    } finally {
      $("add-url-btn").disabled = false;
      $("queue-url-btn").disabled = false;
    }
  };

  $("queue-url-btn").onclick = async () => {
    const url = $("add-url-input").value.trim();
    if (!url) {
      showToast("Enter a URL first.");
      return;
    }
    const pattern = $("add-pattern-select")?.value || "default";
    $("queue-url-btn").disabled = true;
    try {
      await api("/api/items", { method: "POST", body: JSON.stringify({ url, pattern, queue: true }) });
      $("add-url-input").value = "";
      showToast(`Queued URL (${pattern})!`);
      await Promise.all([loadOverview(), loadItems()]);
    } catch (err) {
      showToast(`Error: ${err.message}`);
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
        ? `Queue: ${res.succeeded} ready, ${res.partial} partial, ${res.failed} failed.`
        : `Processed ${res.succeeded} queued item(s).`;
      showToast(msg);
      await Promise.all([loadOverview(), loadItems(), loadSkills()]);
    } catch (err) {
      showToast(`Error: ${err.message}`);
    }
  }

  $("process-pending-btn").onclick = () => triggerQueueProcess(false);
  $("retry-failed-btn").onclick = () => triggerQueueProcess(true);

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
    showToast("Folder updated & locked.");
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
    showToast(`Running pattern '${pattern}'...`);
    try {
      await api(`/api/items/${state.activeItem.id}/process`, {
        method: "POST",
        body: JSON.stringify({ pattern }),
      });
      await Promise.all([loadOverview(), loadItems(), loadSkills(), openItemModal(state.activeItem.id, state.activeTab)]);
      showToast(`Pattern '${pattern}' complete!`);
    } catch (err) {
      showToast(`Error: ${err.message}`);
      await Promise.all([loadOverview(), loadItems(), openItemModal(state.activeItem.id, state.activeTab)]);
    }
  };

  $("modal-distill-btn").onclick = async () => {
    if (!state.activeItem) return;
    showToast("Distilling SKILL.md...");
    await api(`/api/items/${state.activeItem.id}/distill`, { method: "POST", body: JSON.stringify({}) });
    await Promise.all([loadOverview(), loadItems(), loadSkills(), openItemModal(state.activeItem.id, "skill")]);
    showToast("SKILL.md distilled & exported!");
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
    showToast(`Created folder "${name}"`);
    await loadOverview();
  };
}

async function boot() {
  initEvents();
  await Promise.all([loadPatterns(), loadOverview(), loadQueue(), loadItems(), loadSkills()]);
}

boot();
