# CPU15事件修正的封存前两处静态反馈

原Task/dispatch/Run不变。已读候选 `7480c39b7515ccc3b5aca3bf466f30c8b499ba1c` 相对d831a44e的真实diff。monitor角色分离/entered屏障方向正确；下面两处尚未闭合原要求，先最小修正再给3节点ACK，避免又一轮无效CPU。SOURCE_ONLY、GPU hold、原分母/预算保持，未授任何执行。

1. `_ControlledRun.service_alive()` 在process存在时已读returncode，但生产cleanup/_stop_owned成功后会把runtime.process清成None。你随后又回落到旧generation的reader_state；EOF尚未消费的同一窗口依旧会被当成alive。不能把“没有process”一律解释为“正在启动”。区分初次启动前app/runtime尚未可引用与cleanup后已知清空状态；对已准备的最近generation，使用匹配原nonce/PID/birth的实际terminal proof/真实绑定wrapper来判定退出，不依赖reader EOF。可以保存原process引用用于退出事实，不保留假alive；不要改生产owner或强制sleep等EOF。对已清理代际不能继续答HTTP成功；对真实活着或启动中的代际不能误拒绝。

2. `run_the_profile.finally` 目前只release Event并await自己的辅助tasks。`drain_unknown`没有辅助task进入这个list，因此release后没有一次await来等待真正monitor._inflight/_task回收，就返回asyncio.run；它们仍可能由asyncio.run自动取消。保存真实monitor对象，finally释放后有界await其真实观测和loop任务完成（不要用自动取消或重新调用stop改写原UNKNOWN事实）；必要清理失败要显式报出，不能吞异常。此前要求“finally释放且await回收”指这些实际在飞任务，不仅root移走/释放器辅助task。明确证明回收成功而原始receipt仍UNKNOWN/pending1/retain。

只改现有test模块及两个导航收据，给最小源码commit、导航tip、静态检查与NOT_RUN状态；不扩建Harness、不改产品逻辑、guard或旧报告。不要仅文字宣称已完成，交付时指出具体条件分支/等待的真实task。待root绑定最终候选和peer摘要后，只跑健康+late_high+drain_unknown三个目标。首次429或审批拒绝即停。

Placement: this machine (local), original visible ClaudeCode window; GPU remains held.
