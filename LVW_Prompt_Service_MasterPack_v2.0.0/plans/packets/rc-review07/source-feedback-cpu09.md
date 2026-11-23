# 纠偏05：CPU09集中反馈与同Task验证内循环

输入候选 `94946d30c593d8604a8c3a01fdf2e97b7587560e`，原Task `task_8a1f96ceb8f3` / Run `run_f2cd2a2d7fcd`。原source-correction-05五义务和文件范围不变，不增加业务目标、Harness或正式分母。主仓库本文件是当前反馈入口。

权威packet和下述CPU日志均位于主仓库绝对根 `/mnt/c/workspace/videoworkline/localviewworkbench/LVW_Prompt_Service_MasterPack_v2.0.0`；实现工作区副本可能没有新文档，不以旧副本替代。代码只在原`/home/administrator/orca/workspaces/LocalViewWorkbench/lvw-rc-final-implement`修改。先读本反馈、主仓库source-correction-05及当前AGENTS/docs37的ADR-19增量，发READ_ACK后集中修正，不重做已完成旧任务。

## 实际证据，不是独审关闭

`reports/resource-cleanup/next-profile/cpu-feedback-09/`：原完整350节点尝试在240秒到期，controller回收直接child；guard最终fixture收据未生成，不能给PASS或完整计数。源码和活进程观察定位到新增ASGI测试在runtime.start期间就hold inventory，尚未进入目标acquire竞争点。超时后runner及最后记录的peer均不存在；root未额外发信号，不宣称缺失的全量fixture收据已补齐。

`cpu-feedback-09/diagnostic/`：另一个新鲜隔离根，349节点（仅不执行上述死锁节点，仍保留它为待修），340 PASS /9 FAIL /0 SKIP，434 fixture/Git child全部reaped、forced0，约60.12秒。诊断不是替代正式350，不能拼结果。原日志/ACK/receipt均保留。

## 同根因一次修复

1. **观察未真正发出**：08-7终态正例及09-2晚到高峰在`await monitor.start()`后立即finalize；start只create_task，没有保证snapshot已进入。实际prepared peak=None、samples0。用事件/屏障等待真实snapshot进入，再触发stop并释放晚到观察，证明20000等真实返回进入排空series及峰值。不能塞回预排空手写series、改peak为None、放松stop/drain或修改monitor以适应错误fixture。
2. **终态正例输入不完整**：07-1 stop-drains在新增严格evidence要求后不再known_terminal=True。为旧正例提供符合新终态要求的、来源明确的fixture原始事实/ledger/root/末态，保留DRAINED/pending0/settle等原安全断言。不能让无必要证据的真实run结算，也不能把健康正例改成预期失败。
3. **账fixture重复创建**：09-3 ledger-alias用例在准备阶段抛`sqlite3.OperationalError: table children already exists`，未驱动拒绝alias。复用正确已有ledger或使用独立路径，保持实际入口/前置无副作用Oracle。
4. **完整run尚未到两debit**：健康与listener/lease/root/late_probe共5节点都在6个checks后退出，实际model_actions=0，receipt.error_type=AttributeError，随后ledger archive/evidence缺失。静态线索：`_fixture_authority` facade没有`model_action`，而真实run预载会调用它；须薄委托真实authority.model_action到已绑定隔离child，不能伪造扣减/Transport计数或碰原累计账。还应一次检查driver全流程：`_ControlledRun.__init__`的`self.after_cleanup=False`遮住同名async方法，`await self.after_cleanup()`会进一步失败；检查页面/服务socket外部适配的实际签名和方法，避免每修一个AttributeError重开一轮。实际run、provider、authority副作用、清理/装配/结算不mock。
5. **ASGI测试死锁及清理**：mock `/api/ps`在runtime.start时已await未set的released，外层scenario未到create analyze task。先正常完成启动，再只在目标acquire的inventory/snapshot处挂屏障，分别证明guard/代际/占用lease竞争；每个等待要有限，scenario finally释放屏障并协调自己创建的runtime/peer/task。必须能在失败情况下自行收尾，不能依赖240秒外层杀parent。保留真实ASGI+runtime/native路径，不用预设False callback替代。

9个具体FAIL节点和原始短堆栈见diagnostic/controller/stdout.log、fixture-children.json；第10个待修为原完整尝试中的死锁节点。不得删除/skip/xfail/改名、放松断言或声称未执行的红用例已经失败。

## 本轮接续与报告方式

仍SOURCE_ONLY：文本/AST/JSON与显式Git提交；没有新候选root ACK不pytest/build/import/探测环境/模型/GPU/服务/浏览器/账动作。修正源码及source-receipt（撤回未经独审的“I closed five Major”表述，写实现义务待验证）。本批不要求再制造大量新节点，保留115候选节点及受影响组合；测试总量不是目标。

本Task现在包含本Workpack源码—受控反馈闭环。**中间源码候选用status或merge_ready回报完整SHA/收据，不立即worker_done**；保持当前实例等待coordinator的有限CPU ACK/反馈，避免新上下文反复重读。coordinator明确结束本Workpack或遇强制停止时再worker_done。等待时不自行运行、不循环poll。root仍负责封存与集中门禁；你不是独审者。此为协作生命周期调整，不改变产品合同或自检权限。

原189/29、五Major、旧失败、全局预算/计数保留。首次429或审批拒绝立即停，不换包装/路由，不要求root自动接手。若有真实owner问题超出范围，先给触发和根因，不自行扩包。

Placement: this machine (local), the user named it.
