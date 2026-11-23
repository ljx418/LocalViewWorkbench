# Review12集中纠偏：只补09-5现有Oracle

原Task/Run/预算/GPU hold不变。root接受review12离线关闭09-2/09-3/11-1；只剩09-5一个Major，不回开已关闭义务、不新增生产功能或测试平台。完整报告在canonical reports/resource-cleanup/independent-review-12。仅按下列实际缺口改测试模块及必要导航收据，SOURCE_ONLY，保持原183/418及正式189/29。

1. 公开wait负例必须记录真实acquire guard求值时的拒绝原因与阶段，而非“任意failed/denied+no send”。用有限观测spy委托真实owner，不替换决策，不引入mock成功。float/bool注入：在aftercare及runtime.close之前保存精确PROTOCOL_IDENTITY_MALFORMED和未接受注入STOP_REQUESTED的事实；generic latch不能把STOP_REQUESTED/其他非空error当成typed拒绝。reader EOF/cancel/error等各自观察匹配原因，断言仍无新lease/ledger publication/send。stop intent在实际决定时仍未ACK；replacement在release前记录新旧实际admitted managed generation身份不同；既有lease保留对象身份，不能只比较值。按现有变体逐项填phase/target predicate/outcome/负副作用对应表，沿用实际owner错误合同，不虚构新状态。

2. claim.close故障：在实际fallback _REAL_CLOSE(fd)委托真实syscall并立即返回后的同一包装边界，先对原fd及dev/inode作观测，再允许其他I/O；只关本轮已捕获fd。不得以整轮结束后的fstat替代即时观察。保留原claim.close失败码、零debit/零产品启动/retain，勿改生产owner或以包装吞掉关闭错误。报告注入前、失败、实际fallback、即时观察的顺序事实。

不要重做管道清理或改其业务Oracle。source/metadata检查集中一次，给最小源码候选/导航tip、影响nodeIDs和对应原有断言。无pytest/import/collect/repro/native/model/GPU/browser/network/原账，等root有限ACK。首次429/审批拒绝立即停，不自行重试或换路；Task保持开放，不worker_done。

收束策略：此次只修明确false-green风险，不扩矩阵/极端条件。新候选先影响节点受控验证，后独审只复核该Major和root漏封的31项；未变生产代码及已关闭义务不要求再次完整418。实现者不自签，任何新阻断一次性汇总。若同根因无进展再次出现，停止机械修补，root评估最小依赖切分与门禁适用范围，不偷偷豁免安全。

独审遗漏31项由root负责：以CPU25实际collected_nodes减CPU19实际collected_nodes求得，不能再信source-receipt中字段含义漂移。当前独审127保留、CPU25同SHA418保留，新候选不继承受影响旧结论；按影响和明确复用规则执行，不凭摘要拼绿。

Placement: this machine (local), original visible ClaudeCode window.
