# Optional WeChat self-chat source

**Opt-in, owner-operated, Mac path tested in the original private deployment.** This self-chat adapter is not affiliated with Tencent and does not implement WeChat database decryption, account-key extraction, automated login, message sending, security bypass, or privilege escalation. The separate optional [official ClawBot bridge](clawbot.md) uses the owner-authorized official interface.

The optional reader is the independently maintained [wx-cli / wechat-cli](https://github.com/r266-tech/wx-cli). Its setup is different from an ordinary API connection: according to its [security documentation](https://github.com/r266-tech/wx-cli/blob/main/SECURITY.md), initialization can require broad account database access, administrator authorization and storing an admin credential for unattended refresh. The owner must independently decide whether this is acceptable, read the current official setup/security documentation, and complete any authorization themselves. Never ask the user to send a password, key file or raw database. Do not disable SIP or widen system permissions to make this skill work. Use the manual input route if the owner declines or access is blocked.

Once the owner already has a working reader:

1. Confirm which account and exact private chat is the owner's own self-chat. The owner may inspect `wechat-cli --strict-read-only resolve-chat "<self chat display name>"` locally. Have them verify the stable ID of the unique exact **private** match. A group, fuzzy match, contact with a similar name, or unconfirmed ID is not eligible. Do not scan other sessions.
2. Copy `templates/wechat.example.json` into the private `SECOND_BRAIN_HOME/wechat.json`, edit only the CLI path, exact display name, verified stable self-chat ID, and set `owner_confirmed` to true only after explicit owner confirmation. Never put credentials or raw database information into this config.
3. Run `python3 scripts/collect_wechat.py` on the owner's authorized machine. It runs strictly read-only commands for that one chat, verifies both chat identity and each message's scope and sender, removes tracking/auth-like parameters, and saves a private cursor. The initial read is a recent 100-message window, not a complete historical export. Later reads use an incremental cursor; stale/incomplete cursor stops safely.
4. Transfer **only** the generated `public-candidates.json` to the vault machine, using an authorized file transfer or local shared folder. Do not transfer `wechat.json`, cursor files, keys, raw/exported timelines, multimedia paths or private text. On the vault machine, run `python3 scripts/import_candidates.py /path/to/public-candidates.json`.
5. The agent reads public originals, classifies and analyzes, and indexes. Source links may lose access tracking parameters; if stripped links or public originals cannot open, mark them pending and ask for the owner-provided public article or excerpt. Don't infer contents from a card title.
6. If permission, identity or cursor changes, stop the collector; never silently reauthorize, refresh keys or query another chat. If the owner has an unavailable Mac, use the existing backlog and report no synchronization for that check.

The current sanitizer accepts known public WeChat article paths, Xiaohongshu share/note paths, and arXiv links. Sharing cards with a source URL can be discovered without opening a cached image. Plain image OCR, video scraping, and memory-body extraction are deliberately not included.

### Manual input alternative (all platforms)

Put public URLs and titles into the example JSON shape. The source can be a browser share, an email to the owner-authorized assistant, or a manually selected local file. No wx-cli required.

## Local pending queue and reminders

If the owner has enabled an independent half-hour collection schedule, use `scripts/collect_wechat.py` only in that window (or on explicit manual request), and `scripts/wechat_delivery.py list` to inspect private pending candidates. `resolve WRAPPER_ID VERIFIED_PUBLIC_URL` replaces the ordinary official WeChat confirmation-page wrapper with its actually observed public target; opaque tokens never transfer. The `image ID` option checks only already available local files for the precise owner image. Retain blocked candidates and do not bypass permission. `report delivered|filtered|uncertain|blocked_notified ID...` stores actual disposition. Keep the local queue private. Explicit task commands use the separately scoped `scripts/self_chat_reminders.py init` (sets current baseline, imports no history), then `poll` and `ack ID...` after persistent ledger and reply; no extra self-chat polling.
