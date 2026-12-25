# Evidence, retention and temporal knowledge

## Source card schema (standard input)
Use `python3 scripts/knowledge.py add` with JSON on stdin.

```json
{
  "title": "Example article",
  "url": "https://example.org/research",
  "kind": "paper",
  "status": "pending",
  "summary": "",
  "limits": "Public URL only; original not yet read.",
  "topics": {"Research": "candidate topic, needs review"},
  "published": "",
  "provenance": "Owner-selected public link"
}
```

Use `verified` only when the relevant original has been read, with actual evidence and limitations; use `abstract_only` for a genuine limited abstract and distinguish it from full text. Pending cards cannot carry invented summaries. Duplicate canonical URLs get a stable source ID; pending/abstract cards can be upgraded when evidence improves. Use separate source cards for truly separate evidence sources or versions. `source_id` supports a locally managed attachment reference instead of a URL if explicitly authorized. Do not inject credentials or private links into public searches.

Topic links identify the topic and relation; a human-readable topic Markdown note goes under `knowledge/topics`. Query returns source path, evidence status, score, tier, and evidence-linked temporal facts / topic neighbors. Read actual source passages before citing.

## Hindsight-inspired observation consolidation

`python3 scripts/memory_layer.py observe` receives:
```json
{"id":"observation-unique-version-id","topic":"Research","text":"A bounded cross-source conclusion. State what's inference, and how the evidence supports it.","source_ids":["<verified source ID 1>","<verified source ID 2>"]}
```

Every referenced source must exist and be verified. Use a new ID for each revised observation so history remains traceable. `python3 scripts/memory_layer.py render` writes separate Markdown observations with linked original sources. They are synthesized interpretations, not independent evidence; if referenced source status changes they are marked for review.

## Graphiti-inspired temporal claims

`python3 scripts/memory_layer.py claim` receives:
```json
{"id":"fact-v1","subject":"Example system","predicate":"evaluation_protocol","value":"Reported protocol A","scope":"Specific paper version and experimental condition","source_id":"<verified source ID>","valid_from":"2026-01-10"}
```

When supported by a newer verified source for the exact same subject, predicate and scope, add another ID with later `valid_from` and `supersedes:"fact-v1"`. The old claim receives a validity end and transaction-time invalidation, and remains in history. Do not supersede facts referring to different hardware, populations or experimental conditions. A date is not an epistemic proof; choose it only when source metadata supports it.

```sh
python3 scripts/memory_layer.py as-of 2026-01-31
python3 scripts/memory_layer.py as-of 2026-01-31 --known-at 2026-02-01T12:00:00+00:00
python3 scripts/hybrid_search.py search "evaluation protocol" --history --as-of 2026-01-31
```

## Reversible lifecycle, not deletion

Separate evidence status from hot/warm/cold retrieval tiers. Never discard a source merely because it is old. Pinned sources stay hot. Source text and backlinks stay in Markdown; the ledger governs search ranking and remembers changes.

```sh
python3 scripts/memory_layer.py sync
python3 scripts/memory_layer.py status
python3 scripts/memory_layer.py maintain --active Research
# Review the proposal. With existing owner authorization to apply tier changes:
python3 scripts/memory_layer.py maintain --active Research --apply
python3 scripts/memory_layer.py pin <source-id>
python3 scripts/memory_layer.py access <source-id> "Actually cited this evidence"
python3 scripts/memory_layer.py tier <source-id> hot "Owner returned to this research topic"
```

Default heuristic: after 30 days since addition/last meaningful use and outside active topics, hot → warm is proposed; after 90 days and if pending or covered by a verified observation, warm → cold is proposed. These are starting heuristics. Explicit current topic list required for automatic apply; evidence not covered by consolidated observations stays retrievable. A meaningful access raises tier; neither scanning nor indexing artificially raises frequency. Exact matches and historical queries override mild cold penalties. All operations are auditable and reversible without destroying the original. Permanent removal is a separate, explicitly authorized retention operation, not part of this skill.

## Relevance and evaluation

Use local vector + keyword retrieval and source-aware ranking, not an indiscriminate long-context dump. Inspect `mode` for QMD versus FTS fallback, source status and provenance for every conclusion. Related topic matches are leads, not evidence. Evaluate your own known-answer queries (exact paper name, paraphrase, cross-language, historical and cold sources); compare Hit@5, MRR, citation correctness and latency. Use QMD's documented `qmd bench` on an isolated synthetic/consented test corpus as appropriate, not unrelated private data. Never claim accuracy on untested data.

The lightweight design is inspired by Hindsight retain/recall/reflect, Graphiti temporal context graphs and OpenClaw Markdown memory consolidation; it does not install or depend on their services.

## Updated facts: retrieval is not decision correctness

[MERIT v2](https://arxiv.org/html/2609.05441v2) measures tool outcomes: 73% of failed hard-tier retrieval probes acted on the superseded value despite having the current value in context; in 540 paired probes, changing the order of identical chunks from similarity order to chronological order increased task success from 59% to 88% (Table 12). These are external controlled benchmark results, not QMD or this vault's performance.

For questions about revised plans, versions or operational facts, use a separate scoped-resolution step. The current hybrid implementation adds `related_claims` only for source IDs in its top-k results or their derived sources: a high-ranked old excerpt can therefore coexist with a valid claim missing from the response. Empty related claims do not imply there is no known current fact.

- Retrieve source candidates; resolve the actual subject, predicate, and scope. Independently query `memory_layer.py as-of` for the desired valid date; use `--known-at` for transaction-time cutoff. Fetch the matching verified source even if it missed top-k.
- Present current verified fact separately from historical facts and unresolved conflicts. Different scopes never overwrite each other. A late-imported old device snapshot is not a newer decision. A conflict with no supported supersession is not resolved by upload time.
- Refer to the verified task ledger for schedule actions and the reviewed current-work note for recent work progress; do not infer a tool argument solely from a ranked historical note. This policy does not grant permission to execute actions.

### Reproduce a synthetic validation

Use disposable vault and database, never a live owner's data. Create sources A (old Alpha, exact query match), B (current Beta, same subject/predicate/scope, explicitly supersedes A), C (another scope with same short name), and a later-imported copy of A. Make the new source's title less lexically similar. Compare the hybrid top-1 and top-5 results, and the separate ledger as-of result.

1. Current query: B must be selected even if A ranks first or B misses the prompt.
2. Historical date before B's effective date: A is valid.
3. Known-at cutoff before B was recorded: A is the then-known value, even when B became effective earlier.
4. Add an incompatible claim in the same scope without verified supersession: return a conflict, not the newest file.

Measure source recall, scoped resolution and final mock action separately. Reverse excerpt order to isolate selection sensitivity. The diagnostic fixture demonstrates the retrieval coverage limitation; it does not establish measured QMD accuracy, automatic conflict resolution, or model action accuracy. A future retrieval improvement needs these tests plus ordinary search regressions.
