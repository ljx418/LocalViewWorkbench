# M1-A 同一纠偏批的剩余根因收敛
状态：CODING_ONLY。基准2b541d86483f6c425fbeb85cec2686f4dccc5178。原审/纠偏/失败与计数保留；不是重置次数或新Stage。
## 复盘及调整
两轮后新鲜集合已通过实际页面，原六项五项确认关闭；未退出根因是只测新v1迁移，未覆盖上一候选真实v2可写状态，以及以本进程事件表推断另一个服务实例已退出。独立命令未执行还暴露控制器输出父目录缺失。下一轮同一集中包只修这两条生产路径及执行准备，不按问题重复跑GPU或全套E2E。
## M5：历史可见与用户显式修复
新GET /api/v1/scenes/recovery-set?media_ref_id返回SceneRecoveryView={current_set:原SceneSetView,source_start_pts,source_end_pts,reason:LEGACY_PARTITION_INVALID}。只有所有成员各自来源/真实PTS/身份完整但集合不连续时返回；正常集合拒绝。该接口只读，不自动篡改旧人工选择，不将断档集合通过正常current-set。
新POST /api/v1/scenes/repair，严格{media_ref_id,cuts_pts:[整数]}，cuts数量必须为成员数减一，保持成员/编号/逻辑ID。If-Match绑定展示的旧集合，Idempotency-Key绑定整个请求；服务端重核登记原片。首尾固定核验origin/end，内部所有cuts为单调实际源PTS，新集合整体验证后短事务一次追加受影响human revision、CAS heads/current_set及审计/幂等。审计operation=move：这是一组边界move，沿既有不可变审计DDL，不伪造split或merge，不改旧表/manifest。旧历史完整保留；不明确用户确认不得写。
页面正常current-set若SCENE_TIME_UNVERIFIED则尝试只读recovery-set；显示历史各镜头与断档警告/源范围，正常拆合/单边编辑禁用，单独输入全部内部边界并明确确认恢复。未修复不进模型分析。新路由先于动态{id}注册。
## M6：持久队列截止而非本地内存孤儿判断
queued intent创建时在既有details_json写queued_until，值为创建时刻+4800秒（32槽×150秒执行lease），不改变strict Job/表形状。旧queued没有该字段时，以持久created_at+4800秒作保守截止；字段坏值拒绝，不把坏格式当到期。GET/startup/claim仅到持久截止才协调queued为interrupted/released，未到期不因self._events缺失中断。
本实例只执行自身已登记Event的queued intent；其他实例读/查询不会领取或重放。claim仍复查unknown屏障、活attempt、queued截止；running lease原规则不变。崩溃queued可能等到截止才确定中断，页面如实展示queued；显式取消仍可结束尚未执行项，不承诺瞬时跨实例重启接管。
## 检查及权限
单个CPU批验证真实旧v2断档形状、明确恢复/旧历史/源和ETag负例/事务回滚，以及两独立SegmentJobs共享SQLite、GET/claim前后状态/无自动执行/过期收敛。frontend实际SceneTimeline恢复显示/禁用/显式确认及旧互斥回归，类型构建。
既有guard/controller；输出父目录在执行前创建且输出本身不存在；冻结时核对该前置，不能改控制器以绕审批。原独立52项未执行仍NOT_RUN，不改旧日志。
本包不授权服务/浏览器/native/GPU/模型。受影响真页面证据复用范围由独审判断；需要新运行另封存有限子收据，不推断无限尝试。正式189/29/MS01–08、语义Major及人签不变。
