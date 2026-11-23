# 纠偏06 CPU15：停止时刻猜测，冻结两个可观测事件Oracle

原Task `task_8a1f96ceb8f3` / dispatch `ctx_fe422181d8b5` / Run `run_f2cd2a2d7fcd`。输入 `d831a44ee518b68afb8bfb47d4f4d46c056c06cf`，CPU15一次8项6PASS/2FAIL，201子进程全部回收、forced0。旧失败保留，不能与CPU14拼接成当前候选完整通过。GPU hold持续ACTIVE，禁止GPU探测/回收/模型/真实浏览器/重解码；本通知只解冻以下源码修正，未授新执行ACK。

## 根因核对与两轮同环节复盘

已关闭的五项触发（root_missing、identity_drift、protocol_error、managed replacement、occupied lease）有本轮原始事实，不代表Stage独审关闭。剩余late_high和drain_unknown连续未触发，不再把listener计数、generation数量、分析后的某个时刻或延长sleep作为注入屏障。共同根因是外部probe替身没有区分调用角色和真实已dispatch的观测。本轮只修现有驱动，复用同一monitor/fixture/可信执行器，不新建Harness、平台或测试框架。

root读到 `_ControlledRun.service_alive()`仅以reader_state非EOF/ERROR/CANCELLED判断服务存活；实际原peer退出但reader EOF尚未消费时，MockTransport仍回成功/api/tags、/api/ps。此时cleanup已清空native，生产start可按既有外部服务行为返回就绪，与原代际nonce相同的profile失败不能单独证明“生产复用已退出代际”。另一个潜在问题是start捕获current后reconcile再使用旧current，但本轮原始证据未隔离该路径，不能据此直接改生产owner，也不能通过等待EOF掩盖真实问题。先让transport依据原代际真实进程退出或匹配nonce/PID/birth的既有终态proof返回连接失败；保留启动中及真实alive正例。不要把reader EOF当唯一进程存活事实，也不要在生产新增sleep。

## 范围：两个确定性Oracle

只允许 `lvw/tests/test_cleanup_review07.py`、`reports/resource-cleanup/next-profile/{baseline-reproduction.md,source-receipt.json}`。无新证据不动runtime/profile/monitor/authority/runner/旧收据/公共合同/计数/分母。

1. 通过外部采样函数边界明确区分outer-monitor、provider、final probe；不能用全局in_final_probe把已经在飞的outer观测一起放行。真实run、monitor安装/dispatch/stop/drain、prepared装配、settle/retain均保持真实调用；可在测试边界包装原安装函数以传入可观察的外部snapshot，必须调用原函数，不替换monitor结果或终态谓词。
2. **late_high**：先完成健康run体、确认两次隔离debit；让真实outer monitor明确dispatch一笔观测，以Event记录entered，并保持它在飞。通过final只读probe边界等待entered（有界）后才允许run进入真实stop；在真实monitor状态进入STOP_REQUESTED后释放该健康高样本。实际prepared中包含该样本、峰值20000、正确计数和排空终态，健康settle。不能手工append observations、伪造peak或把high喂给provider/final probes。
3. **drain_unknown**：同样证明真实outer观测已dispatch且正在阻塞，再允许最终probe结束并进入真实stop。保持该观测到封存drain deadline结束，原始receipt必须UNKNOWN、pending1、retain、无settle、run体无前置失败、两次debit。fixture在原始receipt取得后finally释放/回收自己的阻塞任务及wrapper，不能让asyncio.run自动取消来冒充被测UNKNOWN，也不能回写历史终态为DRAINED。不得通过减小业务质量阈值来触发。
4. 所有Event等待有明确deadline和失败诊断；finally总是释放、await或回收自有任务/peer。屏障必须对应事实，不是多sleep一下或猜运行阶段。若探针阻塞造成新的上游错误，停止并汇报，不把其他错误计入目标Oracle。

## 交付与受控执行边界

继续SOURCE_ONLY：静态AST/JSON/Git允许，不pytest/import/collect/repro/build/模型/GPU/native/browser/服务/网络/原账动作。保留原节点与断言，提供fixture角色/事件顺序图（简短表即可）、准确NOT_RUN收据、最小源码commit/导航tip与当前PEER_SOURCE摘要。无必要不改peer。下一ACK由root绑定新候选，仅健康+两个目标先验证，成功后才安排完整CPU复验；不自行执行或改冻结候选。

若transport纠正后仍出现可复现生产竞态，单独给出实际owner路径/触发/预期/实际和缺少证据，向root ask后再改生产owner，不把生产缺陷归到fixture，也不为使测试绿屏蔽准入。首次429/审批拒绝即停。原Task保持开放，不提前worker_done；所有旧报告及189/29不变。

Placement: this machine (local), original visible ClaudeCode window; GPU held until explicit user idle notice.
