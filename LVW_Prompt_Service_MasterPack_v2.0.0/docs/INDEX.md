# 文档导航与当前权威

- **当前 ComfyUI 信任边界与 A06 范围**：[ADR-30](adr/ADR-30-SHARED-USER-MANAGED-COMFY.md) · [批准记录](../reports/plan-change-a06-shared-comfy-2026-12-08/decision-record.json) · [覆盖层](../reports/plan-change-a06-shared-comfy-2026-12-08/a06-scope-overlay-01.json)

- 本阶段工作量与迁入策略：[ADR-23](adr/ADR-23-ONE-DAY-WORKFLOW-MVP.md)、[docs40第10节](40_LOCAL_ENGINE_ARCHITECTURE.md#10-一agent天迁入mvpadr-23优先于前文长期实施顺序)。最多1 Agent·天、指定Qwen3.5-9B；长期后端可选方向保留。

- 当前执行入口：[流程spec](37_DELIVERY_EFFICIENCY_SPEC.md)、[实施路线](38_EXECUTION_PLAN_REFRESH.md)、[唯一坐标](../plans/execution-control.json)。
- 产品范围/合同：docs00–04、contracts与plans canonical；V2增量设计见docs33–35，业务未激活。
- 全阶段大纲和历史覆盖：[docs24](24_EXECUTION_MASTER_PLAN.md)。章节中的旧快照不替代当前坐标。
- 原流程改版及依赖审计：[docs36](36_DELIVERY_WORKFLOW_REBASELINE.md)；当前效率增量由ADR-17/docs37补充。
- 决策依据：[ADR-17](adr/ADR-17-DELIVERY-EFFICIENCY.md)及其引用的ADR-16/15。
- 历史阶段packet、失败与签署保留原文；过程大目录的归档索引见[archives](../archives/README.md)，复现前按路径/哈希恢复。
- FULL_SPEC从全部docs生成，只是汇编，不是第二份可编辑权威。

- 最新能力收束设计：[docs39](39_VISUAL_UNDERSTANDING_CONVERGENCE.md)、[ADR-18](adr/ADR-18-VISUAL-UNDERSTANDING-CONVERGENCE.md)、[候选执行切片](../plans/candidates/visual-convergence/plan.json)。仅设计，不替代当前坐标/冻结门禁。

- 目标调整历史与验证负担复盘（动作优先解释已由ADR-18修订3纠正）：[本轮记录](../reports/visual-convergence-2026-11-22/action-priority-and-validation-review.md)；docs39和docs37为现有文档增量，不新增平行制度。

- [ADR-19：个人MVP优先与短反馈闭环](adr/ADR-19-PERSONAL-MVP-DELIVERY.md)：实现者有界自检、实际入口Oracle、依赖拆分、集中验证及暂停边界；并入docs37/38和现有机器spec。

- 早期多引擎候选设计：[docs40](40_LOCAL_ENGINE_ARCHITECTURE.md)、[ADR-22](adr/ADR-22-LOCAL-ENGINE-ADAPTERS.md)、[候选设计](../plans/candidates/local-engines/design.json)。其“V1 Ollama/Comfy可选”路线已被ADR-25覆盖；V1/V2以Comfy为主路线，Ollama禁选并暂停至V3。

- [ADR-25：Comfy默认、Ollama兼容移至V3](adr/ADR-25-COMFY-PRIMARY-OLLAMA-V3.md)

- [ADR-27：用户管理本机依赖](adr/ADR-27-USER-MANAGED-LOCAL-DEPENDENCIES.md) · [包级依赖清单与本机 Agent 安装指引](41_LOCAL_DEPENDENCY_SETUP.md)

- [ADR-28：可移植发行与跨目录恢复延至V3](adr/ADR-28-PORTABILITY-TO-V3.md) · [计划覆盖层](../plans/portability-deferral-v3.json) · [变更记录](../reports/plan-change-portability-v3-2026-12-03/decision-record.json)
- **当前交付优先级：个人视频反推MVP**：[ADR-29](adr/ADR-29-PERSONAL-VIDEO-MVP-PLAN.md)、[机器计划](../plans/personal-video-mvp-roadmap.json)、[计划重基线记录](../reports/plan-rebaseline-2026-12-04/decision-record.md)。不扩建个人MVP的Harness；正式V0.2/V1分母与旧证据仍保留。
