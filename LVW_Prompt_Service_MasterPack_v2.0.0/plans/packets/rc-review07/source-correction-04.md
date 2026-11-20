# RC-FINAL 独审08集中纠偏04

Codex架构/门禁负责人裁决，同R1/RC-FINAL、同实现Task/Run及累计预算。输入候选`b3b7a67fbcf0dc951ecdb5457dc18f5bea813ad9`。独立报告`reports/resource-cleanup/independent-review-08/review.md`及findings/receipt是正式输入，不能改写。Fatal0/Major7/Minor0；接受08-1至08-7集中修复。旧07三项具体触发已在离线独审关闭，不代表资源增量可出门。

## 事实与本轮架构复盘

主控215/215、受影响组合299/299、独立215/215，Windows零模型6项均有原始证据；这些不覆盖本报告中的时序竞争与真实调用方缺失。真实rc07-live01在GPU准入失败，0原生/0模型动作，reservation保留；不能重放。GPU不足不妨碍本轮离线源码修复，不因普通GUI占用要求新增授权或降门限。

此前集中修复主要验证了静态状态，却未覆盖**开始停止但尚未收到ACK、通道消失、acquire跨await**的状态转移；新验收helper正确不代表run调用方传入完整前提。调整为一个生产准入owner、发布租约前无await的最终重核、一个完整生产终态装配路径。复用V7已审查的义务/逻辑，不再建设通用平台、第二状态机或额外Agent层。生产调用方负例必须在本轮一起交付，而非下一轮再补。

## 允许范围和职责

原contract+fixture-adaptation-01仍有效；**追加唯一生产文件`lvw/backend/app/provider.py`，仅acquire已有admission_guard/generation_getter的前后重核、租约发布及相应日志**。现有main.py已接线这两个回调，原则上不需要改main.py，不新增callback平台或公开API。runtime/native_runtime为原owner；service.py仅原准入接线。API/Job/DTO/枚举、189/29、阈值、父授权/预算/原始失败均不改。

验收工具只改现有`tools/execution/{candidate_membership,monitor_drain,cleanup_terminal}.py`、next-profile的`live_harness_next.py`/`seal_next01.py`/`profile.md`/`baseline-reproduction.md`/`source-receipt.json`及`lvw/tests/test_cleanup_review07.py`；两个旧fixture文件只按已有addendum适配运输层。不修改root的CPU runner/Oracle/ACK、native-probe目录、历史V7、独审报告、既有日志/门禁/manifest/执行坐标或其他收据。确需再扩owner先给根因，不自行越界。

## 08-1/2：状态转移与租约发布

- 停止意图在第一次await/管道发送前同步登记到**本代际**；不等待STOP_REQUESTED回帧才关准入。保留实际原始停止通道和custody，不能以禁用新分析代替清理。
- 原reader提前EOF、取消/异常、未知drain均有显式状态。EOF可为正常终态观察，但在原owner完成协调前不可继续准入；不要把正常EOF一概记成协议错误导致所有正常停止失败。current_generation也拒绝cleanup_pending、已发stop和已失去观察的代际。
- Provider.acquire复用现有_admission_guard：入口获取代际快照，inventory/snapshot的await后再次执行guard、检查无既有lease及同一代际，再在无await区间发布lease。合法外部服务None与失效管理代际不能混淆；入口与发布前代际改变亦拒绝。不只检查一次getter非空，也不允许另一并发acquire覆盖已有lease。
- 测试真实runtime reader/stop owner与ASGI路径：hold住ACK前drain；LISTENING后EOF/取消；pending后getter；hold住inventory及snapshot分别注入错误/停止/代际替换，断言无新lease/lease_acquired、无模型发送，原lease不被覆盖；健康外部/管理服务及正常协调后恢复仍通过。首次await前的状态必须真正被观察，不预塞STOP_REQUESTED冒充发送期间。

## 08-3：有限协议与排空

- 严格必需前置阶段、单次帧与typed identity；相同LISTENING等重复也拒绝。允许实际合法的JOB_STARTED后、尚未监听即停止/退出，不能为收紧次序破坏启动失败或EOF停止。
- JOB_EXITED必须同nonce且明确携带匹配PID/birth与Job-empty；不再用缺终态identity的旧fake形状约束生产实现。真实wrapper原本已发这些字段。旧fixture同步携带真实协议形状，节点、参数化和安全断言保留；不能放回弱分支。
- 无reader记录不等于已排空。拒绝、正常停止、超时协调只在真实reader已完成且无异常/取消、原wrapper退出、完整终态身份匹配时清空；缺记录或未知保持custody。模拟fixtures显式提供协议消费完成，不用生产test检测分支。
- 增加缺根前置/非法跳转/重复/身份缺失、非正数与bool/float不合法类型、缺reader/提前取消负例；允许真实合法序列的正例，和正常nonce/EOF退出保持。

## 08-4：生产终态前提与可复算收据

- run的cleanup_known必须调用现有reconciled_runtime或同义唯一完整owner检查：原代际/进程/cleanup_pending均空、provider lease空；再合取原有browser/API关闭、listener absent、三次资源、逐代证据和监测drain。关闭调用返回不能替代末态。
- settle前durable prepared保存final_listener、runtime/provider无残留事实、provider原始ledger的独立归档与hash、外层monitor原序列、provider原序列及各自来源明确的峰值、逐代private-root审计和早期/最终身份。优先薄复用V7已审查的装配逻辑，不把两个序列混成一个无来源峰值；缺必要证据阻断，不补手写摘要伪装机器数据。
- 证明操作成功且精确2真实debit，但仍残留lease/pending、缺listener或ledger/archive失败时，实际生产终态装配均拒绝settle、保留reservation。prepared/fsync→settle→terminal顺序及写失败非零保持。不得更改历史已结算/保留账。

## 08-5/6：reserve前可信封存与真实成员边界

- sealer先严格root_ack=true、实际source_root、环境中Git根/GIT_DIR及实际7工具全集与已绑定字节/选择路径；必须在输出/claim/reserve/任何候选Git子进程前验证实际将运行的Git。漂移不重新签正常值。保持helper先精确验字节再执行。
- root ACK携带原累计ledger的绝对位置与已有文件身份；实际authority.LEDGER须匹配，数据库必须已存在，采用只读存在/结构/身份核验，不通过reserve初始化新的空账。不能只让profile与sealer各自从同一错误祖父目录推导出相等路径。派生child保留这些根绑定供profile复核。合法现有根继续使用原ledger，不改authority模块或全局配置。
- 从Git树派生expected不变；再**独立扫描实际受选工作目录**对比集合，捕获manifest未列出的额外.py/静态资源等。逐级检查根和成员父目录别名/越界，不能只检查末级is_symlink；显式reports/helper/sample成员也受归属检查。没有受选的导航文件/运行收据不凭空纳入源码分母。
- 负例通过实际sealer main/profile入口，命名树不变但工作根添加extra，父目录换成根外同字节alias，移动archive导致ledger派生错误、ledger不存在/身份错、root_ack缺失/false、Git实际选择与ACK不符/工具条目缺/多。所有拒绝在out/claim/reserve/start前，原ledger与计数不变。正确根/精确工具/全成员正例仍可封存。

## 08-7：调用方测试是本轮出口

保留全部64节点及既有146节点；新节点单列，保留旧节点名、参数化、安全断言，不skip/xfail。至少驱动：

1. 生产run实际安装monitor→运行期blocking→实际中止；teardown仍监测并完整收尾，不能只cancel自造sleeping task证明run接线。
2. 生产run的终态装配→完整清理谓词与prepared内容→实际settle/retain，覆盖08-4负例，不能只给TerminalProtocol手填known=true。
3. 实际OllamaProvider发送路径使用已校验authority实例、扣减隔离fixture账本并发生在MockTransport发送之前；测试不得动原累计ledger/真实模型，fixture账与原授权隔离且明确非生产收据。不能只assert同名函数identity。
4. 当前create_claim在创建后write/close失败的生产调用方、当前sealer/当前profile的拒绝点，不能用历史V7测试替代新run。

CPU测试可替代HTTP/浏览器/原生/GPU外部边界，但不得mock被审查的monitor接线、清理判定、终态装配、candidate_membership和budget副作用判断来制造通过。若需抽helper，它必须是生产run真正唯一调用的薄边界，直接测试同一边界且证明调用方接线；不为测试新建通用运行框架。列每个节点→实际生产owner→Oracle→负例→收据/清理，不用字符串存在或exit0替代行为。

## 交付与后续验证

仍SOURCE_ONLY：不导入候选、不pytest/build/模型/GPU/服务/浏览器/预算动作；只静态源码/AST/JSON与显式Git提交。先红测试源码提交，再实现与精确NOT_RUN收据。按最新main治理合并保留b3b7a67f历史候选，不reset持久化WIP23bd8da或他人文件。返回完整SHA、准确节点列表/peer/helper hash、影响图、合同变化none及未验证项；不宣称任何Major已独立关闭。

Codex收到后封存fresh source/tools/guard/node/输出/root ACK，执行一次集中反馈、受影响组合和独立复算；新runtime/native改动另需有界零模型原生影响验证。真实模型运行等资源满足及离线门禁/源审查后再派生有限子授权，不复活rc07-live01。原189/29/门限/全局预算不变。首次429/审批拒绝立即停，不循环换包装/模型/配置，不要求root自动接手实现。
