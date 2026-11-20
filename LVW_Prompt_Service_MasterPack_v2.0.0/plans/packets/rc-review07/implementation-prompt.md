# Orca ClaudeCode · RC-FINAL源码集中实现

当前唯一交接是source-correction-04.md（独审08的7 Major集中包）。基线b3b7a67f，保留64节点/既有146，追加provider.py最小acquire重核，已有main接线不用重造。旧07三具体缺陷离线关闭但不能出门。SOURCE_ONLY，不执行候选/pytest/build/native/model/GPU/预算；root另发新ACK。

最新准入交接为source-correction-03.md：04deb981总205节点202/3，55+146全部通过；只修统一准入完整状态表及异步peer收尾，保留全部已有节点。源码ONLY，无执行ACK。

当前交接增量优先读 source-correction-02.md：f8109d6a的197节点反馈192/5，五项集中修复，先读架构复盘及service.py最小内部准入接线范围。source-correction-01.md的C1–C5仍有效。保留候选再合并最新main，不从旧基线重做。当前所有执行仍NOT_AUTHORIZED，无pytest/build/live ACK。

你是唯一实现owner，向当前Orca coordinator汇报。先读包内AGENTS、docs37/38、plans/execution-control.json，再读本目录contract.json及interface-and-fault-plan.md；它们是冻结协议。此任务仅源码实现与测试源码准备，禁止导入候选/执行pytest/build/模型/GPU/浏览器/服务/预算动作，直到coordinator另发精确候选执行ACK。

从派发时最新main开始，不checkout旧资源基线。比较`1f55a4687a392c002538e135863ad71ec87b3376`明确哪些是资源改动；不得接触保存的23bd8da持久化工作区，也不修改execution-control、历史报告或门限。

一次完成I1监测stop/drain、I2原始wrapper管道控制、I3命名Git完整集合三项。历史correction-05脚本不可编辑，新增next-profile调用小型tools/execution helper；不能把harness改成第二业务owner或通用框架。历史原始证据/预算保持。公共API/Job/189/29不变。允许文件仅contract所列；若确需扩展先向coordinator解释，不能自行越界。

先编写故障测试源与基线复现说明，提交一个红测试源码commit，再修复并提交最终源码commit（不需要执行测试才能提交，但收据必须NOT_RUN）。负例必须驱动真实生产owner或新profile/sealer入口；基线复现明确预期业务失败而非缺模块/导入失败。所有新测试在`lvw/tests/test_cleanup_review07.py`，稳定node名对应协议各负例。列明如何用同Oracle在隔离基线复现、修复候选变绿；不可修改旧测试制造绿。

交付：next-profile/source-receipt.json包含起始/红测试/最终SHA、修改文件、合同变化none、准确测试node清单、建议受控命令、每项生产路径与Oracle、影响映射、尚未验证项、原生/真实验证建议和风险。附最小diff说明。只报告SOURCE_READY_EXECUTION_NOT_RUN，不能READY_FOR_REVIEW或PASS。

Git提交仅显式自有文件，使用项目提供身份ljx418/1173696783@qq.com，--quiet；不批量add、不推送、不重置他人工作。首次429立即停止、保存真实错误和当前修改并汇报，不重试/切换模型/要求Codex自动接手。审批拒绝立即停，不换包装重试。发现冻结协议不可行先给可复现技术理由并ask，禁止静默换协议。完成后worker_done并结束，由coordinator封存执行ACK；窗口按生命周期及时回收。
