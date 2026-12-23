# Private backup and recovery

The Markdown vault is authoritative, but that does not make an arbitrary cloud scratch filesystem durable. A provisioned machine or shared directory can be replaced, become temporarily unavailable, or lose its mount. A derived QMD index is not a backup of original evidence. The identity guard detects a missing or mismatched registered workspace instead of silently starting over.

## Choose durable storage during onboarding

- Keep the live data directory separate from the skill code checkout. Confirm where it persists between agent sessions and machine resets.
- Agree on an independent private backup location, e.g. a durable encrypted storage folder, an owner-controlled private file service, or the host's approved private Library transfer capability. Do not put archives into a public GitHub repository. The same ephemeral disk is not independent backup.
- Back up after substantive ingestion/maintenance and alongside weekly reporting, according to owner-approved storage and cadence. A local archive that has not actually been transferred to durable storage is not an off-host backup. Verify remote receipt if transferred. This tool never uploads on its own.
- While unapproved or unavailable, tell the owner that off-host backup is not configured; do not claim their data is safe against disk loss.

## Create and verify

```sh
# Parent directory must be owner controlled and writable.
python3 scripts/backup.py create --output /path/to/private-durable-storage/brain-YYYY-MM-DD.zip
python3 scripts/backup.py verify --archive /path/to/private-durable-storage/brain-YYYY-MM-DD.zip
```

The ZIP contains the complete user vault files, settings, workspace identity, onboarding/registration receipt state and a consistent SQLite ledger copy if present. It includes a per-file SHA-256 manifest. It excludes the WeChat config/cursor, raw chats, third-party credentials, QMD derived index/models and installed runtime.

**The archive has private knowledge and is not encrypted by the script**. Use appropriate owner-managed storage protections; never upload to an unauthorized service or commit it to source control. Copy archives only to a specified trusted destination, then verify the saved copy. Keep older versions according to the owner's retention choice.

## Restore without clobbering

When the expected path or workspace disappears:

1. Stop ingestion, research writes and automations against that path. Do not create an empty replacement.
2. Check the actual environment and mount. Locate the last verified checkpoint and compare its workspace ID and timestamp. Clearly state the possible data gap since that checkpoint.
3. Restore to a **new/empty** location, not an existing live vault.

```sh
python3 scripts/backup.py restore --archive /path/to/private-checkpoint.zip --target /path/to/recovered-brain
export SECOND_BRAIN_HOME=/path/to/recovered-brain
python3 scripts/onboard.py guard --workspace-id <recorded-workspace-id>
python3 scripts/knowledge.py stats
python3 scripts/memory_layer.py status
python3 scripts/setup.py --with-qmd # optional: only if rebuilding the runtime is authorized
python3 scripts/hybrid_search.py refresh
```

4. Verify expected sources and real retrieval (including archived/history), compare the recovery timestamp and reconcile an owner-selected candidate backlog. If a source or report is missing, identify it; never simulate a successful restoration.
5. Check existing scheduler task IDs in restored onboarding receipts. Restored created tasks are marked **needs_reverify**; update the real host registrations to the new workspace/path after confirmation, don't create duplicates. Confirm the owner-approved destination.
6. Take another independent verified checkpoint. Restore does not execute an archive, change credentials, reconfigure WeChat, or start external tasks.

Path traversal, archive symlinks, member/checksum mismatch and nonempty destination are rejected. Keep current runtime data and private backups out of GitHub.

## Lessons from a real cloud-workspace recovery

A shared directory can disappear even when the cloud computer connection is healthy. Do not confuse the mount with a third-party cloud drive, and do not infer deletion just because the path no longer exists. A fresh empty directory at the old location is particularly dangerous: ingestion and scheduled reports might appear successful while writing into a new knowledge base.

**Recommended operating protocol for a host with private versioned file storage (for example, an agent's private Library):**

1. Keep the archive's stable storage handle and the verified workspace ID in both manual workflow and scheduler configuration. Keep version/last receipt as state, not in public code.
2. On each wake, verify the real environment and expected workspace. Retrieve the latest durable checkpoint into an isolated destination when local continuity is uncertain. Validate scope, manifest, SHA256 and ZIP integrity. Compare before using an existing local copy; preserve any uncheckpointed work rather than overwriting.
3. Reconstruct missing increments only from retained source records and verified reports. Label reconstructed knowledge separately; a recovered count does not demonstrate byte-identical recovery. Retain original checkpoints, source references and evidence status; mark inaccessible content pending. If the original mount returns, compare and reconcile both copies before choosing the authoritative path.
4. After any material write (new sources, discussion edits, lifecycle updates, reports), create a verified checkpoint and transfer it to the approved private store. If supported, update one stable file with **expected current version** and keep version history. A concurrent update is a conflict to resolve, not a reason to blindly overwrite. A failed transfer is locally saved but not durably committed; do not report it as such.
5. Prove off-host recovery by downloading the stored copy to an isolated temporary directory, comparing the archive checksum, restoring it and checking actual note/source counts and evidence records. A successful upload alone is not a restore test.
6. Rebuild derived QMD indexes from the restored authoritative notes. Run both an exact title and a meaningful natural-language query with an expected source, verify actual hybrid mode and report FTS fallback if only lexical search works. No need to back up large model files.
7. Update the existing scheduler registrations with the storage/resume protocol and actual workspace ID; verify the unchanged cadence and next runs. Manual and scheduled work must follow the same guard and checkpoint protocol.

This procedure is host-neutral; the skill does not assume access to a specific cloud disk, remote Library, account or mounting service. If a host cannot offer independent private versioned storage, use a user-approved durable destination and report the limitation. Never publish a real vault, archive, private file handle, recovery report, user identity, or raw chat in the public repository.
