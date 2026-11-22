# WORKFLOW: Stage Batch Lifecycle

版本：1.1.0
日期：2026-11-15
状态：Approved governance only; product acceptance separate

## Actors and prerequisites

门禁负责人冻结 Stage；实现负责人实现；可信执行器运行确定性检查；隔离审查者复算；人类授权高风险动作并签署体验。开始前必须存在基准候选、产品权威、固定分母、Stage Packet manifest 和单 owner Workpack。

## Workflow tree

1. **Freeze**：校验 packet、owner、范围、合同、分母、Oracle、预算和授权。
   - 缺字段或 hash 漂移：`NO_GO`，无实现副作用。
   - 需要高风险动作：`WAIT_AUTH`，不得启动该动作。
2. **Dispatch**：只把依赖满足、资源隔离、预算可用的 Workpack 置为 `READY`。
   - worktree/端口/数据库冲突：保持 `BLOCKED`，释放已取得的锁。
3. **Implement**：owner 在隔离候选中修改，定向自检，生成 `READY_FOR_REVIEW` 收据。
   - 两次同路线无新证据：停止并交接。
   - 合同、分母或授权变化：立即停止，返回 Freeze。
4. **Automated acceptance**：可信执行器绑定候选、规格和验收 hash，运行固定集合。
   - 任一 fail/blocked/skipped/not-run：不进入 PASS，普通缺陷返回 Implement。
   - 预算耗尽：`WAIT_BUDGET`，不改变分母。
5. **Independent review**：隔离审查者从公共入口复算生产路径、负例、终态和清理。
   - Fatal/Major：`CHANGES_REQUIRED`，一次性纠偏包返回 Implement。
   - 审查环境无效：`BLOCKED`，保留原始诊断。
6. **Gate decision**：门禁负责人核对候选、CI、独立审查、风险和必要签署。
   - 全满足：Stage `PASS`。
   - 已证实阻断缺陷：`NO_GO`。
   - 外部前置缺失：`BLOCKED`。
   - 缺预算/授权：`WAIT_BUDGET/WAIT_AUTH`。
7. **Closeout**：封存不可变收据、更新当前坐标和指标；只释放下一 Stage 的规划或已授权动作。

## Handoff contract

输入：冻结 packet manifest、candidate SHA、acceptance hash、gate version。成功输出：结构化收据和裁决。失败输出必须含稳定状态、可复现证据、retryable、下一 owner 和精确停止原因。任何超时都视为未验证，不计 PASS。

## Cleanup inventory

| Resource | Owner | Failure cleanup |
|---|---|---|
| worktree | dispatcher | 保留有价值差异；明确归档后再回收 |
| port/process | Workpack owner | 只清理由本轮 PID/owner marker 证明的资源 |
| test DB/temp/profile | Workpack owner | finally 清理并生成证明 |
| external/private run | human-authorized owner | 按授权预算停止、脱敏、撤销临时凭据 |
| evidence | trusted executor | 保留失败原始记录，不改写为正例 |

## Test cases

| Case | Expected |
|---|---|
| 完整冻结 packet | verifier PASS，仅代表治理就绪 |
| 删除一个固定验收 ID | verifier FAIL |
| implementer 与 reviewer 同会话 | verifier FAIL |
| skipped 被计为 PASS | verifier FAIL |
| 缺预算 | WAIT_BUDGET，不降低分母 |
| 缺外部授权 | WAIT_AUTH，不启动外部动作 |
| 候选改变而沿用旧 evidence SHA | verifier FAIL |

## 2026-10-27 历史假设（非当前坐标）

- 当前仓库没有产品实现和首个 Git commit；并行 worktree 只定义规则，尚不可执行。
- 当前只验证治理 packet 与负例拒绝能力，未连接 Windows/Comfy/Ollama/GPU。
- 独立审查尚未发生，因此状态保持 Review，不能升级为 Approved。

## 2026-11-15 当前执行增量

按ADR-16/docs36在Implement内加入受控定向计划封存→真实定向反馈→实现收据→集中独审。辅助诊断按机器政策条件评估，不影响正式固定集合。当前已有产品与Git历史，以上“无首个commit/无产品实现”仅为初始历史记录；当前权威只读execution-control。

## ADR-17效率增量（当前生效）

执行[机器spec](delivery-efficiency.spec.json)与[docs37](../../docs/37_DELIVERY_EFFICIENCY_SPEC.md)：先冻结失败交接协议与Oracle，集中纠偏；实现恢复ClaudeCode，首次429立即停止；按影响复验；历史产物无损归档，未知材料先保留。正式出门门限不变。

## ADR-19个人MVP增量（当前生效）

Freeze必须区分个人MVP切片和完整V1出口，列必要依赖与后移义务归属，禁止隐式跳Stage或把无关工具/打包当体验前置。后续Implement包默认包含经root ACK的有界CPU自检，不自动升级旧SOURCE_ONLY包。先驱动实际入口健康闭环，再证明关键失败/取消/清理；不能用helper绿替代。实现者读取失败自行迭代，root集中按影响复验，Stage集中独审。交接只给当前packet、未关闭义务表及证据索引。详见[ADR-19](../../docs/adr/ADR-19-PERSONAL-MVP-DELIVERY.md)；暂停/额度恢复条件仍以唯一坐标和用户指令为准。
