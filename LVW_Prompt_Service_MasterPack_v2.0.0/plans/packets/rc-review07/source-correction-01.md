# RC-FINAL 集中源码纠偏01

Codex架构/执行准入审查，非隔离独审，非Stage checkpoint。输入候选`93707feda27b275240c1a6b80e28002562209f40`（产品源码父提交`ae5158c833e9a6d92fda0f8e5be7c7e2430cf4a9`）。不修改既有189/29、质量/安全阈值、母授权或历史失败；仍为R1同一个RC-FINAL包。旧候选不进入真实运行。

## 本次确定事实

源码交付为SOURCE_READY_EXECUTION_NOT_RUN。Codex另行封存并执行CPU反馈：`reports/resource-cleanup/next-profile/cpu-feedback-02/`，180个实际收集节点，170 PASS、10 FAIL、0 SKIPPED/NOT_RUN；controller exit1、reaped，约13秒；149个Git/Python测试子进程全部回收且无强制清理。feedback01的裸git路径解析错误已保留，不能把其26个失败全部归罪于产品。执行工具修正未放宽可执行文件集合。

实际新节点34个（30个函数，唯一参数化函数5组），不是收据文字声称的35个；清单覆盖全部源码函数，原两套夹具的节点名/参数装饰器与1f55完全相同。正式189/29不变。

真正旧基线缺陷复现见`baseline-result.json`与baseline-check-03：直接执行冻结旧监测/取消AST、旧runtime停止owner、旧sealer成员构造及Git校验。三项义务均FAIL，故障复现成功；不是产品PASS。新模块缺失的assert不能冒充上述复现。

## 一次修复以下五组问题

### C1：使测试真实到达义务，修正收据

- 4个07-1测试在内层scenario定义reservation，外层直接引用，实际NameError。返回或保留真实对象再断言，不能删除保留/结算断言。
- 07-2夹具在start前预塞未启动的_native，导致生产start按既有未知代际正确阻断；不能通过放宽生产未知代际保护让夹具通过。让测试按真实spawn→原始pipe reader→ready/拒绝→stop生命周期接线。
- 夹具把windows()改成普通Linux字符串，使create_root选择尚未由Windows创建的目录，forge提前写owner触发FileNotFoundError。显式准备受控测试根、区分Linux夹具与真正Windows拒绝测试；不可把模拟宣称Windows ACL原语验证。
- 保留现有全部34个节点及其负例义务；修正scope/变量/传输夹具，不删断言、skip、xfail或把异常统统计成功。收据准确列节点、候选、NOT_RUN/真实结果；基线说明引用真实复现证据，缺模块仅标“缺实现”。

### C2：原始管道生命周期统一且fail-closed

- 沿用无stop文件写入协议，旧兼容分支不得回来。
- ProtocolState严格验证阶段顺序、必需identity及同一nonce/PID/birth。协议错误、未完成reader排空不能使ready/current_generation返回可用，也不能清空代际；当前proof/native_view/_listener_owned缺少对errors的统一拒绝。
- _drain_protocol当前超时直接return，调用方可能据已有JOB_EXITED记录清空代际；必须显式输出“已排空/未知”，未知保留custody。发送stdin及等待退出都要有界，不能让drain无限挂住。
- 已证明“创建Job之前拒绝”且原wrapper已退出的状态，在start、close、超时清理中统一协调；当前只在一个start分支处理PRELAUNCH_REFUSED。错误阶段/坏nonce/矛盾帧/丢失通道不能冒充prelaunch。
- 对每项新增负例，驱动生产runtime/平台owner；保留当前真实Job/原句柄及Job-empty要求。未验证Windows行为仍待零模型本机probe，不用CPU peer代替。

### C3：连续监测及时停止及完整终态观察

- 新ResourceMonitor只记录blocking，而新profile没有V7原有“运行阶段越限/探测错误通知主流程停止”的接线。恢复及时停止/取消；teardown阶段不能取消清理，仍持续监测直至生产关闭与最终观察结束，再stop/drain。
- 保留已发出观察的结果/错误及超时未知事实；不能为了及时停止而重新cancel monitor丢失线程结果。
- 最终必须有三次资源观察和listener明确absent；新profile.final_probe丢失了原listener复核。单有runtime._native=None不能证明没有后来的未知监听者；不得杀未知进程。
- 回归exact/one-over及迟到错误、正常结束、排空超时、teardown错误；新增及时中止接线用例应验证调用方，不能只检查helper有常量。

### C4：保留V7已闭合的预算、收据和逐代原生证据

- ProfileTerminal.finalize当前仅据drain/errors决定known，再按传入actual_calls结算；run的except只设FAIL、不加入errors。清理正常时失败操作可能结算0/1/2动作。必须成功操作状态、精确2真实debit、完整已知清理且无阻断才允许settle；所有失败运行即便资源已空也保留整份reservation。
- prepared落盘失败、claim创建后写/关闭失败必须尝试关闭为保留状态并保存终态，不能留下仍可发送的active=1；prepared durable必须先于settle。最终收据写失败仍exit非零，不将durable prepared当PASS。
- 新finally没有V7的native_terminal逐代复算/归档。恢复对所有prepared generation的早期nonce/PID/birth、原wrapper对象退出、终态Job-empty的一一匹配，不从终态合成期望，不只信runtime自身清空状态。保留native-final、必要private-root事实、outer/provider分离原始资源序列及正确来源的峰值。
- 优先复用/薄适配V7已审查的finish_receipt、native_terminal等协议，或抽出最小公共helper并绑定其精确字节；不要再重写一套较弱终态状态机。历史V7文件不改，新增依赖加入完整Git成员集合。新profile的负例必须驱动新profile/实际共享owner；旧review06仍导入旧V7，通过旧测试不能证明新profile保留这些性质。

### C5：可信输入和实际执行保持同源

- seal_next01.main目前按工具path重新计算sha后写入bindings，忽略root ACK原工具sha。变更后的工具可被重新封为正常；应先对原ACK逐个比较，漂移在创建输出/claim/reserve/启动前拒绝，不重签漂移工具。
- 新profile缺少V7的`sys.modules['tools.local_program_authority']=authority`生产provider接线；provider从该名称导入model_action时必须用实际已校验并执行的同一字节实例，不接受旧pyc或已有模块替代。禁止mock真实model debit。
- 新candidate_membership/monitor普通import发生在可信校验之前；确保实际执行的helper字节就是sealed输入，不能让unchecked pyc/旧sys.modules绕过成员检查。采用已有最小可信加载模式，不扩成通用平台。
- 补测工具ACK漂移、真实provider authority实例接线/缓存污染、Git真实包前缀及完整成员缺失的生产组合。保留当前Git成员修复的有效部分。

## 实现与验证交接

一个可见ClaudeCode实现窗口一次处理C1–C5；允许范围仍为原contract、fixture-adaptation-01及本目录新profile/helper/test源，禁止历史证据/阈值/公共合同/预算计数修改。当前代码基线93707fed；治理以本纠偏包所在最新main为准，切换/合并前确认工作区干净并保护候选。Codex负责架构裁决，不由root批量实现产品。

先返回修正源码及完整收据，所有新执行仍需新候选/source/tool/命令/node/输出/有限预算绑定及root ACK。现有ACK仅覆盖旧93707fed的CPU反馈，不能复用到新候选。下轮先受影响定向反馈，再相关组合/本机Windows零模型probe，再在原母授权余量内派生有限真实子授权；不为每个文件重跑完整Stage，不用旧22项拼新运行。

新增测试必须覆盖五组实质义务，不只修到当前10个失败消失。保留34旧节点及原回归；新增节点明列附加集合，不缩小正式分母。全部反馈集中汇总一次，之后隔离独审；实现者只报READY_FOR_REVIEW，不能签Stage PASS。首次429立即停止，同一协议错误无新证据不循环；任何审批拒绝立即停，不换包装。
