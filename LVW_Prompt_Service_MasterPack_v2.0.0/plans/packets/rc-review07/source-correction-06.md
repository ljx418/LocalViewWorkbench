# RC-FINAL 独审10集中纠偏06：关闭实际调用方缺口

输入候选 `ff6b791f06eca15176421fee4b7ac72250dadf17`；原Task `task_8a1f96ceb8f3` / dispatch `ctx_fe422181d8b5` / Run `run_f2cd2a2d7fcd`。继续同一Workpack，不重置计数、预算或失败历史。正式189/29、公共合同、V1路线和独立审查权限不变。独审10原报告为正式输入，目录 `reports/resource-cleanup/independent-review-10/`。

## 门禁负责人核对与两轮复盘

Codex核对native身份分支、generation_audit/root_facts_proven、NTFS审计、tool selection、ledger PRAGMA与authority原DDL、两入口ROOT推导后，接受独审10的09-1至09-5为尚未关闭的Major。CPU12全351及独立78均通过，证明现有测试执行与清理，不证明遗漏触发条件。09-1的float/bool/cancel、09-2排空后装配、09-3七工具/列类型、09-4 helper枚举等已取得实质进展；保留五个原问题ID不代表这些修改无效。

复盘结论：重复返工主要发生在“helper规则正确，实际入口没有完整使用”和“负例提前因另一原因失败”，不是一次约84秒CPU矩阵耗时。此前纠偏05已列出多数实际入口义务，但实现收据没有逐条给出驱动与Oracle，root在组件全绿后才由独审发现接线缺口。此次不扩建Harness，不新增产品需求，不继续逐项修复/逐项独审。按下面三个边界整包交付：协议owner；终态/证据owner；副作用前准入owner。所有遗漏触发集中到现有生产驱动，采用参数化，不复制一套平台。

先补最小实际触发反例源码，再修生产owner，再提交一份逐项覆盖表。独审前root检查每条是否真实经过入口和最终判定，任何被早期无关异常遮挡的负例不得作为关闭证据。实现者普通错误反馈留在原窗口；封存、明确CPU ACK以后才允许有界自检，不能复用已消费CPU12 ACK。SOURCE_ONLY不是允许自行pytest。

## 修改边界与限制

沿用纠偏05允许文件：`lvw/backend/app/{native_runtime,runtime,provider}.py`（provider无必要不改）、`tools/execution/{candidate_membership,monitor_drain,cleanup_terminal}.py`、`reports/resource-cleanup/next-profile/{live_harness_next,seal_next01}.py`及同目录profile.md/baseline-reproduction.md/source-receipt.json、`lvw/tests/test_cleanup_review07.py`和此前允许的两个旧fixture运输适配。优先只改真正相关owner。禁止改authority、CPU runner/controller/ACK、历史证据、native probe、公共API/Job/DTO/状态枚举、固定分母、Stage manifest、执行坐标或持久化工作区。所有helper pin按最终实际源码更新，避免循环pin。

仅源码、静态AST/JSON、显式Git提交；不运行候选、pytest、build、native/model/GPU/browser/service/网络/预算动作。交付后root按真实节点和耗时封存一个或有限分组的既有CPU执行请求，届时另给精确ACK；不得自行拆分、增加重试或执行次数。源代码反例未执行就写NOT_RUN，不声称已红。首次429/审批拒绝立即停止并上报，不包装或换路由。不得自动由Codex接手实现。

## A：协议身份（原09-1）

保留合法无身份STOP_REQUESTED。JOB_STARTED绑定后，任何携带PID/birth的后续帧，除了精确正整数校验，还必须与原绑定一致；不能仅LISTENING/JOB_EXITED分支比较。矛盾不能被之后合法JOB_EXITED/EOF/磁盘proof洗掉；原启动前拒绝、stop与取消custody规则保留。新增exact-int异PID、异birth、字段缺半负例；至少一个由真实runtime及公开ASGI准入证明不发布新lease/lease_acquired、不发送，原lease不覆盖。不要只parser断言。

## B：终态与清理事实（原09-2及09-5相关项）

1. pathname absent不得赋值为owned cleanup。当前run没有generation root删除动作，最小修复为消失即缺证并retain；不要为使其通过新建清理服务。若沿用已存在owner的删除事实，必须有本轮nonce/原根身份/真实动作结果，不能用存在性推断。新增“有早期隐私证明→reconcile后在final probe await期间移走根→原路径缺失”的实际run负例。它区别于已有alias负例。
2. NTFS只读事实读取先用现有路径转换规则将WSL路径转换到同一Windows根；失败为unknown。记录并校验所有ACE类型，不能先滤掉非Allow项再宣布privacy一致。复用native_private既有规则/等价同源谓词，不改变协议或扩大ACL竞态保证。CPU只替代外部转换与PowerShell响应；真实NTFS仍需后续有限原生验证。POSIX分支不得依赖Windows。
3. 真实run驱动注入晚到健康高样本，确保其由真实monitor dispatch，在stop排空后进入prepared series/peak/count；不以传入预装配数组替代。分别覆盖drain失败/unknown、provider归档写失败、isolated pending/lease残留、root缺证、claim close失败。每项单独证明到达目标谓词，其他必要条件健康；尤其lease负例不得被run体AssertionError掩盖。claim close失败需fd归属/关闭证据，无body/send，原错误保留。
4. 健康两次真实隔离authority debit、prepared→settle→terminal正例保留；所有失败retain、真实原账零写入。fixture字符串PASS_REAL_LOADED_RESTART_IMAGE始终标注合成，不冒充真实模型/UI。

## C：实际入口副作用前准入（原09-3/09-4及09-5）

1. 七工具共用同一选择规则。PATH选择的git/nvidia-smi/wslpath缺失时，即使ACK绑定文件存在也必须拒绝；只有真实调用方显式使用的路径可作为fallback。Python实际解释器、固定Ollama、显式Chromium及现有PowerShell fallback保持。不为该修复重构所有runtime工具配置。
2. ledger只读结构验证补齐未改authority INSERT实际依赖的默认值：calls/checkpoint/elapsed为0、active为1。允许语义等价的SQLite常量表示，不接受NULL或其他值；不创建/修复/升级DB，不修改authority。先证明schema再输出/预留。名称/type/PK/alias/identity原检查保留。可查询DDL/PRAGMA作事实，不用写一行来“探测”真实原账。
3. sealer与profile保留原始入口路径/包根，在resolve丢失信息之前检查其自身及祖先别名；实际membership caller必须收到raw root。不仅增加直接helper测试。对规范路径的命名树/工作树精确成员与hash校验保持。拒绝发生在out/private/claim/reserve/start/send前。
4. 用actual sealer main和profile run驱动一个集中参数化准入矩阵：ACK缺/false、缺工具/错选、ledger缺默认/错结构/alias、working-root与祖先alias、真实遍历PermissionError。可替代只读外部tool lookup、OS scandir、原账路径绑定等边界，不能把准入owner/被测验证器mock为拒绝。断言所有禁止副作用计数为0、隔离fixture账/计数不变、无out/claim。真实累计账不得访问为可写。

## D：ASGI竞态与交付覆盖（原09-5）

使用实际FastAPI analyze→service/runtime/native owner。在inventory和snapshot等待点注入：stop意图（ACK前）、EOF、reader取消/错误、真实managed代际替换、已有lease；沿用真实状态转换，不仅调用runtime.stop代替每种事件，不将guard callback固定False。不发布新lease/lease_acquired、不send且原lease保持。健康managed/external和正常恢复正例保留。参数化复用既有transport，避免每个案例启动新一套服务。

保留原351节点与其断言/参数，不skip/xfail、不缩分母。新增参数节点形成一张精确表：原finding/subtrigger → 实际入口/owner → 等待/注入点 → 独立Oracle → expected持久终态/清理 → node ID。标明每个节点是否真正到达最终谓词；不许用co_names/源码字符串/签名存在证明运行接线。新增节点数由义务决定，不人为追求数量。

## 同一窗口交付

先提交新增反例，再提交实现，最后仅导航收据。给出三个commit、变更文件、实际精确node IDs、静态检查命令/退出码、未执行项、风险与CPU执行分组建议（root最终封存）。直接向原dispatch汇报中间交付，保持原Task开放，等待root反馈；不要提前worker_done关闭实现上下文。全部机器运行NOT_RUN直到有新ACK和原始收据；不自签StagePASS或宣称Major已由独审关闭。无需泛读所有历史文档，读本包、独审10和对应源码，按需查询旧义务。

Placement: this machine (local), original visible ClaudeCode workspace authorized by the user.
