# Configuration and portability

## Start with the first-run wizard

On first actual invocation the Agent checks `python3 scripts/onboard.py status` and follows [onboarding](onboarding.md), rather than immediately assuming a schedule or auto-importing private data. Initialization creates a workspace identity; if a registered vault later disappears, stop and recover, never initialize another blank workspace.

## Required runtime
Python 3.10+, SQLite FTS5 (trigram tokenizer), a writable private data directory. For QMD: Node.js 22+ and npm. Tested setup paths target macOS/Linux; Windows users can use WSL and a separately authorized supported WeChat installation. QMD model downloads require internet on first refresh and enough disk/RAM; CPU mode is the safe default.

```sh
# Pick a private, durable directory; the skill repo contains no user data.
export SECOND_BRAIN_HOME="$HOME/.local/share/my-second-brain"
python3 scripts/setup.py
python3 scripts/setup.py --with-qmd # optional, downloads third-party package
python3 scripts/hybrid_search.py refresh # downloads Qwen3 model on first use
```

The default QMD version is pinned to 2.9.0 and uses local Qwen3-Embedding-0.6B with CPU mode; structured lexical/vector queries avoid mandatory generation and reranking models. `--deep` requests optional QMD reranking (additional local model/resource cost; benchmark before relying on it). The full package/runtime and model files are not shipped here.

## Private filesystem layout

```text
SECOND_BRAIN_HOME/
├── settings.json               # owner-selected timezone and report cadence
├── vault/
│   ├── knowledge/
│   │   ├── sources/            # evidence cards
│   │   ├── pending/            # unverified cards
│   │   ├── topics/             # evolving theme pages
│   │   └── observations/       # derived, evidence-linked synthesis
│   ├── reports/daily/
│   ├── reports/weekly/
│   ├── reports/sample/
│   └── workflow/interest-profile.md
├── state/
│   ├── workspace.json          # persistent workspace UUID
│   ├── onboarding.json         # owner profile, seed, delivery & schedule receipts
│   ├── memory-lifecycle.sqlite
│   ├── qmd/                    # rebuildable index and projection
│   └── wechat-cursor.json      # local owner-only state, optional
└── runtime/                    # installed QMD dependencies, optional
```

SQLite FTS indexes are derived and can be rebuilt. Do not commit this directory or clone it from a publicly shared repo. Create [verified private backups](backup-recovery.md) of the vault and lifecycle ledger in an independently durable owner-chosen destination; QMD projections/embeddings are replaceable. Cloud scratch space is not independent durable backup. One `SECOND_BRAIN_HOME` per vault. Keep the skill/runtime on the always-available machine if possible. A Dot can use its cloud computer for the vault and attach the owner-confirmed Mac only for collection; on offline machines, skip collection accurately. Standard agents can run everything locally.

## Scheduler integration

Setup intentionally does not create automations or start background daemons. The first-run Agent must ask for cadence, create real tasks if requested and available, read back task IDs and next runs, then record each receipt with `onboard.py schedule` (see [onboarding](onboarding.md)). Review `settings.json` (default UTC, 19:00 daily and Sunday 17:00 weekly, disabled) with the owner. If the owner requests it, use the host's real scheduling capability to run the two templates in their timezone and private conversation. Persist the exact vault path and machine selection in the scheduled prompt. Confirm successful creation and actual task schedule. On a host without a scheduler, supply the prompts for manual execution or an authorized OS job invoking a locally configured agent. The scripts do not call a hosted LLM or fabricate a scheduled agent.

## Source data and fallback

Input can be a manually supplied JSON array using `templates/candidates.example.json`, a single public link, or the optional WeChat connector. With no QMD installation, hybrid search falls back to SQLite FTS and reports degradation. If the user's existing knowledge vault is unavailable, do not create an empty replacement.

## Diagnostics

- `python3 scripts/onboard.py status` and `python3 scripts/onboard.py doctor`
- `python3 scripts/knowledge.py stats`
- `python3 scripts/memory_layer.py status`
- `python3 scripts/hybrid_search.py search "question" -n 5`
- `python3 -m unittest discover -s tests -v`

Use separate private workspaces to test changed settings before migration; always verify a real query rather than trusting installation messages.
