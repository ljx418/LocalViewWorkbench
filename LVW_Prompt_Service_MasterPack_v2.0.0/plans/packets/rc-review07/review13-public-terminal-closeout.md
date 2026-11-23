# Review13：09-5公开终态映射收口

原Task/Run、预算、GPU hold不变。root已核对独审42PASS/218children全reaped/forced0/stderr0，并保全三个报告及reviewer WIP；审查窗口已释放。review13关闭精确决策/claim fallback及31漏项，原09-1/2/3/4/11-1离线关闭保留。只剩公开terminal Oracle，不改生产功能。

允许现test模块和必要导航SOURCE_ONLY修正：把已经观察到的实际owner拒绝精确绑定到真实公开API结果，不能只断言任意failed/denied。沿main.py analyze入口、service.run真实catch/finally映射建现有26变体的期望表，不凭常量/测试名猜结果。

- post-await已有job：应断言真实终态status、error_code、resource_state；occupied_lease须failed/RESOURCE_RELEASE_PENDING/unknown且原lease仍同一对象。不能宣称released。其他无本轮lease且无既有lease的拒绝，按实际service清理规则断言适用资源状态，不给全部变体统一unknown或released。
- pre-submit入口拒绝：按真实HTTP状态和错误envelope的code/details（与实际guard错误对齐）断言；这里没有job终态，不能伪造failed job代替HTTP拒绝。
- 继续保留guard/provider精确原因、前后代际、typed/reader/stop-before-ACK、无新lease/记录/send及所有cleanup证明。不能因新终态断言而删除旧负例。

集中核对“入口→guard/provider判定→异常映射→公开持久/可查询终态→清理”整条现有链，一次列齐缺口，不增加变体、极端条件或框架，不改production/guard/执行器/189/29。交付最小候选、实际影响节点和每条终态期望依据代码位置。只做AST/JSON/hash静态检查，不pytest/import/collect/repro/GPU/native/model/browser/network/原账；等root单次有限ACK。首次429/审批拒绝即停，不自重试或换路线。原Task开放，不worker_done。

流程纠偏：同一09-5连续两次独审逐段发现缺口，根因为前次只覆盖内部owner、未完成既定义的公开终态义务。此次以全部既有26变体的完整映射表为收口依据，不扩大验证范围。后续仅影响节点、独审此剩余子项；不重复42漏项或完整418。若再遇相同根因，先停下作门禁适用性/依赖切分裁决，不继续无限补断言；任何安全或真实性门槛不静默豁免。

Placement: this machine (local), original visible ClaudeCode window.
