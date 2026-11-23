# 纠偏06源码准入反馈：先闭合现有义务再封存CPU

已收到原dispatch `ctx_fe422181d8b5` 的中间交付 `msg_a7c7560605ed`，候选 `3b4b46690ce62568a8a054664d43ba9a3a711496`。原窗口已恢复、live/idle；`msg_rest_1feb7c5a0db51806d8f5e3ab`只是按约定等待ACK，不是429或需新开Task。原Task/Run和预算保持。本反馈仍为同一纠偏06，不新增产品义务，不启动新一轮独审。

Codex静态读取了native/sealer/profile实际diff、run事实装配和新准入fixture。身份通用比较、消失根拒绝、PATH缺选择拒绝、ledger默认值核验与raw入口路径均已实现；它们仍未由本轮CPU证明。下面是封存前一次集中反馈，请在原窗口完成源码修正后再次交付。继续SOURCE_ONLY；不pytest/候选导入/build/真实运行，旧ACK不复用。

1. **真实run不可恒标为synthetic。** 当前live_harness_next.py的run result及evidence_facts.extra无条件写result_kind=synthetic_cpu_fixture、synthetic_fixture=True。这是之后真实模型/浏览器运行也会调用的生产入口，不是fixture专用owner。删除无条件fixture标记；合成性质由CPU执行器/测试驱动及独立原始执行上下文准确记录。若需要在单份fixture收据携带标记，只能由被封存的fixture输入明确绑定，不能令真实运行继承True，也不能运行后改写原收据。优先最小修复，勿新增通用证据平台。

2. **profile负例必须先有健康sealed child，再让profile看到故障。** 新test_10_3_the_profile_run_refuses_before_the_claim用_sealer_ledger(tmp_path, trigger)先构造ledger_alias/default，然后在调用profile.run之前调用真实sealer.seal_candidate。修后的sealer本来就必须拒绝这些坏输入，因此测试会在准备阶段退出，根本到不了被测profile Oracle。请先用健康隔离ledger完成seal/reserve，再在fixture边界注入alias或缺default，保持被测profile、ledger verifier、reserve/claim判定真实。不得mock被测验证器或用sealer失败计作profile通过。缺default可在仅fixture SQLite内同文件身份重建schema并保留已预留row；alias可在仅fixture路径下移动原文件后建立指向它的alias。最终证明profile因自己的目标marker拒绝，calls/active原值保留，无claim/send。真实原账零写入。

3. **原纠偏06要求的reader ERROR与真实代际替换仍需覆盖。** 收据认为WSL无法忠实产生reader ERROR，不能据此将冻结义务直接移出离线覆盖。可在外部pipe读取边界让readline抛OSError/ConnectionResetError，然后让真正retained-reader与runtime错误处理、真实ASGI admission执行；不要求真实Windows pipe来证明CPU分支，也不mockguard为False。与cancel、EOF、malformed frame分开。新增真实managed代际替换等待点案例，而非仅runtime.stop或直接改假回调，inventory与snapshot两处原义务保留。复用现有peer/driver，不新增Harness；若具体owner无法安全替代，准确给出调用链和限制，向root ask，不自行降为NOT_RUN后宣称覆盖完成。

4. **执行分母与静态说明准确。** 原351包含116候选节点；本次33新增意味着完整384，而不是“最后完整351”。若补上遗漏参数，应按最终精确节点重算，保留原351。SOURCE_ONLY下“collected149”只能称静态预计；真正collection由新ACK控制的一次执行收据决定。coverage_table列明每个注入真正到达被测入口/最终谓词，不仅写yes；准备阶段异常不是目标Oracle。

提交修正源码与NOT_RUN收据，给出相对3b4b4669的修改和最终节点表即可，不重发整段旧历史。不提前worker_done，继续原Task等待root有限CPU ACK。首次429/审批拒绝立即停，不能绕路/换模型。Codex没有接手产品实现。

Placement: this machine (local), original visible ClaudeCode window requested by the user.
