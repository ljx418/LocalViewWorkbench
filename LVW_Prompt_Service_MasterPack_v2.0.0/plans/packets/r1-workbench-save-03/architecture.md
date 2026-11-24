# Architecture/owner clarification within ADR20–21 and private overlayv2

No public contract/DDL/migration/version change. This packet repairs existing lossless source/history/storage/export obligations. Use small production-wired functions, not an App or persistence rewrite.

## WB15 — destination identity determines source intent

Active context.capture is the trusted selected source; context.intent may be a manual CONTINUATION for an existing PUT. A NEW-document copy cannot clone that continuation intent. A small current-copy conversion preserves six editor strings, full spec/mode/title/media/capture, clears destination/ETag/head/pending operation, and derives a fresh explicit model intent from capture.run+origin when present, otherwise manual. Existing restoredIntent can be reused where its semantics match. Live unsaved adoption and offline stored capture both remain supported; source-less manual history stays source-less. POST server verifies IDs and rebases its local adopted base; browser never supplies raw/job/capture. Original document remains untouched by copy.

## WB16 — exact immutable revision is canonical read authority

Keep WorkbenchService as unique source resolver owner and ShotService's existing injected resolver. For a restored model_adopted revision, resolve the verified immutable snapshot of THAT revision and check its shot identity, rather than finding only a capture whose origin_revision_id equals the new revision. Preserve original origin/raw/parent chain and old snapshots. Keep existing canonical manual/no-workbench behavior; no source column, second resolver implementation, implicit feature install or model call on read. If fallback for historical adopted bases is necessary, it must remain scoped/verified and tolerate absence of the optional feature without a database write. Test canonical GET and workbench detail/history for the same newly restored model-adopted revision.

## WB17 — bind every history action to its document and generation

All user history actions, including “加载更多版本”, obey the same canSwitchDocument rule in BOTH control and handler. Capture the exact target ID and context generation together before the request; publish only while that binding still belongs to the live document/history owner. Do not read an old target with a newer generation, and do not compare an obsolete React closure as if it were current context. Use a small ref/token helper if needed. A late A page cannot append under B, retarget B history or replace B's draft; failed Open preserves the existing usable context. Retain normal pagination, dirty protection, ordinary typing and existing cancellation epoch guards.

## WB18 — SQLite identifier namespace is ASCII case-insensitive

Admission must detect all reserved feature names under SQLite's ASCII identifier comparison, including mixed-case view/index/trigger collisions, BEFORE WAL/core/feature writes. Use SQLite NOCASE/lower or equivalent ASCII normalization consistently for namespace/metadata lookup, preserving original names for diagnostics. Keep full frozen DDL/body/constraint checks; do not accept a wrong-kind object, repair/drop/rebuild it or weaken strict feature validation. No blanket Unicode folding or migration.

## WB19 — validate the runtime core invariants relied on by repositories

Retain columns/version/immutable-trigger validation and add a fixed explicit whitelist derived from current CORE_SCHEMA/PRIVATE_SCHEMA: PKs schema_version(version), media_ref(id), shot(id), prompt_revision(id), media_blob(media_ref_id), idempotency_record(scope,key); exact nonpartial prompt_revision.idempotency_key uniqueness; FKs shot.media_ref_id→media_ref.id, prompt_revision.shot_id→shot.id, prompt_revision.parent_id→prompt_revision.id, media_blob.media_ref_id→media_ref.id. Validate with read-only PRAGMA metadata (ordered PK columns and exact FK identities; no broad new schema engine). Quote/bind metadata-derived index names safely. A composite/partial unique index is not equivalent to the required individual uniqueness. All these invariants already exist in frozen runtime DDL; do not change DDL, version or legitimate existing data. Malformed admission leaves full DB hash/journal/schema/data unchanged and reports stable failure; never silently repair it.

## WB20 — one effective canonical tag conversion

Keep raw editor text verbatim and the existing manual comma-edit behavior. Unified JSON outputs.tags must come from the ACTIVE canonical base when its displayed tag text is untouched, matching specFor/server behavior, not independently re-splitting it. Wire the full active base into the exporter; a compatible optional argument/helper is allowed, while legacy two-argument asJson callers and schema lvw.unified.export/1 remain usable. Manual/history/reopened contexts need their own base; never prefer saved head or another run. Genuine tag edits still use existing separation. No extra model/translation call, format change or rewriting old raw/exports.
