# RC-FINAL 集中纠偏03：原生准入完整状态表

输入候选`04deb9818e64bacdaa9822132c305df4b39bf365`，同Task/Run/Stage/预算。纠偏02确有进展，原55新节点及146既有节点全部PASS；root新增4个API边界中外国nonce通过，余3失败。`cpu-feedback-04/`真实总数205：202 PASS、3 FAIL、0 SKIPPED/NOT_RUN；168子进程全reaped，无强制清理，controller exit1。不是Stage checkpoint或独审结论。

## 一个根因，三条实际失败

`native_admission`把`state.ready()`（只表示ROOT_READY）等同于可分析；在wrapper已退出时仅凭pipe `terminal()`放行，不要求disk身份/reader排空/原始Job终态协调。root补充通过真实GET readiness证实root_ready_only、job_started_only、unreconciled_terminal三种状态均错误ready=true。各case在此即失败，不能称后续POST断言已经执行。当前current_generation也仍接受starting状态，需要同一状态表检查。

## 冻结内部状态表（无公开合同变化）

| 本项目代际状态 | 新分析/公开ready/model_ready/current_generation | 清理 |
|---|---|---|
| 无本项目_native | 保留现有外部provider就绪判断；generation=None | 现有规则 |
| 根尚未证明、仅ROOT_READY、仅JOB_STARTED | 不准入，ready=false，generation=None；不能把同端口其它服务的ready当本代际ready | 保留合法原始管道停止路径 |
| 同nonce/PID/birth合法ROOT_READY→JOB_STARTED→LISTENING，原wrapper存活，协议无错且未开始停止/终态 | 才可准入；仍叠加现有lease/pending/provider规则 | 现有规则 |
| STOP_REQUESTED/清理中/协议错误/reader失败或排空未知/原wrapper退出但未完成协调 | 不准入，ready=false，generation=None | 不丢custody，不杀未知PID，允许有凭据的原始停止/协调 |
| pipe声称JOB_EXITED但disk缺失/身份不符/非Job-empty，或reader尚未证明排空 | 仍不准入；pipe帧不能替代完整清理证明 | 原生产停止owner核对失败则保留 |
| 生产停止owner已证明原wrapper退出、pipe排空、Job-empty及匹配身份，或创建Job前拒绝且原wrapper已退出并完成协调 | 由原owner完成既有协调/清空_native，然后回到无本项目代际状态；不永久阻断，也不在只读准入函数中猜测成功或清空状态 | 既有已知终态规则 |

同一内部准则接通runtime.status、公开readiness/service.submit和current_generation。不要引入第二套协议解析器，不因严格准入禁用合法清理，不靠检查provider HTTP200推断本代际已监听。不新增公共状态/Schema/错误码，不放宽历史fail-closed。

## 测试与收尾

保留全部55节点/既有146节点；在同一test_cleanup_review07.py新增上述状态表API负例与正常监听/正常协调后恢复正例，准确清单。不修改root supplemental Oracle；它现已使用合法config_profile=local-default，四case源码位于主控next-profile/test_root_protocol_admission.py。每项应证明无job/idempotency/cancel注册、无Provider调用、人工稿保持；分别到达ready/status/submit/generation Oracle，不靠第一个assert遮蔽其余项。

CPU04仍有BaseSubprocessTransport.__del__ Event loop is closed警告，说明之前异步peer传输收尾不完整；仅Popen已wait不等于asyncio传输已关闭。追踪实际产生peer的scenario，在同一活事件循环中结束stdin/stdout/stderr reader及进程传输并等待连接关闭；不得屏蔽warning、依赖GC时机或放宽生产未知终态。补测错误分支也完整收尾。

允许范围仍是原contract+addenda，核心只需runtime.py内部准入和其现有service接线/test/source receipt。原C1–C5全部保留；不得改其它生产owner或平台。SOURCE_ONLY：不import候选、不pytest/build/model/GPU/浏览器/服务/预算动作；只允许源码读取、AST/JSON静态解析及显式Git提交。返回新完整候选、节点清单、改动/风险、NOT_RUN收据。Codex冻结fresh精确ACK后集中离线验证，再Windows零模型probe、有限真实路径和隔离独审。首次429/审批拒绝停，不换包装/路由/重置计数。
