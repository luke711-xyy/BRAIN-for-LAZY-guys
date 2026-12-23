# First-run onboarding and verified task registration

## Why it exists

A Skill is not an application that silently boots on a git clone. On capable hosts the skill is discovered and can be loaded when the owner asks to install/use it. This workflow makes the first *agent invocation* a resumable configuration and warm-start, rather than a list of tools. It also provides a real state machine so a later Agent can continue without repeating questions.

### 1. Choose and protect storage

Start with `python3 scripts/onboard.py status`. For a new workspace, ask the owner where the durable private vault should live. If using a cloud machine, verify the data path persists across restarts/suspension; scratch and container disks may disappear. Do not assume cloud means backed up. Offer an independent private backup destination. If a registered workspace formerly existed but now is missing, **stop**, use the backup/recovery guide, and never run setup to hide the data loss.

```bash
export SECOND_BRAIN_HOME="$HOME/.local/share/my-second-brain"
python3 scripts/setup.py
python3 scripts/onboard.py status
python3 scripts/onboard.py doctor
```

Setup creates a workspace UUID and stores it privately. For an inspected pre-UUID legacy installation, use `setup.py --adopt-existing` only with owner intent; this keeps prior notes. Do not use adoption to suppress a missing-vault error. Record the UUID in host task prompts to detect missing/mismatched storage.

### 2. Interview the owner

A concise prompt is usually enough:

> What are 2–5 topics you want this second brain to follow? What current project or question would make new research useful?
> Do you prefer manual links or optional read-only self-chat collection? Is local semantic search worth installing?
> Would you like an evening research digest and Sunday synthesis? Which timezone and times?

The user can respond in their own words; offer options where helpful. Extract only owner-confirmed topics. Don't turn unrelated chat history into a personal profile. For WeChat, see [separate opt-in setup](wechat.md). A user may use manual links only, keep lexical search, or decline either scheduled report.

Write the profile to the private state (all strings are examples, not automatic inferences):

```bash
python3 scripts/onboard.py profile <<'JSON'
{
  "interests": ["Robotics", "Materials science", "Software tools"],
  "active_topics": ["Robotics", "Materials science"],
  "timezone": "Asia/Singapore",
  "source": "manual",
  "qmd_requested": true,
  "daily": {"enabled": true, "time": "19:00"},
  "weekly": {"enabled": true, "day": "Sunday", "time": "17:00"}
}
JSON
```

This records preferences/intent; **it does not create host tasks**. Owner yes to those specific delivery choices authorizes the agent to make the relevant scheduler calls after the sample. Time is validated as HH:MM; day names are English; timezone is an IANA name. Repeating the same profile is idempotent, and a schedule change retains the existing task ID for updates rather than creating another.

### 3. Research 3–5 seed documents

Use the owner's chosen topics/questions, not generic popular headlines. Usually choose:

- a foundational reference or overview to establish vocabulary;
- a recent representative technical paper/official implementation or dataset;
- an alternative or opposite evidence/limitation, and optional relevant application.

Use available public web/research tools, find original publications and official sources, read actual text or genuine abstract. Do not assert unread material. Enter each through `scripts/knowledge.py add` with status, evidence, limits, dates and topic links. For exact schema see [evidence and lifecycle](evidence-lifecycle.md). Use output path or maintain source IDs (Markdown frontmatter `kg_id`). Then register actual verified/abstract-only seed IDs:

```bash
python3 scripts/onboard.py seed <<'JSON'
{"source_ids":["<actual-verified-ID-1>","<actual-verified-ID-2>","<actual-verified-ID-3>"]}
JSON
```

This command rejects missing/unverified sources. Partial seeds stay incomplete until at least three are actually recorded. If web access is unavailable, ask for selected links or files; do not fabricate examples as the owner's actual seed.

### 4. Functional retrieval check and sample evening report

Install QMD only if requested (no need to reinstall after success). Then `hybrid_search.py refresh`, use an actual natural-language query about the seed topics, and check that the relevant evidence card appears. If the owner accepts FTS-only, be explicit about degraded natural-language recall.

```bash
python3 scripts/hybrid_search.py search "actual question about seed sources" -n 5
python3 scripts/onboard.py retrieval <<'JSON'
{"mode":"qmd-hybrid","verified":true,"query":"actual successful query"}
JSON
```

Record the true result mode, not blindly the example. Fallback should be recorded only after the owner accepts it and a real query works. If QMD was requested but FTS fallback was accepted, record `"fallback_accepted":true`. The owner can later finish QMD setup and replace the receipt. The doctor command checks local files/prerequisites; it does not certify host permissions. For a real query with a known target, use `python3 scripts/onboard.py doctor --smoke-query "your question" --expect-title "actual title"` and inspect success/mode.

Write a sample report using [daily-task.md](../templates/daily-task.md), but label it **sample / first-session report**, not a scheduled delivery. Use 3–5 real articles; explain their mechanisms or evidence, compare one meaningful pattern, and tell the owner which question next. Ask for feedback on technical depth and format. Save under `vault/reports/sample/YYYY-MM-DD sample.md` with actual source IDs or source URLs. Send it into the owner's verified private conversation via the host's delivery tool; only after successful delivery record:

```bash
python3 scripts/onboard.py sample <<'JSON'
{"path":"reports/sample/YYYY-MM-DD sample.md","delivered":true}
JSON
```

Do not send a fake sample generated from synthetic project test fixtures. Partial research may be sent as an explicitly partial sample, but complete onboarding requires three verified/abstract-only seed IDs and delivery receipt. Future daily reports continue real research.

### 5. Actually register host tasks

**A common failure is promising daily/weekly reports but never registering them.** Scripts cannot create an automation on arbitrary agents, and git installation alone does not trigger one.

After the owner enables a particular cadence, use the host's actual tool:

| Host type | Expected action |
|---|---|
| Dot/personal assistant with an automation tool | Find existing matching task or create a real scheduled task using the host automation interface. On supported Dot hosts this may be `automations.create_for_aeon`. Read the saved definition/next run back; use update for future changes. |
| Codex/desktop agent with scheduler | Use its available supported scheduling feature with a persistent environment, actual workspace path, and authorized destination. Confirm scheduled state and next run. |
| Generic CLI agent with no scheduling API | Record unsupported. Provide the manual daily/weekly invocation template; optionally configure an OS scheduler **only on owner request** and verify it genuinely invokes the authorized runtime. |
| User opted out | No task created. If updating an existing registration, pause it with the host scheduler and verify inactive state. |

For each enabled task, first obtain the actual workspace ID from `onboard.py status`. Customize the appropriate [daily](../templates/daily-task.md) / [weekly](../templates/weekly-task.md) prompt with the expected workspace ID, stable private data path, authorized computer(s) and delivery conversation, and confirmed cadence/timezone. At every run, first execute:

```bash
python3 scripts/onboard.py guard --workspace-id ACTUAL_WORKSPACE_ID
```

A failed guard is a storage or identity blocker, not an empty new vault. Do not run setup or prompt another account's owner; continue only when the expected workspace is recovered.

Read existing tasks first, compare IDs, create or update exactly once, verify enabled status and next run, and only then record actual host evidence. The following is an illustrative shape, not a scheduler response:

```bash
python3 scripts/onboard.py schedule <<'JSON'
{"kind":"daily","status":"created","task_id":"<actual host-returned task ID>","next_run":"<actual timezone-aware ISO timestamp>","verified":true}
JSON
```

Use `kind:"weekly"` for the other task. If host tools are unavailable record `{"kind":"daily","status":"unsupported","reason":"No authorized scheduler available"}`, and similarly for weekly if needed. Disabled schedule is `{"kind":"daily","status":"disabled"}` only where the profile opts out; if an existing task had been registered, verify its inactive state and record `"verified":true,"disposition":"paused"` after pausing, or `"verified":true,"disposition":"removed"` only after verified removal. A paused task keeps its ID for resume/update; only confirmed removal clears it. Older verified disabled receipts with unspecified disposition conservatively retain the ID if available.

Receipts are owner-private **recorded external state**, not a scheduler implementation or a promise a future run will execute. Re-read the actual host state before claiming it is active, especially after restoring a checkpoint or changing timing. Do not guess task IDs, invent next-run times, or register loops that duplicate daily/weekly tasks.

### 6. Confirm actual outcomes

Run `onboard.py status` and `onboard.py doctor`. Present a concise readiness checklist: workspace durable/ID confirmed, topics chosen, number of verified seeds, actual retrieval result, sample delivery, daily and weekly verified receipts or limitations. An unsupported scheduler is a disclosed manual fallback, not an active automation. Explain how to resume pending milestones.

The agent should not silently schedule anything for the owner. The owner can later change interests, delivery cadence, pause or resume tasks without reinitializing the vault. Opt-out is respected. Values and receipts live outside the skill repository.
