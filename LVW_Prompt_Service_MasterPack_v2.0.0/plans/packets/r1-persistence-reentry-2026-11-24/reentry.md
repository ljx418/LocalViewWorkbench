# R1持久化接续：范围、架构及执行准入增量

用户2026-11-24的active goal明确恢复主干。当前Stage仍R1、父Workpack仍WP-R1-U3，继续原WP-R1-U3-PERSIST-01，不激活M1/V2。本增量保留原packet-01/02架构、PP01–PP16、public DTO、版本1存储、错误码和原manifest。仅刷新治理/已交付资源接线基线、源码合流和下一次有限执行计划；不回写历史冻结包。

## 架构和兼容约束

唯一SQLite owner仍storage/repositories，media负责上传副本、shots负责草稿CAS、revisions负责不可变快照。保留源hash和派生副本hash的区别，分析不得隐式改写人工版本。首包仍不持久化Job/ModelRun，不用不受绑定的model_adopted伪造来源。

以baseline.json绑定的最新root后端作为资源接线基准，复用23bd8da的7个后端持久化文件和16测试源码。main.py需语义合流，保留generation_getter、provider admission_guard、runtime active_job_getter、AnalysisService(media,provider,runtime=runtime)、service/runtime shutdown。不得直接用23bd8da整文件替换新main.py。源数据、原报告和未知未跟踪文件保持不变。

允许修改main.py/media.py/models.py、storage.py/repositories.py/revisions.py/shots.py及test_r1_persistence_slice.py。其他app/*.py仅可精确同步baseline.json列出的root字节，不得改写其逻辑。根目录版本声明、公共合同、native/runtime/provider/service逻辑、旧测试、tools和frontend不在首包实现范围。新增实现收据仅放reports/r1-persistence/reentry-01。独立工作区中使用Git提交明确文件，不执行checkout/reset/clean或批量add。

首包成功后，在同一R1中冻结薄UI保存/记录选择/重开包，沿用上述存储owner与canonical API。必须区分人工稿与模型采纳来源；若已有版本1合同不足以保存绑定模型结果，应先给出兼容来源方案，由root裁决必要增量，不填假source_run_id，不把机器采纳偷偷记human。公共合同变化保留硬停止。UI包不能提前激活，也不能把后端PP通过算页面交付。

## 精确验证计划与root ACK边界

PP01–PP16节点及Oracle逐字复用原04-acceptance-matrix.json，本增量baseline.json保存其nodeids。首个CPU批次仅这些16节点和必要执行边界负例；后续按影响冻结既有相关回归，不重跑RC完整模型链或旧N1全矩阵。

执行器复用已有bounded_exec.py及受控CPU/文件写入guard的机制；只对本包适配必要的SQLite/ASGI in-process能力，不建设新Harness。正式候选出现后root冻结实际执行器字节、精确pytest argv、环境、scratch/输出根及有效期，并给root ACK，才可导入产品/收集/测试。原SOURCE_ONLY许可不会自动扩展。

有限CPU边界：每次最多120秒，线程上限1，仅synthetic媒体和全新私有临时SQLite/pytest目录；模型/GPU/真实网络/原生进程/浏览器/原用户DB/原母账本访问预算均0。允许SQLite本地连接仅指向核验过的scratch根下常规文件，拒绝外部文件、别名、共享URI及既有用户数据；临时WAL/journal伴随该根。ASGI TestClient不得触发实际TCP连接。asyncio内部自管self-pipe与测试fixture能力如必要必须具体绑定，不一刀切封禁使入口不可运行，也不放开外部网络。SQLite原生文件I/O与Python audit不是OS沙箱保证，保留合作代码审计和精确源码哈希。

先验证公开入口保存/重开及实际SQL，再覆盖事务回滚、并发CAS、不可变修订、幂等/分页、文件失败清理和旧API兼容。失败与stderr保留，不能只看exit0；原PP分母不缩小。候选修复后重新封存，最多两个有新进展的局部纠偏批次；两轮无进展按既有政策先复盘，不循环调用。额外批次并非新授权额度，全部仍受原母授权预算及停止条件约束。

## 立即派发的动作

先仅整合上述源代码和测试源码，产生精确新候选，回报变更清单与baseline同步证明。使用原Task/Run进行接续；通过orchestration ask向root请求候选对应的执行ACK，保留同窗口等待反馈，不先自行pytest/compile/import/DB调用。root随后按上述边界派发有界CPU自检，普通修复由实现者直接读日志，同包连续推进，集中独审。

首次429/审批拒绝立即停，禁止自动重试/供应商切换/Codex接手。保护WIP，任何范围/公共合同/未知清理问题一次性汇总给root。只有真实门禁全部完成后，才推进薄UI包并最终交付人工体验材料。此文件是代码合流准入与执行计划，尚不是具体候选的runtime ACK。
