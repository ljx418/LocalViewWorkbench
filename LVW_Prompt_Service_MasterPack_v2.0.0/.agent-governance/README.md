# LVW Agent Governance

版本：1.0.4（2026-12-13 治理修订）

本目录把多项目、多 Agent 协作规则接入现有 MasterPack。它只管理“谁可以做什么、候选如何绑定、证据如何生成、Stage 如何裁决”，不复制或改写产品权威。

## 权威顺序

1. 用户当前明确授权。
2. `docs/00_POSITION_AND_ADR.md` 与批准的 ADR。
3. `contracts/`、`plans/requirements.json`、`plans/acceptance_cases.json`、`plans/release_gates.json`。
4. 当前冻结的 `.agent-governance/stages/<stage-id>/`。
5. 本目录的通用治理规则与模板。
6. `legacy/`，只读历史。

冲突不得静默覆盖。公共合同、固定分母、阈值或角色权限变化必须新建变更记录，由门禁负责人裁决并重新冻结 Stage Packet。

## 文件关系

- `roles.md`：角色、权限和四权分离。
- `routing-policy.md`：任务路由、预算和升级。
- `stage-gates.md`：Stage、Workpack、候选和门禁状态机。
- `parallel-execution.md`：跨项目队列、worktree 与资源隔离。
- 当前最多 3 个活跃 Agent（含主控）和 3 个子工作树；同 Stage 可并行 2 个路径互不重叠的实现 Workpack，或 1 个实现者与 1 个独审者并行。两实现槽都占用时，独审在名额释放后接棒。详见 `parallel-execution.md#2026-12-08-当前生效自适应派发双实现槽与可确认事件接续治理修订-101`。
- `anti-false-green.md`：生产路径、证据和反假绿规则。
- `workflows/`：阶段生命周期的可测试工作流规范。
- `templates/`：可复用交接、收据、审查和裁决模板。
- `stages/V0-S0/`：首个真实 Stage Packet；当前只冻结流程，未执行目标机验收。
- `runtime/`：可变队列、收据和指标的接口说明；实际运行数据默认不提交源码仓库。
- `project-registry.json`：跨项目调度的项目入口；这里只登记LVW，不扫描或接管其他项目。
- `plans/execution-control.json`：唯一当前坐标。
- `tools/verify_governance.py`：确定性制度校验和反假绿负例自测。

## 固定状态边界

产品用例继续只使用 `NOT_RUN/PASS/FAIL/BLOCKED`。执行调度使用 `DRAFT/READY/RUNNING/READY_FOR_REVIEW/CHANGES_REQUIRED/VERIFIED`。Stage 裁决使用 `PASS/NO_GO/BLOCKED/WAIT_BUDGET/WAIT_AUTH`。三类状态不得互相冒充。

## 最小闭环

```text
冻结 Stage Packet
-> 派生 Workpack
-> 隔离实现
-> 实现收据
-> 受控自动验收
-> 隔离独立复算
-> Codex 门禁裁决
-> 必要的人类签署
```

运行：

```bash
python3 tools/verify_governance.py
python3 tools/verify_governance.py --self-test
```

两条命令只验证制度结构和负例拒绝能力，不是 LVW 产品验收。

## 2026-11-15 已批准流程增量

[ADR-16](../docs/adr/ADR-16-DELIVERY-FLOW.md)、[执行说明](../docs/36_DELIVERY_WORKFLOW_REBASELINE.md)和[机器政策](../plans/v1-delivery-workflow.json)接入本治理。历史冻结包保持，未来候选按新组件packet。状态/完成度仍由execution-control决定；政策结构通过不等于产品或流程效果已验收。

交付流程增量检查：`python3 -B tools/verify_delivery_workflow.py --self-test`，只验证制度结构与反误降级资格负例，不是产品验收。

## 已批准效率增量

[流程spec](workflows/delivery-efficiency.spec.json)与[docs37](../docs/37_DELIVERY_EFFICIENCY_SPEC.md)固化ADR-17；执行路线见[docs38](../docs/38_EXECUTION_PLAN_REFRESH.md)。旧ADR-16硬约束及唯一坐标保留。

[ADR-19](../docs/adr/ADR-19-PERSONAL-MVP-DELIVERY.md)将个人MVP优先、实现者有界自检、实际入口成功/失败Oracle、集中验证及精确依赖拆分合并到同一spec的`personal_mvp_delivery`。派生Agent必须读取；不自动升级SOURCE_ONLY或恢复暂停任务。校验：`python3 -B tools/verify_delivery_efficiency.py --self-test`，仅证明制度/路线一致，不是产品验收。

2026-12-08 用户再次要求尽早派发、同阶段并行开发和长程接续，治理修订 1.0.1 已落在 `parallel-execution.md` 与流程 spec 的 `adaptive_dispatch_and_parallelism_2026_12_08_v2`。新任务优先 Claude Code；现有 Codex V1 授权仍可按原范围使用。三个活跃 Agent / 三个子工作树的上限不变。Orca 自动事件唤醒只在当前 Run 通道确认后承诺；空闲不会持续推理，也不声称具体 token 成本。

同日的修订 1.0.2 基于实际 A13/Gate0 并行观察补充任务节奏：一个 Agent 一个明确交付物，只读盘点按冻结问题和指定权威文件收敛，首次发现实质阻断先交检查点；不设 Agent 小时硬上限。见 `parallel-execution.md` 当前生效段与 `delivery-efficiency.spec.json#adaptive_dispatch_and_parallelism_2026_12_08_v2.task_pacing`。此补充不提升并发上限，也不改变产品门槛。

修订 1.0.3 将阻塞限制在对应 Workpack/其依赖上，协调者继续同 Stage 中不依赖该阻塞的就绪工作；将长程任务落为 Orca Run + 小型 Task DAG，并要求只有确认具体事件类型已送达才依赖事件接续；独审发现 Major/Fatal 时先核验原 Workpack 授权和纠偏额度，review-response 不得被误算为第二份纠偏额度。worker 的任务完成不自动释放下游门禁。规范：`workflows/delivery-efficiency.spec.json#goal_continuation_and_blocker_isolation_2026_12_08_v1`。

2026-12-13 用户要求在 Codex 额度紧张期间优先安排 ClaudeCode CLI 执行具体实现、仓库调查和定向验证。修订 1.0.4 已同步至 `parallel-execution.md`、`roles.md`、`routing-policy.md`、`AGENTS.md` 与流程 spec。Codex 既有 V1 实现授权保留为范围许可，不再作为默认路由或 Claude 429 后自动接手依据；Claude 首次 429/审批拒绝时保存原始交接并停止，Codex 额度紧张时不自动代做。该修订不改变 Stage、产品分母、质量阈值、运行预算或模型授权。
