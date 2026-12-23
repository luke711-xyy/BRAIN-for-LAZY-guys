# Discussion memory: from questions to reusable knowledge

A useful follow-up question can be more valuable than another article. With the owner's preference enabled, distill a materially useful discussion after comparing its evidence. Do **not** archive every message, raw conversation transcript, or private project detail unrelated to the question.

Use a stable, nonpersonal ID and submit structured JSON to the discussion command:

```sh
python3 scripts/discussion.py draft sample-discussion < your-discussion.json
```

```json
{
  "question": "What is the tradeoff between these two approaches?",
  "topics": ["Research"],
  "entries": [
    {"type": "inference", "text": "A proposed interpretation", "source_ids": []},
    {"type": "hypothesis", "text": "A measurable prediction to test"},
    {"type": "open_question", "text": "What evidence would change the interpretation?"}
  ]
}
```

Types: `verified_fact` requires real verified source IDs from the vault; `inference`, `hypothesis`, `open_question` and `user_preference` are explicitly distinct. A source association does not prove the inference. Do not store intimate personal facts or raw project data unless explicitly relevant and approved.

- Draft stays out of ordinary hybrid retrieval. Discuss the actual idea with the owner first.
- Only on actual owner confirmation of the current draft: `discussion.py confirm ID` with JSON `{"confirmed_by_owner":true,"owner_feedback":"concise record of actual confirmation"}`. A question, silence, or agent enthusiasm is not confirmation.
- `revise ID` accepts a complete new draft and resets confirmation; `withdraw ID` accepts `{"reason":"actual reason"}`. No silent overwrite of historical versions.
- `show ID`, optionally `--version N`, exposes history; `render` rebuilds Markdown projection.
- Confirmed discussions are searchable as discussion, not as primary evidence. Always trace individual cited facts back to their sources. Revisit unsupported or withdrawn conclusions and don't promote hypotheses to facts.
- Backup includes the intentional private history and Markdown projection, excluding raw chat and credentials. Daily/weekly reports can highlight new owner-confirmed insights, open questions, and contrary evidence without repeating chat transcripts.
