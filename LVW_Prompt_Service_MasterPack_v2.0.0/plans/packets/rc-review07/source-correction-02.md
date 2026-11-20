# RC-FINAL 第二轮反馈、架构复盘与集中纠偏02

Codex架构/门禁负责人裁决；不是独立审查，不是Stage PASS。输入候选`f8109d6a38d4f2c46efbaedb797bea121c875ff5`，产品父提交`a64cb2ac0c27451088b2fe8fd8b1a54363a17825`。本次仍处理07-1/2/3及其必要安全回归，不激活R1持久化或多镜头。

## 真实反馈

`reports/resource-cleanup/next-profile/cpu-feedback-03/`封存了候选964文件、50个新节点、146个既有节点，以及单独标注来源的1个root补充API节点。197实际收集：192 PASS、5 FAIL、0 SKIPPED/NOT_RUN。controller exit1/reaped，16.591秒；160个Git/Python夹具子进程全部回收，无强制清理。模型/GPU/原生模型服务/浏览器动作均0。50节点保留前候选全部34节点。旧146节点均通过；不能据此宣布新的真实生产路径通过。

失败应集中处理：

1. `test_07_2_protocol_error_never_makes_the_generation_usable`把异步`runtime.status()`直接下标，未到达状态Oracle；在同一受控事件循环内await，并显式收尾pipe reader/stderr/子进程传输，消除本轮Event loop is closed警告，不只证明PID已回收。
2. `test_07_3_sealer_refuses_before_claim_reserve_and_start`未传入测试仓库实际prefix，先触发REQUIRED_ROOT_EMPTY；同时可信加载产生的MembershipError与测试独立加载的同名class不是同一类型。必须用实际调用owner的类型或稳定错误码证明**删除指定成员**导致拒绝，并保留claim/reserve/start全0；不能仅catch任意Exception。禁止退回未校验普通import来迎合测试。
3. `test_07_3_profile_refuses_before_reserve_and_start`同样是可信模块实例的异常类型不同；实际已拒绝缺失templates/index.txt。按实际owner检查精确稳定错误，保留副作用0。
4. `test_07_3_candidate_must_be_a_commit`调用多传位置参数，TypeError未到达Git对象类型校验；用tree对象作为candidate_sha正确调用，再断言NOT_COMMIT等真实稳定拒绝，禁止接受TypeError。
5. root独立补充节点`test_bad_managed_protocol_never_reports_model_ready`确认产品缺口：生产ProtocolState先建立合法帧再注入外国nonce；真实GET /api/v1/readiness仍返回ready=true。测试停在该断言，后续status/analyze负例尚未执行，不能宣称已复现所有后续错误。源码同时表明runtime.status.model_ready仅看provider+pending、service.ensure_resource_admission仅看lease+cleanup，未接入原生协议异常。本轮不是真实Windows原语证明。

## 两轮未退出后的架构/范围/Oracle复盘

第一轮CPU170/10，第二轮192/5；有新证据且失败数减少，但测试代码接线仍占4项。原因包括异步生命周期未在同一个scenario收尾、可信加载后class身份改变、合成仓库prefix与真实包前缀混用。继续重写平台不会解决这些问题。保留单一runtime协议owner、可信字节加载、现有公开service准入入口；修复测试调用，不放宽负例。

生产缺口来自owner边界遗漏：C2要求异常不可用，但允许修改范围未包含实际消费该状态的service准入。仅`native_view={}`/`current_generation=None`不能证明公开分析被拒绝。作为同一C2内部安全义务，架构负责人明确追加**唯一最小生产文件**`lvw/backend/app/service.py`，只允许在ensure_resource_admission接入runtime统一的内部原生准入判据。runtime.status与service使用同一判据，避免复制协议解析；不改public Job/DTO/枚举/错误合同，不新增平台。main.py现有readiness已调用service guard，原则上不必改。

判据应拒绝坏nonce/身份/顺序、reader失败/终态未知、管理代际尚未就绪或失去可信控制，不把不可信代际当external Ollama；无本项目代际的正常外部服务仍按现有范围工作。明确区分合法启动中、正常已退出/已协调prelaunch refusal和未证清理，不无限阻断已知安全终态。保留允许清理的路径；不得因拒绝分析而使唯一原始停止管道无法使用。失败时公开ready=false，runtime模型ready=false且原因稳定，POST analyze在创建job/idempotency/cancel或发送Provider之前拒绝；人工稿/上传/健康接口可用。现有合法活动lease语义不回归。

这是已授权资源修复的内部接线调整，不改变产品目标、189/29、父预算、安全门限或真实运行授权范围；无需新增人批。原contract新增addendum和单文件允许项，历史冻结包/旧收据不改写。

## 实现交接（唯一可见ClaudeCode）

从保留的f8109d6a候选合并本纠偏包所在最新main治理，禁止重置/复制旧源码。一次完成上述5项；原C1–C5仍全部有效。允许文件为contract原范围、fixture-adaptation-01、source-correction-01及本增量的service.py单入口接线。root补充测试在主控报告目录只读，可把相同生产义务加入候选test_cleanup_review07.py；不得修改root Oracle。保留全部50节点和既有146节点/断言，新增节点单列，不skip/xfail，不catch无关异常当PASS。

补充公开API负例应按就绪/status/submit分别到达Oracle，并覆盖健康外部服务不被误拦、合法自管服务可分析、坏协议不分配任务且不调用Provider、人工稿不变及可继续清理。不要只测内部函数。可用CPU fake/pipe peer明确标识，不冒充原生Windows证明。

仍为SOURCE_ONLY：只写实现/测试/收据，不导入候选、不运行pytest、模型/GPU/服务/浏览器或预算动作。返回新候选完整SHA、准确节点清单、影响文件与未验证项。Codex另行封存fresh source/tools/peer/节点/输出/root ACK后执行受影响反馈和组合。离线绿后再零模型Windowsprobe、有限真实路径、隔离独审；不为每个文件完整Stage检查。首次429或审批拒绝立即停止，不换包装/模型/配置绕过。保留相同Task/Run和失败记录。

## 退出顺序

源码纠偏 → 新候选精确离线验证 → Windows零模型拒绝/控制probe → 原母授权预算内有限真实加载/UI清理路径 → 隔离独审关闭全部Major → 恢复保留的R1持久化候选三方集成准入。任一步未通过不得提前宣布后续已完成。
