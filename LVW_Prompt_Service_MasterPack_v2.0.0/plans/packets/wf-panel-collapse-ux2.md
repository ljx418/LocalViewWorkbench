# UX2 small presentation follow-up — collapsible environment panel

User requests clicking the panel top to expand/collapse so the large control area is not permanently visible. Baseline b076327c77344c5dbcdd87c00875d328b9e3a82b is integrated machine/independent verified, user experience pending. Same R1/UX2 overlay and existing owner, no new product Stage/mainline or model/budget reset.

Implement ONLY a disclosure wrapper and styling:
- Default collapsed on a new page. Compact full-width clickable title row keeps 本地模型环境, selected environment and current Chinese status visible, plus 展开/收起 indication/chevron. No engine tabs or duplicate selector.
- Clicking title toggles; keyboard Enter/Space supported and expanded state accessible. Prefer native details/summary (no nested buttons), or minimal aria-expanded/aria-controls button with explicit hidden body styling.
- Keep config fields, three actions and advanced/details mounted inside the disclosure; collapse hides them without clearing fields, results, manual draft, or stopping poll/tasks/cancellation tracking. Do NOT use conditional render/unmount. No automatic process/service/model/resource action when toggling; never interpret 收起 as断开 or释放资源.
- If a provider-scoped action/metadata error exists, collapsed row may show a small 有提示 badge derived from EXISTING feedback; do not add a new feedback owner. Do not force re-open from background polling. No localStorage/permanent preference/config for this tiny change.
- Compact desktop/mobile390, no overflow, existing page style. Existing summary/helper APIs and every reviewed observation/connection/analysis guard remain untouched.

Allowed ONLY lvw/frontend/src/App.tsx JSX/one local disclosure state if necessary, styles.css, built dist and reports/unified-environment-ux2/collapse-01/implementation. No changes to api/types/enginePreview helpers/EnginePreview/job/runtime/backend/SQL/models/contracts, no main repo writes. Do not refactor previous logic.

This is reversible low-impact UI: no new unit tests that mirror markup, no full test/model matrix, no new toolkit. Existing typecheck/build sufficient for implementation; root later does one bounded zero-model actual DOM check (default collapsed, click/keyboard, mounted identity/typed config/manual draft retained,390px) and tiny isolated source-diff review. Initial dispatch SOURCE+CPU only: no services/browser/real endpoints/model/GPU/download/install. Target<=8active minutes, one commit plus concise raw command receipt/clock, READY_FOR_REVIEW. Old failures/closed findings preserved. First429/approval refusal stops; no provider/harness/root takeover.
