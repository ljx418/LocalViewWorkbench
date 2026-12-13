# R2 remaining implementation preparation — not stage activation

Status: DRAFT, source audit at implementation candidate 87e9380f18805437cebc3f17e269f9a92bf8cdf1. Current stage remains V1-M1. This is the single next-stage preparation line, not authority to bypass M1 or a new product PASS. No GPU, services, tests or downloads were run for this audit.

## Existing obligations and actual gaps

| Obligation | Existing authority and reusable owner | Missing production behavior | Required evidence |
|---|---|---|---|
| Owned task listing | contracts/openapi.json GET /api/v1/jobs, V1, limit1–100/default30, cursor; persistent job/attempt in current SQLite | main.py provides only GET by ID. No canonical list route; in-memory legacy analysis and durable segmentation/shot owners must not become inconsistent competing lists | Production API pagination across restart, stable cursor/order and invalid cursor/limit cases; public Job schema unchanged; listing never schedules inference |
| V3 A11 / R31 portability | ADR-28 and V3/R5c plan | Explicitly outside V1/R2; do not implement or count as an R2 blocker | Freeze exact support profile and evidence at V3 Gate0; no second physical machine is required |
| X03 lightweight project exchange | docs14 explicit light-package export; docs17 manifest, path/hash/schema/FK checks; PackageManifest existing schema | No V1 light-package owner/entry point. V0 JSON import and migration backup are not substitutes | Original immutable revisions/provenance preserved, no model or original media in light package; zip-slip/hash/bomb/ID-conflict/disk-failure refusal with no partial publication and existing draft unchanged |
| Current-host snapshot restore (R08/X03) | SQLite backup API can be reused, existing migrations create specific backups | User-visible validated restore and coordinated service quiescence are absent | Consistent local snapshot including WAL state, schema/hash verification, bounded rollback on failure, no active writer/model work, restored references usable; never assert restoring DB restores external files. Cross-directory/user restore is V3 A11/R31 |
| Formal quality and cumulative acceptance | Existing189/29 and Q01/MS fixed obligations | Development two-scene component evidence does not cover fixed corpus or formal cancellation/resource matrix | Freeze actual independent labels/sample hashes and candidate/call budget before checkpoint; retain all failures; independent review and human signature remain necessary |

## Contract conflict to resolve before implementation freeze

`contracts/openapi.json` marks `/api/v1/projects/export` and `/api/v1/projects/import` as **V2**. Their request uses asset IDs/selected media and must not be silently relabelled as the V1 light-package interface. V1 X02/X03 local import/export and current-host SQLite snapshot restore remain; A11 portability moved to V3 under ADR-28. Therefore the V1 implementation packet must explicitly select and record a compatible lightweight entry point (for example the existing trusted local CLI/launcher), reuse the canonical manifest where applicable, and leave V2 full asset-package HTTP routes dormant. This audit does not approve a new API/schema or erase the V1 obligation. Resolve with an additive architecture decision/contract overlay at R2 freeze, not by altering old manifests to make checks green.

## Smallest coherent implementation sequence

1. Freeze one R2 package with exact current-source owner paths and public contracts. Define durable job listing over the existing owner, explicit idle-only package/restore operations, private staging/publish boundaries, ID collision policy and bounded archive limits. Numerical limits still require a justified freeze; none are invented here.
2. Implement task listing and the lightweight package/current-host snapshot owner as one CPU batch. Do not add portable installation, runtime redistribution or cross-directory restore to R2; avoid another general storage framework, migrations unrelated to the missing behavior, or any V2 asset platform.
3. Self-check production entry points and the meaningful failure boundaries; independent review once after the batch, then impact verification. Do not repeat unchanged GPU pipelines merely because CPU package code changed.
4. Seal the current-host dependency/runtime identity needed by the candidate and final fixed-corpus resource budget, then run the formal candidate-bound checkpoint and cumulative gates. V3 alone freezes distribution provenance/licences. Human V1 experience/signature and normal Git push follow only when their requirements are met.

## Recovery and scope

Candidate templates/configs differ between the prior mechanics run3894 and quality trial87e9. Preserve both raw histories and failures; neither supplies an untested R2 result. Current M2/format trial is under read-only independent review and has no automatic model retry. This preparation does not start R2, change execution-control stage, expand the mother authorization, consume private data, alter original files, or change V0–V3 formal completed counts.
# 状态覆盖（CHANGE-PORTABILITY-TO-V3-01）

本文件是未激活的历史准备草案，其中A11、便携运行时、跨目录恢复及发行依赖闭包作为R2交付的表述已被[ADR-28](../../../docs/adr/ADR-28-PORTABILITY-TO-V3.md)覆盖。当前V1 R2只负责本机CLI/项目导入导出、本机备份恢复和累计28项门禁；A11、PORT01与发行可移植性统一由V3/R5c Gate0重新冻结。该草案不得用于派发或判定当前R2。

