# ADR-26：M1连续边界与拆分合并的兼容增量

状态：架构负责人冻结用于同Stage纠偏实现；不是产品PASS、用户体验签署或新增真实运行授权。2026-12-01。需求依据为现有MS02，独审ctx_19e0fc437ee3已确认M1-A-M5；非新增产品范围，不降低任何门限。

现有canonical Scene PUT只承载一段边界，原实现可产生间隙；缺少拆分和合并入口。保留canonical Scene/Job/body及Scene强ETag，使用contracts/candidates/m1-scene-topology的独立前缀Schema与additive overlay增加GET current-set、POST split和POST merge。新写接口使用集合If-Match和Idempotency-Key；旧PUT继续校验Scene If-Match，并原子追加所有受影响邻段修订。

当前集合须为已核验源范围上的1–12段连续半开区间，首尾不隐式裁剪，内部边界来自真实解码PTS。拆分前段保留原逻辑ID、后段新ID；合并保留首段ID，退出成员仍能按旧ID/修订历史读取。全部旧raw、人工稿及绑定保留，过时绑定不得采纳为当前结果。多head与集合指针均在同一短写事务CAS，失败全部回滚。

集合视图显式提供set_id、media_ref_id、有序SceneRevisionInfo及强ETag，不能与Scene ETag混用。复用不可变scene_detection_set/item及current_set，job_id表示原检测来源；私有增量表记录集合编辑、父集合及冻结幂等响应。实际v2上新增私有结构必须严格准入、先一致性备份、事务安装，不改写旧迁移脚本或凭DDL声称已迁移。

该决策只修复既有义务和兼容接口缺口。Codex负责实现；原隔离审查者集中复验；M1-B/C、完整R1/R2、MS01–08、189/29、原质量Major及必要人签仍待。所有真实动作仍须原母授权范围内的候选/工具/输入/预算/清理有限收据。
