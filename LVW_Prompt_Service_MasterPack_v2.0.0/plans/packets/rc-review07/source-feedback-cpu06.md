# RC-FINAL correction04：受控CPU反馈与同包纠偏

输入候选：4447262494bb0ebbdd3da03a33aaa7e7c9744ae4。同一Stage、Task与Run，原source-correction-04.md的七项义务及允许范围不变；这是一轮集中反馈，不是新Stage或独审结论。

## 真实结果与归因边界

- cpu-feedback-06：327项，310 PASS /17 FAIL /0 SKIP；约19.27秒，213个fixture/Git子进程全部回收、无强制清理，0模型/原生/浏览器启动。
- 其中四个新入口用例因root封存副本遗漏原授权文件或dev-image而先失败。这是root准备缺陷，不归咎于产品，不修改原FAIL记录。root补齐同候选的原字节，在新隔离根cpu-feedback-07只复验这四项，得到3 PASS /1 FAIL，23个子进程全部回收。
- 尚未通过的是13个既有正常清理/恢复用例，以及实际run取消用例的一项断言。不能把两轮结果拼为完整PASS。精确node、trace、收据见两目录，原327项后续仍须对修正候选完整证明。

## A：正常清理路径的13个回归

日志集中为应released却unknown、NATIVE_EXIT_UNCONFIRMED遮住预期listener/timeout终态。请一次定位共同根因，不逐项改断言。

静态根因线索：`OllamaRuntime._stop_owned`会在`_stop_native`后再次await同一process.wait；真实进程的重复wait不会重新发协议帧，但`test_resource_cleanup.NativeProcess.wait`每次调用都再次feed JOB_EXITED，新严格重复帧检查会记录PROTOCOL_DUPLICATE_STAGE。请通过既有负例确认该链；若属fixture运输层不忠实，应使fake wait像真实wait一样幂等，完成帧只消费一次。不是放松生产重复帧检查、接受缺identity、删除旧节点或把预期released改成unknown。

原允许的两个fixture文件仍仅允许运输层适配；保留所有业务断言/参数化。如果还发现真实runtime缺陷，严格在原owner/文件范围修复并披露，不用测试绕开。

## B：实际run取消的证据Oracle

`test_08_7_the_production_run_installs_the_monitor_and_aborts_on_a_blocking_observation`已实际调用run。在cpu-feedback-07中，持久终态为FAIL_OR_BLOCKED、DRAINED，记录RESOURCE_THRESHOLD_VIOLATION并保留reservation；失败断言是期待receipt.error_type=CancelledError，但实际收据没有error_type/error字段。源码/fixture需区分“取消已发生”与“猜测不存在的字段”。

请保留真正的行为Oracle：在外部边界ControlledRuntime.start中直接观察CancelledError并重新抛出，或在生产终态中持久化真实捕获的异常类型；同时验证实际run确由blocking中止、监测排空、reservation保留。不能仅删除取消断言、把它改成status!=PASS，不能mock AbortWiring/monitor/清理/终态装配来造绿。fixture provider未提供真实ledger时产生的证据归档错误也必须如实保留，不能伪造为清理已知。

## 交付边界

仍SOURCE_ONLY：只源码/AST/JSON与显式提交，无pytest/build/候选导入/依赖盘点/模型/GPU/浏览器/服务/预算动作。本次首先聚焦两个旧fixture、test_cleanup_review07.py及准确source-receipt.json/baseline-reproduction.md；无必要不再动生产代码或重构工具。若新增问题确需扩范围先ask。

保留64旧候选节点、146原回归节点及28新增节点；收据更新真实候选/peer hash/节点/未运行项，撤回“每个新节点已经在旧基线上失败”的未执行式结论，只可写预期。receipt的Git父子关系按实际历史记录，不能声称receipt直接接在834fa2f5后，实际还有e6ccf04b。

同一原Task/Run继续，无新预算/阈值/合同变化。首次429或审批拒绝立即停并汇报，不重试或自动接手。完成worker_done后由root重新封存验证；不得自行宣告Major关闭或StagePASS。
