"""Demo dataset seeder for `favbrain init --demo` (100% synthetic, zero private data).

Domain: Onboarding / Demo
IO: Seeds sample stashes and a distilled SKILL.md into the user's local Storage.
"""

from __future__ import annotations

from typing import Any

from favbrain.ai_engine import distill_skill, process_item
from favbrain.providers import MockHeuristicProvider
from favbrain.storage import Storage

DEMO_ITEMS: list[dict[str, Any]] = [
    {
        "url": "https://example.org/guides/context-hygiene-for-ai-agents",
        "platform": "web",
        "title": "Context Hygiene Playbook: Keeping Long-Running AI Agents Reliable",
        "author": "Maya Lin",
        "summary": "A practical 5-step workflow for preventing context rot in multi-turn coding and research agents using local SQLite checkpoints and atomic SKILL.md modules.",
        "raw_text": (
            "Most AI agent failures after 20 turns are not model intelligence failures—they are context hygiene failures. "
            "In benchmarks across 120 real debugging sessions, splitting tasks into atomic, file-backed checkpoints cut hallucinated edits by 64%. "
            "Step 1: Define explicit scope boundaries and a 'do-not-touch' list before the agent writes a single line of code. "
            "Step 2: Store durable state in local SQLite or Markdown files instead of relying on chat scrollback. "
            "Step 3: Distill repeated procedures into compact SKILL.md files with clear trigger conditions and verification checklists. "
            "Step 4: Run objective verification commands before claiming completion; never trust self-reported success. "
            "I think teams that treat context as an engineered artifact will outperform larger models with messy prompts."
        ),
        "duration_sec": 0,
    },
    {
        "url": "https://example.org/podcast/local-first-knowledge-systems-ep42",
        "platform": "podcast_rss",
        "title": "Episode 42: Local-First Knowledge Systems & Zero-Token Standby",
        "author": "Systems Craft Podcast",
        "summary": "A 55-minute deep dive into SQLite FTS5, compressed transcript archives, and why personal knowledge bases should stay fast offline.",
        "raw_text": (
            "- `[00:00]` Welcome back to Systems Craft. Today we unpack why cloud bookmark managers fail power users once they cross 700 saved links.\n"
            "- `[12:30]` SQLite in WAL mode with FTS5 handles 100,000 full-text documents in under 15ms on a laptop with zero background RAM overhead.\n"
            "- `[28:15]` For long podcasts over 30 minutes, never compress a 1-hour interview into 5 generic bullets; preserve timestamped highlights and verbatim segments.\n"
            "- `[44:00]` Expose your local knowledge base to coding agents via a read-only Model Context Protocol server over stdio so your tools stay composable."
        ),
        "duration_sec": 3300,
    },
    {
        "url": "https://github.com/example-org/sqlite-fts5-toolkit",
        "platform": "github",
        "title": "example-org/sqlite-fts5-toolkit",
        "author": "example-org",
        "summary": "Lightweight Python utilities for WAL-mode SQLite databases, FTS5 unicode61 indexing, and atomic gzip archive storage.",
        "raw_text": (
            "# example-org/sqlite-fts5-toolkit\n\n"
            "A zero-dependency Python 3.11+ toolkit for building fast local-first CLI and web apps on SQLite FTS5.\n\n"
            "Features:\n"
            "- Automatic external-content FTS5 sync triggers for INSERT, UPDATE, and DELETE.\n"
            "- Safe parameterized query builder preventing FTS5 syntax errors on user input.\n"
            "- Atomic gzip archival with decompression bomb protection capped at 4 MiB."
        ),
        "duration_sec": 0,
    },
]


DEMO_ITEMS_ZH: list[dict[str, Any]] = [
    {
        "url": "https://github.com/example-org/sqlite-fts5-toolkit",
        "platform": "github",
        "title": "example-org/sqlite-fts5-toolkit",
        "author": "example-org",
        "folder_slug": "dev-open-source",
        "content_route": "repo",
        "duration_sec": 0,
        "summary": "零依赖 Python 3.11+ 本地知识库工具集：WAL 并发模式、SQLite FTS5 unicode61 全文检索与防解压炸弹的 .md.gz 原子归档。",
        "raw_text": (
            "# example-org/sqlite-fts5-toolkit\n\n"
            "零外部依赖的 Python 3.11+ 工具集，面向本地优先 CLI 与 Web 工作台构建极速 SQLite FTS5 检索引擎。\n\n"
            "核心特性：\n"
            "- 自动生成外部表 FTS5 同步触发器（INSERT / UPDATE / DELETE 实时联动）。\n"
            "- 参数化安全分词检索构造器，避免用户输入特殊符号导致 FTS5 语法报错。\n"
            "- 原子级 .md.gz 压缩归档，并强制执行 4 MiB 解压炸弹上限校验。"
        ),
        "structured_md": (
            "## README 工程摘要\n\n"
            "- **开源仓库**：`example-org/sqlite-fts5-toolkit`\n"
            "- **维护者**：example-org\n"
            "- **核心定位**：零外部依赖的 SQLite WAL + FTS5 全文检索与原子压缩归档工具库。\n\n"
            "## 快速开始\n\n"
            "```bash\n"
            "git clone https://github.com/example-org/sqlite-fts5-toolkit\n"
            "python3 -m unittest discover -s tests\n"
            "```\n\n"
            "## 工程亮点\n\n"
            "- 开启 SQLite WAL 模式后，支持 Web 界面只读查询与后台批量入库并发不锁库。\n"
            "- 借助 `unicode61` 分词器实现中英文混合全文检索，毫秒级定位历史收藏。\n"
            "- 归档正文采用先写临时文件再 `os.replace` 原子落盘，避免崩溃截断。\n"
        ),
        "fact_check_md": (
            "## 可信度结论\n\n"
            "- **综合评估**：可信 — 开源代码仓库，特性均对应标准 SQLite 机制\n"
            "- **核查维度**：功能描述一致性、依赖声明与广告信号\n\n"
            "## 可核查事实\n\n"
            "- SQLite 3.9+ 原生内置 FTS5 与 `unicode61` 分词器，Python 3.11 标准库 `sqlite3` 直接可用。\n"
            "- `os.replace` 在同一文件系统内具备原子替换语义，可防止半截文件损坏。\n\n"
            "## 推广 / 软广信号检测\n\n"
            "- 未检测到赞助、返佣或诱导购买信号。\n"
        ),
        "deconstruct_status": "skipped",
        "deconstruct_md": (
            "## 结构拆解已跳过\n\n"
            "- **原因**：当前条目命中工程仓库（`repo`）智能路由，已跳过短视频钩子拆解，保留 README 工程摘要与快速开始清单。\n"
        ),
    },
    {
        "url": "https://www.douyin.com/video/7400000000000000001",
        "platform": "douyin",
        "title": "3 分钟搭好本地离线语音转写：长视频收藏不再只看不复盘",
        "author": "效率工坊（示例账号）",
        "folder_slug": "content-growth",
        "content_route": "standard",
        "duration_sec": 195,
        "summary": "演示「字幕优先 + 5 分钟切片离线 Whisper」工作流：先抓公开 CC 字幕实现 0 MB 下载，无字幕再本地切片转写并在 finally 彻底清理临时文件。",
        "raw_text": (
            "很多人抖音收藏了几百条干货视频，最后一条都没再打开过，核心卡点不是没时间看，而是视频里的信息没法检索。"
            "第一步：先检查公开字幕轨道，能拿到字幕就直接归档，0 MB 视频下载、0 元 API 费用。"
            "第二步：遇到纯口播无字幕视频，按 5 分钟一段做离线音频切片，Mac 用 mlx-whisper、Windows 用 faster-whisper 本地转写。"
            "第三步：转写完成后在 finally 里立刻清空临时音视频，只保留压缩后的 .md.gz 文稿，既省硬盘又能 FTS5 秒搜。"
            "我认为真正高效的个人知识库，一定要做到闲置时 0 Token 消耗、检索时全文本地可达。"
        ),
        "structured_md": (
            "## 核心摘要\n\n"
            "用「公开字幕优先 + 5 分钟切片离线 Whisper + 原子压缩归档」三步闭环，把刷到的长短视频沉淀成可检索 Markdown 知识卡片。\n\n"
            "## 关键要点\n\n"
            "- **字幕优先策略**：优先读取现成字幕轨道，避免无谓拉取整条音视频，节省带宽与硬盘。\n"
            "- **防 OOM 切片转写**：无字幕长视频按 300 秒切片，分别适配 Apple Silicon（`mlx-whisper`）与 Windows（`faster-whisper`）。\n"
            "- **临时文件零残留**：通过 `try ... finally` 在转写结束第一时间清除缓存音频，只留 `.md.gz` 文稿。\n"
            "- **全文即时检索**：转写文稿同步进入本地 SQLite FTS5 索引，随时按关键词定位金句。\n"
        ),
        "fact_check_md": (
            "## 可信度结论\n\n"
            "- **综合评估**：较客观 — 属于可落地的本地工具链教程，包含少量个人效率观点\n"
            "- **核查维度**：技术路径可行性、量化声明与软广标识\n\n"
            "## 可核查事实\n\n"
            "- 5 分钟（300 秒）音频切片可显著降低长音频在消费级内存设备上的峰值内存占用。\n"
            "- `mlx-whisper` 与 `faster-whisper` 均为可离线运行的开源本地转写实现。\n\n"
            "## 主观观点与判断\n\n"
            "- 作者主张个人知识库应保持闲置 0 Token 消耗并坚持本地全文可检索。\n\n"
            "## 推广 / 软广信号检测\n\n"
            "- 未检测到带货链接、优惠码或付费课程引导。\n"
        ),
        "deconstruct_status": "done",
        "deconstruct_md": (
            "## 开头钩子机制\n\n"
            "- **前 3 秒钩子**：直击痛点「收藏几百条干货却从不复盘，因为视频内容没法搜索」。\n"
            "- **结构张力**：先否定「没时间看」的伪归因，再抛出「把视频变成可搜文本」的反常识解法。\n\n"
            "## 分段结构拆解\n\n"
            "1. **痛点共鸣（0:00–0:20）**：点出短视频只进不出的常见窘境。\n"
            "2. **三步方法（0:20–2:30）**：字幕优先 → 5 分钟切片离线转写 → 临时文件清零。\n"
            "3. **收尾价值锚定（2:30–3:15）**：总结「闲置 0 Token、本地秒搜」的长期收益。\n"
        ),
    },
    {
        "url": "https://www.xiaohongshu.com/explore/67a1b2c30000000001000001",
        "platform": "xiaohongshu",
        "title": "收藏夹吃灰自救指南：用本地 AI 把小红书干货转成可复用工作流",
        "author": "林溪笔记（示例）",
        "folder_slug": "ai-workflows",
        "content_route": "standard",
        "duration_sec": 0,
        "summary": "一套 4 步本地化整理法：筛选高信号小红书干货、剥离软广与情绪噪音、提炼可执行步骤，并一键蒸馏为 Agent 可用的 SKILL.md。",
        "raw_text": (
            "刷小红书点完收藏就忘？问题不在收藏太多，而在于从未把笔记拆成「事实 + 结构 + 可执行动作」。"
            "第一步：先按「近期高频会用到」筛选 3~5 条高信号收藏，不追求一次性清空上千条历史。"
            "第二步：用 AI 做事实与软广核查，把夸张结论、带货暗号和真实可验证数据分开标记为 [待核实]。"
            "第三步：把踩坑经验与操作步骤提炼成 3~5 条清单，去掉情绪铺垫只留触发条件和检查项。"
            "第四步：导出为标准 SKILL.md 放入本地工作区，下次遇到同类任务直接让编码或写作 Agent 自动调用。"
        ),
        "structured_md": (
            "## 核心摘要\n\n"
            "通过「小批量筛选 → 真伪与软广剥离 → 结构拆解 → 蒸馏 SKILL.md」四步闭环，把小红书零散收藏转化为 AI Agent 可直接复用的本地技能。\n\n"
            "## 关键要点\n\n"
            "- **克制入库**：每次优先挑选 3~5 条近期最想用上的高信号笔记跑通闭环，不盲目全量拉取。\n"
            "- **合规边界**：主仓坚持 0 爬虫、0 窃取 Cookie，支持手动贴正文或通过社区工具离线补全。\n"
            "- **去水保真**：先拆分「可核查数据 / 主观观点 / 隐形广告」，未核实结论统一标记 `[待核实]`。\n"
            "- **技能沉淀**：将可重复方法导出为标准 `SKILL.md`，在 Cursor / Claude Code / Codex 中即插即用。\n\n"
            "## 来源上下文\n\n"
            "- **作者**：林溪笔记（示例）\n"
            "- **平台**：xiaohongshu\n"
        ),
        "fact_check_md": (
            "## 可信度结论\n\n"
            "- **综合评估**：可信 — 清晰可操作的方法论指南，无隐形商业推广\n"
            "- **核查维度**：事实依据、主观建议与推广/软广信号\n\n"
            "## 可核查事实\n\n"
            "- 每次仅抽取 3~5 条笔记在对话窗口整理，可有效控制上下文体积并提升归纳准确率。\n"
            "- 导出带 YAML Frontmatter（`name` / `description`）的 `SKILL.md` 可被主流 AI 编程助手识别。\n\n"
            "## 主观观点与判断\n\n"
            "- 作者认为收藏夹吃灰的根本原因在于缺乏「动作化蒸馏」，而非信息数量本身。\n\n"
            "## 推广 / 软广信号检测\n\n"
            "- 未检测到优惠码、返佣链接、私域引流或软广合作信号。\n"
        ),
        "deconstruct_status": "done",
        "deconstruct_md": (
            "## 开头钩子机制\n\n"
            "- **首句痛点锚定**：「点完收藏就忘？」先打破「因为我收藏太多」的心理自责，给出反直觉诊断。\n"
            "- **结果承诺**：明确提出把笔记转成「可复用工作流」，降低读者阅读摩擦。\n\n"
            "## 分段结构拆解\n\n"
            "1. **步骤 1 · 降载筛选**：用 3~5 条小步快跑替代「清理全部 700 条」的畏难心理。\n"
            "2. **步骤 2 · 事实去噪**：把情绪金句、广告话术与可验证做法硬隔离。\n"
            "3. **步骤 3 · 清单提纯**：将散落段落压缩成触发场景 + 执行动作 + 验收项。\n"
            "4. **步骤 4 · 技能导出**：落盘为 `SKILL.md`，完成从「看过」到「下次自动做到」的闭环。\n\n"
            "## 可迁移写作套路\n\n"
            "- 用「问题不在 A，而在 B」句式重写标题与首句，再用 4 个动词开头的步骤收束全文。\n"
        ),
        "skill": {
            "slug": "xhs-bookmark-audit-loop",
            "name": "xhs-bookmark-audit-loop",
            "description": "当用户需要整理小红书干货收藏、剥离软广与情绪噪音，并沉淀为可执行标准 SKILL.md 工作流时使用。",
            "markdown": (
                "---\n"
                "name: xhs-bookmark-audit-loop\n"
                'description: "当用户需要整理小红书干货收藏、剥离软广与情绪噪音，并沉淀为可执行标准 SKILL.md 工作流时使用。"\n'
                "---\n\n"
                "# 小红书干货收藏去水与技能蒸馏工作流\n\n"
                "> 由 `FavBrain` 从 `xiaohongshu` 示例收藏自动蒸馏：https://www.xiaohongshu.com/explore/67a1b2c30000000001000001\n\n"
                "## 适用场景（触发条件）\n\n"
                "- 用户发来 1~5 条小红书经验帖或工作流笔记，希望去水提纯并保存为可复用SOP。\n"
                "- 需要辨别笔记中的真实操作步骤与隐形推广话术，并导出为 `SKILL.md`。\n\n"
                "## 执行步骤\n\n"
                "1. **合规获取正文**：优先读取用户粘贴的正文、离线导出或可选本地 MCP 输出，绝不绕过登录墙抓取。\n"
                "2. **三栏去噪核查**：拆分「可核查数据 / 主观观点 / 推广或返佣信号」，缺证据条目标注 `[待核实]`。\n"
                "3. **提炼结构清单**：剥离情绪开场白，提炼为「前置条件 → 3~5 个关键动作 → 边界约束」。\n"
                "4. **蒸馏标准 Skill**：写入包含 `name` 与 `description` 的 YAML Frontmatter 及核验清单。\n\n"
                "## 验收清单\n\n"
                "- [ ] 所有步骤均可独立执行，不依赖原文情绪修辞。\n"
                "- [ ] 已明确区分事实结论与作者主观判断，潜在软广已显式提醒。\n"
                "- [ ] 生成的 `SKILL.md` 已写入本地 `skills/<slug>/SKILL.md` 并可在工作台检索。\n\n"
                "## 避坑红线\n\n"
                "- 严禁内置 Cookie 爬虫或绕过平台验证码。\n"
                "- 严禁未加核查直接把种草话术或绝对化承诺写进正式工作流。\n"
            ),
        },
    },
]


def seed_demo_data(storage: Storage, *, lang: str = "en") -> dict[str, Any]:
    """Seed 3 realistic synthetic demo stashes (`en` or `zh`) and ensure at least 1 SKILL.md."""
    norm_lang = (lang or "en").strip().lower()
    if norm_lang not in ("en", "zh"):
        raise ValueError(f"Unsupported demo language: {lang!r}. Expected 'en' or 'zh'.")

    if norm_lang == "zh":
        created_ids: list[int] = []
        skill: dict[str, Any] | None = None
        for spec in DEMO_ITEMS_ZH:
            item, _ = storage.upsert_item(
                url=spec["url"],
                canonical_url=spec["url"],
                platform=spec["platform"],
                title=spec["title"],
                author=spec["author"],
                summary=spec["summary"],
                raw_text=spec["raw_text"],
                duration_sec=spec["duration_sec"],
                folder_slug=spec["folder_slug"],
                source_meta={"demo": True, "lang": "zh"},
            )
            storage.save_ai_results(
                item["id"],
                content_route=spec["content_route"],
                summary=spec["summary"],
                structured_md=spec["structured_md"],
                fact_check_md=spec["fact_check_md"],
                deconstruct_md=spec["deconstruct_md"],
                deconstruct_status=spec["deconstruct_status"],
                suggested_folder_slug=spec["folder_slug"],
                status="processed",
            )
            created_ids.append(item["id"])
            if "skill" in spec:
                sk = spec["skill"]
                skill = storage.save_skill(
                    item_id=item["id"],
                    slug=sk["slug"],
                    name=sk["name"],
                    description=sk["description"],
                    markdown=sk["markdown"],
                )

        if not skill:
            skill = distill_skill(storage, created_ids[-1], provider=MockHeuristicProvider())

        return {
            "seeded_items": len(created_ids),
            "item_ids": created_ids,
            "demo_skill_slug": skill["slug"],
            "demo_skill_path": skill["export_path"],
            "lang": "zh",
        }

    provider = MockHeuristicProvider()
    created_ids = []
    for spec in DEMO_ITEMS:
        item, _ = storage.upsert_item(
            url=spec["url"],
            canonical_url=spec["url"],
            platform=spec["platform"],
            title=spec["title"],
            author=spec["author"],
            summary=spec["summary"],
            raw_text=spec["raw_text"],
            duration_sec=spec["duration_sec"],
            source_meta={"demo": True, "lang": "en"},
        )
        created_ids.append(item["id"])
        # Only auto-distill the first item by default so demo shows both distilled and distillable items
        process_item(
            storage,
            item["id"],
            provider=provider,
            auto_distill=(item["id"] == created_ids[0]),
        )

    # Guarantee the first demo item has an exported SKILL.md
    skill = storage.get_skill_by_item(created_ids[0])
    if not skill:
        skill = distill_skill(storage, created_ids[0], provider=provider)

    return {
        "seeded_items": len(created_ids),
        "item_ids": created_ids,
        "demo_skill_slug": skill["slug"],
        "demo_skill_path": skill["export_path"],
        "lang": "en",
    }
