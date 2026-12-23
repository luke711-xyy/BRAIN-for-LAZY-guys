# Setup and failure modes

Troubleshoot based on the actual failing layer. Do not disable privacy protections, switch accounts, bypass challenges or create replacement data simply to make a test pass.

| Symptom / warning | What it means and what to do |
|---|---|
| Installed skill but nothing happened | A clone/import is not execution. Invoke the skill, then check `onboard.py status`. The host Agent must conduct the interview, research, send a sample, and separately call supported scheduling tools. |
| Host says daily reports are configured but no task ID/next run exists | This is a plan, not a live scheduler. Find/create/update the actual authorized host task and read back the next scheduled time before recording a receipt. If unavailable, clearly offer manual mode. |
| Cloud storage missing, empty directory on resume, different workspace ID | Stop writes and collection. Do not run setup. Check environment identity/mount status; verify a private checkpoint, then recover into a separate location and confirm the recovered workspace ID. See recovery guide. |
| Machine is offline | Collection can't be verified; keep prior checkpoint and process existing backlog. Do not claim zero new messages. |
| wx-cli binary installed, strict query reports `key config is missing` | The reader is installed but its owner-controlled local data setup did not complete. Don't inspect credentials or run initialization automatically. Ask for a redacted local error/result; refer to official setup/security docs. |
| wx-cli initialization reports `operation not permitted` reading app data | A local app/data privacy permission is blocking access. It is not proof that the database doesn't exist. The owner should review exact requested normal OS permissions and decide whether they accept the tool's broad access model. Do not grant broad permissions or disable privacy protections, do not rerun privileged setup on the owner's behalf. |
| No password window after an attempted setup | No visible dialog does not prove initialization worked; the local tool may have stopped early or previously cached authorization. Verify only a scoped strict-read-only query. Never ask for a password, key or unredacted logs. |
| Multiple self-chat names matched | Stop; only a user-confirmed stable self-chat ID and unique exact private match are eligible. Don't select a fuzzy group or scan contact/chat data. |
| Cursor stale or incomplete | Do not advance or reset silently. Keep the old state and report scope/continuity issue; only rebaseline the bounded owner self-chat after owner confirms the gap handling. |
| Article opens to blank/403/sign-in/verification | Mark pending or only verified abstract as appropriate. Try a normal authorized public browser or original publisher/official project link. Do not bypass block/security warning or mislabel related research as the article. |
| Ordinary image has no link metadata or original hasn't been downloaded | The collector only accepts structural public URL cards and URL text; use a user-supplied screenshot or explicit excerpt separately. It intentionally excludes raw media/cache scraping and unrequested OCR. |
| `npm ENOENT` on the home cache or permission error | Use the private writable workspace/runtime configured by the setup script; verify the host has Node≥22 and npm and enough disk. No insecure install commands or system-wide credential sharing needed. |
| QMD installed but model/index missing | Package installation is not a working search. First refresh downloads local multilingual embeddings and may take several minutes on CPU. Run a known-answer natural-language query and check `mode`/source; tell the owner if fallback is lexical only. |
| Exact keywords work; Chinese paraphrases return nothing | The original FTS is lexical. Local multilingual QMD embedding improves cross-language recall; benchmark real queries including aliases, exact IDs, cold archive and versions. Do not claim general 100% accuracy from a small test. |
| QMD query returns report or setup notes rather than primary evidence | Exclude operational summaries and reports from the evidence projection; use topic neighbors as leads, compare to original source cards, and apply controlled ranking. |
| Sample report is shown but not stored / no citations | Before marking delivered, save a sample Markdown report with real source IDs or URLs under `vault/reports/sample`; send via a verified private delivery tool. |
| Need to move to a different computer | Export a private checkpoint including vault and lifecycle ledger to an independently durable owner-approved destination. Restore into a new empty private workspace, verify ID/manifest, rebind actual scheduled tasks, rebuild QMD. Do not copy wx-cli keys, raw chat or cursor to a public repo. |

## Security boundaries

The optional reader can have wider technical access than the skill's self-chat policy. The adapter caps its own behavior by confirmed self-chat ID, strict read-only mode, per-record scope and public-link whitelisting; this is not an OS sandbox granting access to only one WeChat conversation. The owner retains control over third-party installation and local authorizations; no automatic re-authorization or account-key refresh is performed here. Only private sanitized candidate files move between devices.

The code repo contains no user workspace, private backup, tokens, secrets or actual user conversation data.

## Public article access is a separate stage

Reading structured public URLs from a self-chat does not guarantee the publisher will serve article bodies. Prefer a previously successful, owner-authorized normal browser environment when available; make one normal opening and record which environment was used, date, article, and observed page outcome (body read, network error, security check, sign-in, unavailable). Distinguish browser/provider safety refusal from publisher verification, rather than treating every failure as the same HTTP denial. The earlier success of one article is not proof of universal access. If blocked, use public primary sources separately and retain the original post as pending; do not automate challenge evasion or claim the related source is the original article. Avoid rapid repeated attempts, retry only on a meaningful change or later configured review.
