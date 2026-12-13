# M1-A 集中纠偏设计草案

2026-12-01；候选bc87c229冻结。隔离审查文稿已列M1–M5和m1，但最终worker_done/回执尚待。本文件仅准备一份集中修复方案，不据未完成审查签署通过，不修改候选，不执行代码、服务或GPU。原44/23/110及真实CPU页面证据保留为各自范围组件事实，正式MS02未通过。

## 一个纠偏包，六类义务

1. **M1 / 同文件重复检测：** 当前File选择只登记一次；保存本File的media ID，重复检测复用。切换File才清理本选择的登记身份。页面重开指针与已保存人工head不被同字节新随机上传身份替代。重开历史集合和选择另一文件的身份不能混用。
2. **M2 / 领取前再次核对unknown：** submit准入仍保留；领取事务内，在创建attempt/调用decoder前重新核对持久unknown。已排队B若遇A的terminal/unknown，B失败RESOURCE_RELEASE_PENDING、无attempt、无原生调用；其自身无占用应released，不解除A的unknown。不能只检查active状态。
3. **M3 / 期限协调不只在startup：** 复用已有lease与cancel_epoch，在持久任务查询和领取入口协调过期任务；新实例启动时仍有效的lease到期后无需重启即可interrupted/unknown。不抢未过期lease、不重放、清理无证据不released。查询触发采用先读到期候选、必要时短写事务，避免无变化GET每次写库；不新建调度平台。
4. **M4 / 双向页面准入：** 时间轴入口使用App已有服务控制、配置/清理、保存/加载和分析互斥条件；CPU检测也反向持锁。父组件可见disabled与子handler判断一致，保留人工编辑/导出。禁止仅靠按钮样式或一个独立busy变量证明互斥。
5. **M5 / 连续边界、拆分、合并与顺序：** 以下新增兼容接口及集合写入协议先准确冻结，再编码。旧Scene/Job DTO、原文分母和既有审查不修改。
6. **m1 / 取消迟到：** 轮询和取消响应统一接受函数，核对当前代际、Job ID和终态优先级。已终态不得回退为cancelling，旧任务响应不得覆盖新任务；取消命令未知仍保持原任务追踪。

## M5 最小兼容合同方案（待root最终冻结）

保留GET scenes的items/next_cursor和GET/PUT scenes/{id}的canonical Scene与Scene强ETag；不偷偷给旧body加字段。新增独立前缀组件及路径：

- GET `/api/v1/scenes/current-set?media_ref_id=...`，固定local-shot-v1。返回标准envelope，data为`{set_id,media_ref_id,scenes:[SceneRevisionInfo],etag}`；按源时间/成员顺序，头部ETag与body一致，集合ETag绑定源身份、成员顺序、每个不可变修订ID/hash。
- POST `/api/v1/scenes/{id}/split`：精确body`{at_pts: integer}`，必需集合If-Match、Idempotency-Key和本机控制头。返回200同一集合视图。at必须是本段严格内部实际源帧PTS，原逻辑ID保留前半段并追加修订，后半段新逻辑ID/首修订；禁止空段，12段再拆即拒绝，不截分母。
- POST `/api/v1/scenes/merge`：精确body`{scene_ids: string[2..12]}`，唯一、有序、同源、属于当前集合且连续相邻。集合If-Match、Idempotency-Key和本机控制头同上。保留首段逻辑ID并追加组合边界修订，其余成员只从当前集合退出；旧逻辑ID、修订、raw、人工稿均可历史查阅，不删除。
- 原PUT Scene仍校验它的强ETag和revision=current+1、human/同源/同时间基。移动内部边界时，同事务追加受影响相邻段的配对修订，防间隙/重叠；首尾外边界固定为已核验源范围，不能通过此入口隐式裁掉首尾。所有更新对受影响heads作原ETag CAS，当前集合指针作原set ID CAS。UI成功后重新读取完整集合，以scene ID保持选中而非沿用数组下标。

新增路径使用单独候选overlay，原D0 overlay与canonical合同不篡改。Scene对象字段不变；不把集合ETag与Scene ETag混用。新public schema/内部DDL须经root架构裁决、变更记录和hash冻结后才写产品代码。

## 所有集合修改的短事务协议

先核对源副本身份；BEGIN IMMEDIATE内读取集合/全部相关heads，校验集合或Scene的对应If-Match、成员、实际PTS、连续性、源首尾、1–12项及revision。原子追加Scene修订、需要的新逻辑ID和新成员集合，CAS heads与current_set；任何一项失败全部回滚，不留下半套边界。

复用scene_detection_set/item/current_set保存成员版本，job_id明确表示其原始检测来源，而不是伪造另一次detect Job。新私有scene_set_edit审计/幂等结果表记录parent/new set、operation、request hash和冻结响应；更新/删除审计禁止。现v2数据库对该私有增量须保留名/形状准入、一致性备份和原子安装，不回改旧v1→v2迁移脚本，不宣称旧数据库已带此表。

新split/merge同键同载荷重放冻结响应、异载荷409；响应对应发生时的修订，不按最新heads重写旧响应。UI收到结果后读当前集合，防旧幂等回复覆盖较新状态。旧PUT的If-Match语义保留，不追加隐藏模型调用。

受影响分析绑定显示stale：边界版本变化、成员退出或顺序集合变化都不能被旧batch/adopt当当前事实；未受影响Scene版本保持。M1-B尚未接线时只建立可核对的身份/成员协议，不假称已有模型结果stale实跑。退休Scene可历史GET，不能直接重新作为当前分析或编辑入口。

## 定向与真实验证计划

CPU一次集中验证：同File handler只上传一次、人工head不变；A/B公开队列中A未知后B不创建attempt/不解码；新实例未到期→到期GET协调且零重放；App控制/保存窗口阻止进入CPU与正向准入；取消旧响应/终态回退负例；移动相邻边界连贯、拆分合并、actual-PTS/空段/跨源/非相邻/过期集合及12/13 exact-one-over；同键/异载荷、持久旧版本与失败回滚；既有R1稿件/真实输入hash不变。

复用既有guard、单子进程执行器、候选Git快照和精确节点；不扩大Harness，不跳/删旧用例。既有实现特有测试中允许断言的gap应改为正式义务所要求的拒绝或原子相邻更新，并保留旧失败和本次修改理由；不改固定MS02门限。

CPU/type/build通过后仅一次按影响的真实零模型短片页面补验，使用原授权合成VFR样本，覆盖共享边界→拆分→合并→同文件重检→重启重开，检查实际原生子进程/工件清理和人工稿。继承UI03修正后的关闭回调审计，不再重现已知finally丢账本问题。真实故障取消/恢复与模型动作另外按后续正式矩阵执行，本补验不冒充这些项目。

所有发现待审查最终清单确认后合并一次实施，保留189/29、质量Major、正式依赖与人签。禁止实现一个发现就单开一轮审查。
