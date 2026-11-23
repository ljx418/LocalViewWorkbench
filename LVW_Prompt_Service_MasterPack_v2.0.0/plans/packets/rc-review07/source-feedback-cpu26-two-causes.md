# CPU26根因裁决：两处夹具修正

root已核对原始stdout、provider.acquire实际顺序和CloseProxy实际源码。CPU26 24PASS/3FAIL、stderr0；不将这些失败归为生产缺陷，不降低原精确Oracle。原Task/Run、SOURCE_ONLY、GPU hold及原预算不变。

1. generation_stopped的两个既有节点：完成runtime.stop会清空native，post-await guard依法允许无managed generation的外部范围；Provider随后比较captured generation与current=None而拒绝RESOURCE_RELEASE_PENDING/本机模型代际在准入期间改变。仅纠正该variant的owner/谓词；要求before为实际admitted managed identity、after=None且实际runtime无本轮managed代，post-await guard admitted、Provider精确错误、无lease/记录/send和失败终态。不要要求它与managed_generation_replacement一样after非空；后者仍须两个不同admitted managed identity。stop_intent仍须guard拒绝及决定时未ACK，不放宽为任意failed/denied。

2. claim_close：CloseProxy不得仅按FD编号注入，fallback观察也不可只按编号归属。匹配本轮捕获FD+dev/inode，并限定该次故障/所属生命周期；真实关闭后失效该注入，其他文件即使复用该编号也委托真实close。保留原三步精确顺序、fallback后立即EBADF观测及原identity绑定；末尾迟到fstat只作附证。收据写入必须成功持久化原claim.close失败/retain，不能留下TERMINAL_RECEIPT_WRITE_FAILED后仍认为对应义务成立。所有syscall错误不伪造、不吞掉；不改生产owner。

这是已有影像/状态观测的精确修正，不新建框架/平台/节点。只改现测试模块和必要导航；集中静态核对后给最小candidate及影响节点（2代际停止+1claim关闭，共3）。下轮root只针对该3项先复核，再独审remaining09-5与漏封31的影响并集；不重复完整418或已通过24项，除非源码变更实际影响它们。固定183/418/189/29保持。

根因复盘：前轮把stop_intent与已reconciled stop混同；故障注入把FD编号当资源身份。后续断言预期须沿实际owner顺序建表，文件/进程注入必须绑定实际身份和生命周期，避免测试自身制造无关失败。不要继续泛化额外极端用例。

仅AST/JSON/hash静态检查，不pytest/import/collect/repro/GPU/native/model/browser/network/原账；等root ACK。不自行重试或改执行器；首次429/审批拒绝停。原Task开放，不worker_done；不宣告Major/Stage通过。

Placement: this machine (local), original visible ClaudeCode window.
