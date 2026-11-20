# RC-FINAL · review07集中纠偏协议

冻结负责人：Codex。治理起点main `84370c52da3e0b5eae475159250dcf1a34dd9ab6`；资源产品比较基线 `1f55a4687a392c002538e135863ad71ec87b3376`。持久化 `23bd8da803903370be3b154a8cf21b9cc8f145a8`不进入本包。

## 两轮后复盘与本次调整

此前成功路径141定向/295后端/真实22项不能证明三类失败边界。根因是生命周期所有权跨层、终态观察被取消、集合权威来自待检工作树。下一轮不继续复制V7后逐点补丁；仅抽出下面三个有界职责，接入一个新profile。历史V7/sealer/收据保持原样，不扩建通用平台。三个问题一次实现、一次汇总审查；新增问题按根因合并，不逐文件启动完整验收。

## I1 · 连续监测停止/排空

Owner：`tools/execution/`内小型监测辅助模块；调用方为`reports/resource-cleanup/next-profile/`内新profile。资源探测本身继续使用生产`app.resources.snapshot`。

- 输入：异步snapshot、固定间隔、单调时钟、资源阈值和排空deadline。输出：所有已发出观察的结果/错误、已发出/已完成计数、排空状态。
- 状态：NEW → RUNNING → STOP_REQUESTED → DRAINED或UNKNOWN。stop只阻止新观察，不能取消已发出的snapshot再称排空。等待间隔可被唤醒；先检查停止标记，再发下一个样本。
- 单个进行中snapshot由保留的task承载，等待deadline使用shield或等价机制；超时保留task身份/未完成事实，不虚构完成或静默丢弃后settle。受控执行器外层仍有总deadline。
- teardown保持监测至生产关闭和最终探测完成，再请求停止并排空。迟到错误、GPU>=23552 MiB、可用RAM<2048 MiB均追加阻断记录。最终独立三样本合格不能抵消监测错误；baseline+1024的最终规则不变。
- 只有全部已发出观察有可证明结果且无错误，才能参与known_terminal；未知排空保留原reservation。先持久prepared证据，再结算，最后写终态；不回退review06已闭合协议。

Oracle/负例：用真实事件屏障令snapshot已在线程中执行，最终三探测先返回合格，再释放迟到错误/违规。断言新profile保留该结果、拒绝PASS且不调用settle。另测迟到成功、stop与间隔竞态、排空超时、exact/one-over及无重复排空。模拟只证明这些分支，不冒充GPU实测。

## I2 · 原生控制不写未验证路径

Owner：`native_runtime.py`平台适配和`runtime.py`生命周期。选定原始wrapper的匿名stdin/stdout管道，停止请求不再使用`.stop`文件；不根据可伪造的owner文件决定是否可以写磁盘。

- runtime.spawn持有原始asyncio子进程对象、stdin写端、stdout读端及单独的协议reader。wrapper用异步/非阻塞读取接收有界单行nonce停止指令；EOF也是仅停止自身Job的请求。不得阻塞Get-NetTCPConnection/Job循环，不引入任意命令。
- wrapper先执行原有root隐私验证，再创建Job；stdout用固定前缀JSON帧承载nonce与有限阶段值。普通输出不能被解析成成功。ROOT_READY只能在隐私验证完成后发出；JOB_STARTED只能在原进程已附加Job并保留句柄后发出。相关记录必须来自原始保留管道，而非从磁盘自认证。
- 外层异常协议严格区分PRELAUNCH_REFUSED和UNKNOWN。只有代码路径证明在任何Job/原进程创建之前失败，且原wrapper已退出，才能报告prelaunch拒绝已协调；进入Job创建后不得再发prelaunch拒绝。管道破坏、非法/不完整/重复矛盾协议、超时均保留待协调状态。
- stop/启动失败/超时/close均仅向原wrapper管道发送有界nonce并等待原进程；broken pipe需结合持有的进程退出和协议状态处理，不能无条件成功。ROOT_READY后仍保留原native nonce/PID/birth/Job-empty终态证明与wrapper退出；管道ack不能替代Job为空证明。
- 未通过ROOT_READY时不读取/信任该根的伪造owner证明。不得向被拒绝root写stop/log/诊断或补mkdir；拒绝的目录/文件前后字节保持。空根/权限错误不得遮蔽成裸FileNotFoundError。未知时不杀任意PID、无条件清空native或lease。
- `prepare`可返回新增内部协议数据，旧公开HTTP DTO/Job合同不变。spawn_override测试注入路径与已有行为必须明确兼容。owner证明的每代nonce/PID/birth、独立早期监听记录与清理仍适用。

Oracle/负例：预置可写拒绝根、坏ACL、reparse/junction、缺失根；分别驱动公开start失败、close和timeout生产路径，比较目录清单/文件hash并断言零控制路径写入。伪造owner文件不得绕过ready；验证异常阶段不能错误降为prelaunch。正常管道stop、EOF、broken pipe、部分行、重复/错nonce及Job已创建后异常，必须有明确已知/未知终态。Windows原语行为另做本机零模型有界验证，WSL模拟不得替代它。

## I3 · Git候选完整集合

Owner：`tools/execution/`内候选成员辅助模块，新sealer及新profile共享；独审自行枚举复算。

- 输入：完整candidate SHA、包前缀、冻结的路径选择规则、manifest条目及工作根。先验证命名Git commit类型，再用`git ls-tree -r -z`枚举其树，禁止根据工作树glob派生成员。
- 规则：后端app全部受跟踪.py、frontend/dist全部blob、templates受跟踪.txt、bridge受跟踪.py；显式加新profile/sealer/profile文档/控制器/authority及所用tools/execution模块；固定样本`reports/unified-media/dev-image.png`单列但同时校验。
- 先比较期望集合与manifest集合完全相同，再核对每个blob类型/摘要/工作字节；拒绝重复、额外、缺失、symlink/submodule、越界路径及不完整Git对象。必需根为空或固定成员不存在也拒绝，不能用空集合“相等”放行。
- sealer在创建输出、claim、reserve和启动之前完成集合及字节验证；profile在claim前再次验证，在每个受控模型/原生准入点复验。工具路径/哈希仍绑定实际Git，不允许懒下载对象。

Oracle/负例：从独立临时Git仓库/候选树删除已跟踪CSS或模块，再仅枚举幸存工作文件，要求sealer和profile均在reserve/claim/启动前拒绝；补测缺样本、额外/untracked、篡改后重算manifest摘要、重复成员、空必需根与正常集合。断言claim/ledger/进程/模型副作用均为零。测试不能只对一个手写subset调用比较函数。

## 执行与证据计划

第一批只编辑/审阅源码，不导入候选、不pytest/build、不启动服务/模型/GPU或修改预算。Claude提交候选及稳定node清单、失败复现方案，Codex再绑定该SHA、工具、完整命令、节点、环境、输出根和root ACK。随后一次受控离线批次：先对基线复现三缺陷，再同Oracle验证修复；兼容性变化必须明确解释基线复现入口，不能把ImportError当预期红。

离线先跑`lvw/tests/test_cleanup_review07.py`和其直接受影响native/runtime/profile合同负例，再覆盖原141定向与295后端中共享路径。准确节点由候选交接清单冻结；不能靠数量相等证明同集合。前端字节无变化时只提供Git树影响证明，不机械重跑构建。新profile先用定向故障证明I1/I3及receipt/reservation路径；真实运行前必须这些门禁全绿。

真实计划：Windows拒绝根/管道/Job有界零模型probe；如共享native控制行为需要，本机代表性loaded完整路径最多一次，预算上限保持2模型动作、2代受控Ollama、1API、1headless、0完整Stage checkpoint，独立私有根与有限360s子授权，端口/样本/工具/候选精确绑定后才发出。此为计划上限，不是本文件生成授权或开始消费；实际受母授权余量控制。不得复活旧run或重置计数。新候选真实证据不得拼接旧22项凑通过。

独审输入：冻结包、新候选、差异/影响映射、原始红绿命令及收据、新原生/真实证据、旧闭合项回归映射。独审只读候选且隔离运行；逐项报告07-1/2/3和旧安全义务，不直接修改实现。不自签Stage PASS。资源增量闭合前主线保持暂停；闭合后另核验持久化WIP及正式R1前置。
