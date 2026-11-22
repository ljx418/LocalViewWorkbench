# Workpack Template

```yaml
project_id:
stage_id:
workpack_id:
objective:
depends_on: []
implementation_owner:
allowed_paths: []
forbidden_paths: []
public_contract_change: none
acceptance_ids: []
commands: []
oracles: []
negative_cases: []
resource_locks: []
budget:
  currency:
  max_amount:
  max_retries: 2
evidence_required: []
stop_conditions: []
completion_state: READY_FOR_REVIEW
```

实现者只能修改冻结范围。需要改变公共合同、验收分母、阈值或所有权时立即停止并提交变更请求。

ClaudeCode任务必须附带的停止条件：首次HTTP 429立即停止并报告WAIT_BUDGET，保存真实错误和候选状态；禁止自动重试、改路由或由Codex接手。只有用户针对本次中断明确授权Codex接手后，才可在新记录的有限范围内恢复实现。完整规则见[模型路由与预算政策](../routing-policy.md)。

## Agent 生命周期（派生前与收尾必填）

- 精确工作区/dispatch/终端：
- 派生前容量检查命令、退出码与快照（单空间1、项目3，未知占槽）：
- 当前唯一实现/审查责任人：
- 前任归档及物理退出证明（替换时）：
- 本子阶段完成后的输出归档、worker-release/close收据：
- 未回收窗口及原因/下一动作：

默认不keep-open，当前执行窗口可见；不能用改名/新任务绕过容量。FIRST429立即停止规则见routing-policy.md。

## 验证命令与边界（执行前冻结）

- 精确argv/选中nodeids、候选/guard源码hash、预算与日志位置：
- guard先于候选/pytest插件导入的证明与禁止的子进程/网络/SQLite行为：
- 额外兼容回归是否允许及对应主控ACK（缺失即禁止）：
- 真实动作计数与被拒尝试分开；counter之外辅助动作单列，不以旧counter不变宣称零动作。

## ADR-16 新执行包补充字段

- 义务层级：生产 / 夹具 / 必需证据 / 辅助附加诊断；对应硬阻断条件。
- 设计、离线编码、本机运行、正式出门前置分别列出，不用一个depends_on泛化所有动作。
- 首次受控定向反馈的精确计划及root ACK；正式固定集合checkpoint保持独立。
- Minor资格事实、独立审查、技术债owner及退出条件；未知保持阻断。
- 可引用的未变Git/blob/hash/已审范围；本轮必须重新验证的共享影响。
- 两轮无门禁推进后的范围/架构/Oracle复核点。

## ADR-19 个人MVP与短反馈（新派发必填）

- 当前唯一packet与未关闭义务表位置；最新候选/报告由execution-control定位，不粘贴历史Major数量：
- 交付层级：已签基础切片 / 个人MVP / 完整V1；本包用户可见结果：
- 必要依赖映射：消费方 → 生产owner/合同 → 前置证据 → 后移义务及完整V1归属；冻结依赖变化的精确裁决：
- 实际公共入口健康闭环与明确Oracle（先成功，再关键失败/取消/清理；不只helper或提前失败）：
- 当前执行权限：SOURCE_ONLY / 已绑定CPU自检 / 有限真实运行；SOURCE_ONLY不自动升级：
- 自检绑定：既有runner/guard、候选身份/字节、精确命令/节点、隔离输出/临时DB、时间/进程预算、有效期、清理、root ACK；变化后重新封存规则：
- 实现者读取原始失败和修复的路径；root集中反馈/独审边界；工具不支持时的一次集中反馈退路：
- 每次编辑的定向检查、Workpack受影响组合、Stage集中checkpoint；不逐commit全GPU或独审：
- 新增执行工具/跨模块重构对本包闭环的直接必要性、允许范围与退出条件（无则不做）：
- 预测：T0前提、有效开发时间、等待时间分别记录；不是固定日期承诺：
- 用户暂停/额度耗尽/首次429/审批拒绝时的精确停止动作；文档批准不能恢复运行：

历史按需阅读，不要求重读全部过程报告。模板预算max_retries表示冻结范围内有效纠错次数，不允许HTTP429重试或审批绕过。规则见[ADR-19](../../docs/adr/ADR-19-PERSONAL-MVP-DELIVERY.md)。
