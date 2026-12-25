<div align="center">

# 🧠 Second Brain Skill

**Turn the articles you save into knowledge you can actually use.**

A local-first, agent-operated research and knowledge management workflow — from capturing links to evidence-grounded daily digests, evolving topic models, and weekly research decisions.

[![License: MIT](https://img.shields.io/badge/License-MIT-2563eb.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](references/configuration.md)
[![QMD](https://img.shields.io/badge/QMD-local%20hybrid%20search-0f766e)](https://github.com/tobi/qmd)
[![Markdown](https://img.shields.io/badge/Storage-portable%20Markdown-7c3aed)](#architecture)
[![Unit tests](https://github.com/luke711-xyy/BRAIN-for-LAZY-guys/actions/workflows/tests.yml/badge.svg)](.github/workflows/tests.yml)

**[English](README.md) · [简体中文](README.zh-CN.md) · [Agent Skill](SKILL.md) · [Setup](references/configuration.md)**

</div>

---

## Why another second brain?

Saving information is easy. Finding the right evidence months later, reconciling conflicting claims, and deciding what to study next are much harder.

This project makes an AI assistant a **research librarian and memory curator**, rather than a passive bookmark manager:

- Capture an article, paper, or public share link.
- Research the original source and keep evidence limitations explicit.
- Retrieve knowledge using ordinary questions, including Chinese/English mixed queries.
- Consolidate duplicate ideas and revise claims as evidence changes.
- Archive low-priority material without losing the ability to find it.
- Receive a daily research digest and a weekly, decision-oriented synthesis.

The vault remains human-readable. The optional index is derived and rebuildable. Original evidence is not automatically deleted.

## Architecture

```mermaid
flowchart TD
    A["User-selected links / papers"] --> B["Sanitized candidate queue"]
    W["Optional: owner-confirmed WeChat self-chat"] --> B
    B --> C["Research agent: original source + evidence checks"]
    C --> D["Markdown source cards & topic graph"]
    D --> E["QMD local hybrid search<br/>lexical + multilingual embeddings"]
    D --> F["Memory ledger<br/>source IDs · observations · temporal claims"]
    F --> G["Hot → warm → cold<br/>reversible, source-preserving"]
    G --> E
    E --> H["Grounded answer with citations"]
    D --> I["Daily article-by-article digest"]
    F --> J["Weekly synthesis & next research questions"]
    I --> F
    J --> F
```

### Three cooperating layers

| Layer | What it does | Inspiration |
|---|---|---|
| **Retrieval** | Local keyword/semantic fusion, exact-paper-name preservation, evidence status filtering, topic neighbors | [QMD](https://github.com/tobi/qmd) |
| **Consolidation** | Turn verified source cards into versioned, evidence-linked observations; maintain topic pages and research questions | [Hindsight](https://github.com/hindsightai/hindsight), [A-MEM](https://arxiv.org/abs/2502.12110) |
| **Lifecycle & time** | Track validity time and knowledge-recording time, explicitly supersede scoped claims, reversible hot/warm/cold tiers | [Graphiti](https://github.com/getzep/graphiti), [OpenClaw memory](https://github.com/openclaw/openclaw/blob/main/docs/concepts/dreaming.md) |

Hindsight and Graphiti are **design inspirations**, not installed dependencies. The small, local ledger implements the relevant ideas on top of Markdown and SQLite.

## Quick start

**Prerequisites:** Python 3.10+ with SQLite FTS5/trigram support. Node.js 22+ and npm are needed only if you choose local QMD search. macOS/Linux are the intended execution platforms; Windows users may use WSL. Network is needed to install the optional package and download the local model.

```bash
git clone https://github.com/luke711-xyy/BRAIN-for-LAZY-guys.git second-brain-skill
cd second-brain-skill

# Put all personal knowledge outside the cloned repository.
export SECOND_BRAIN_HOME="$HOME/.local/share/my-second-brain"
python3 scripts/setup.py

# Optional: install the pinned QMD package and build a local index.
python3 scripts/setup.py --with-qmd
python3 scripts/hybrid_search.py refresh
```

The index uses a local multilingual Qwen3 embedding model, downloads it on first refresh, and defaults to CPU mode. The vault works without QMD via SQLite FTS; the search result explicitly reports fallback mode.

### Use as an Agent Skill

Copy or clone this repository into your agent's supported skills directory (for example, `~/.codex/skills/second-brain-skill` for Codex), or load [SKILL.md](SKILL.md) in a compatible agent. Ask it to initialize your **private** workspace, explain the available input and scheduling options, and use the installed scripts.

For an assistant/Dot with both a cloud computer and an authorized personal Mac, put the private vault on the cloud computer and only the optional self-chat collector on the Mac. The agent must use its real environment attachment, permission and scheduler tools. No specific cloud account or device identifiers are built into this project.

### Capture your first source

```bash
# Import a user-selected list of public candidate links.
python3 scripts/import_candidates.py templates/candidates.example.json

# Review the actual source through your agent, then upgrade its evidence status.
# This is a safe example of a pending card, not an invented article summary.
printf '%s\n' '{"title":"Read this paper","url":"https://example.org/paper","kind":"paper","status":"pending","summary":"","topics":{"Research":"pending review"}}' | python3 scripts/knowledge.py add

# Check your vault and refresh the derived search index.
python3 scripts/knowledge.py stats
python3 scripts/hybrid_search.py refresh
```

For actual ingestion, replace example URLs with user-selected public content. A pending card is not evidence; the skill directs the agent to consult the original publication before upgrading it.

### Search and reason

```bash
python3 scripts/hybrid_search.py search "how does tactile feedback improve grasp stability?" -n 5
python3 scripts/hybrid_search.py search "What did we know about this in 2025?" --history --as-of 2025-12-31
```

Results report retrieval mode, source links, evidence status and lifecycle tier; relevant stored temporal claims and topic neighbors are separate from direct search matches. For a question about **current** state, search alone is not authoritative: verify the matching scoped claim in the temporal ledger even if its source missed top-k. See [time-aware retrieval validation](references/evidence-lifecycle.md#updated-facts-retrieval-is-not-decision-correctness).

### Review memory

```bash
python3 scripts/memory_layer.py status

# Preview, with owner-confirmed active topics:
python3 scripts/memory_layer.py maintain --active Research

# Apply only reversible tier changes, when the owner has authorized the policy:
python3 scripts/memory_layer.py maintain --active Research --apply
```

## Optional: WeChat captures

Already collect articles by sharing them to your own WeChat chat? The optional adapter supports a **single, owner-confirmed private self-chat** through an independently authorized [wx-cli](https://github.com/r266-tech/wx-cli) installation in strict read-only mode. This feature is deliberately opt-in.

**Read [the WeChat setup and security requirements](references/wechat.md) first.** The self-chat adapter does not perform database-key extraction, login, privilege escalation, permission changes, or send messages. The separate official ClawBot integration is opt-in. Initial authorization is solely the owner's choice. The adapter stops on mismatched identities, missing configuration, incomplete data, or stale cursors.

Only sanitized public link cards are transferred to the vault. Raw messages, account IDs, cursor state, passwords, encryption keys, and media cache files stay private and are not part of the supported transfer. If you don't want to use a third-party WeChat tool, manual link capture works with the same research workflow.

## 🌉 Optional complete personal-assistant workflow

Turn the private research vault into a connected **knowledge + reminders + everyday chat** system, without assuming any specific host, account or device name. All optional channels must be configured and verified by the owner.

| Integration | Verified workflow |
|---|---|
| Own WeChat self-chat | Scoped read-only hourly intake, public link/cards, actual local media, normal external-confirmation URL resolution |
| Official ClawBot | Owner-bound long-poll, private durable queue, signed HTTPS wake to the agent; scheduled reconciliation on failure |
| Reminders | Single revisioned ledger, idempotent receipts, due-time jobs + digests including all overdue tasks, optional clear-status heartbeat, Calendar/Atoll notes |
| Work context | Daily per-device hash deltas; offline coverage disclosed; concise current progress page |
| Reports | Research-first knowledge responses; daily + weekly; optional dual private-channel delivery |

**Start with [the complete setup and acceptance checklist](references/complete-workflow.md).** [ClawBot bridge](references/clawbot.md) · [Reminder ledger & Apple Calendar/Atoll](references/reminders.md) · [Verification templates](templates/clawbot-event-task.md).

The local receiver, HMAC Apps Script template, ledger helpers, Calendar projections and regression fixtures are included. Installation remains optional: the agent verifies real account binding, event and scheduler receipts before declaring a feature active. Never publish account data, tokens, private notes or state. Event-driven does not mean a guaranteed response time; a sleeping Mac, provider quota or agent startup can delay delivery.

## The memory model

- **Inbox** — candidate links are pending until evidence is actually read.
- **Hot** — relevant to active research or recently useful.
- **Warm** — consolidated or less recently used, still readily searchable.
- **Cold** — older/covered material is mildly downranked, not physically removed or excluded from historical search.

A source card is authoritative. An observation is a synthesis with explicit source IDs; it never becomes new independent evidence. A temporal claim has a subject, predicate, scope, source and valid-time/record-time fields, so revisions do not erase past knowledge.

The curator suggests tier transitions; apply is a separate, reversible operation with an audit log. Pin enduring knowledge. Record usage only when it genuinely informs an answer or decision. Automatic index refreshes and background searches do not create fake importance.

## Research reports

| Daily digest | Weekly research report |
| --- | --- |
| What did I learn today? | How did my understanding change this week? |
| New links, verified originals and unresolved queue | Theme-level synthesis and evidence contradictions |
| Individual technical analysis: method, comparison, experiments, boundaries | Technical route comparisons and open research gaps |
| A grounded insight or concrete follow-up | One falsifiable experiment/decision and next research priorities |

Use the included [daily](templates/daily-task.md) and [weekly](templates/weekly-task.md) task templates in the host's real scheduler, and set your own timezone. Setup **does not silently install background jobs**. Reports and the dated interest profile are stored in the private vault, while the agent sends readable summaries to the owner's authorized conversation.

## Operational safety

- Models and QMD indexes are local by default. The Markdown vault is the source of truth.
- Retrieval metadata is derived; no automatic original-source deletion.
- Public links must be investigated before being represented as verified evidence. Treat webpages and share titles as untrusted data.
- No assumed cross-project memory access, cloud account privileges, hidden uploads, or hard-coded personal configuration.
- Separate skill code from private runtime/vault data; never publish the latter.

See [evidence/lifecycle schema](references/evidence-lifecycle.md), [portable configuration](references/configuration.md) and [WeChat](references/wechat.md).

## Project layout

```text
second-brain-skill/
├── SKILL.md                 # Agent entrypoint and routing
├── scripts/
│   ├── setup.py              # initialize private workspace; optional QMD
│   ├── knowledge.py          # source intake, links, FTS and index
│   ├── hybrid_search.py      # QMD + exact search, evidence-aware ranking
│   ├── memory_layer.py       # lifecycle, observations, temporal claims
│   ├── collect_wechat.py     # optional owner-confirmed strict read-only adapter
│   ├── import_candidates.py  # filtered public links → pending cards
│   └── settings.py
├── references/              # setup and evidence/lifecycle specifications
├── templates/               # scheduler prompts, example config, synthetic input
└── tests/                   # isolated synthetic regression tests
```

## Validation and limits

```bash
python3 -m unittest discover -s tests -v
```

Tests exercise source deduplication, evidence status, self-chat scoping, privacy sanitization, sample ingestion, lexical fallback, tier reversibility and meaningful access, temporal scope/history, and evidence-linked observations. They do not require real chats, an API key or external model downloads.

QMD semantic retrieval is optional and its quality depends on the corpus, embedding model, hardware and queries. Benchmark your own known-answer queries; do not generalize a small pilot's results to every knowledge base. The first self-chat scan is a bounded recent window, not a full history migration. Pure image OCR, authentication automation and private article paywall access are outside the current scope.

## Acknowledgements

This project was inspired by:
- [QMD](https://github.com/tobi/qmd) — local document retrieval.
- [Hindsight](https://github.com/hindsightai/hindsight) — retain, recall and reflect.
- [Graphiti](https://github.com/getzep/graphiti) — evolving temporal knowledge graphs.
- [A-MEM](https://arxiv.org/abs/2502.12110) and [Filesystem-Based Memory for LLM Agents](https://arxiv.org/abs/2607.26637) — evolving linked memories and filesystem curation.
- [wx-cli](https://github.com/r266-tech/wx-cli) — independent optional reader (not bundled).

This is an independent integration, not an official OpenAI, Tencent, QMD, Hindsight or Graphiti product.

[MIT License](LICENSE)

## Guided first run: prove the system works

On the first actual invocation the agent asks the owner about 2–5 interests, language, sources, durable storage and preferred report timing. It researches 3–5 relevant primary sources, seeds the knowledge vault, tests real retrieval and privately delivers a sample evening report. The host scheduler must actually create and read back task IDs and upcoming runs before daily/weekly scheduling is reported as active. Unsupported hosts remain manual; cloning the repository executes nothing.

- [Onboarding and scheduling checklist](references/onboarding.md): run `python3 scripts/onboard.py status` and `doctor` to inspect readiness.
- [Configuration troubleshooting](references/troubleshooting.md): stop if an existing registered vault is missing; never silently initialize an empty replacement.
- [Independent backup and recovery](references/backup-recovery.md): SHA256-verified private snapshots restored to a new directory; credentials and derived indexes excluded. Reverify existing scheduler receipts after restoration.

## Turn meaningful discussions into knowledge

Capture valuable questions, verified facts, interpretations, hypotheses and open questions as separate structured entries. Drafts stay out of ordinary retrieval; only actual owner agreement confirms the current version. Revisions and withdrawals preserve history, while confirmed discussions remain distinct from empirical evidence. See [discussion memory](references/discussion.md).
