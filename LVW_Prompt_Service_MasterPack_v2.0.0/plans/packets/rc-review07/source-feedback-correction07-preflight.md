# 纠偏07集中源码预审：封存前修正已确认缺口

原Task/dispatch/Run与预算不变，GPU hold ACTIVE。已读候选12e9ca86a4d05f393067bb286354652776bd5611实际profile diff和test驱动，未执行候选。POSIX current/prior device-inode-uid匹配、root_missing不伪装删除、ledger证明移到首个ledger_row前均已实现；下面是root直接核对的剩余问题，一次处理后再封存，不开额外测试轮。SOURCE_ONLY范围仍纠偏07允许文件，不改生产runtime/authority/runner/旧报告。

1. **工具新增参数会KeyError。** profile/sealer的expected_reason若先用dict[trigger]索引，再在if trigger.startswith(tool_unselected_)里改值，新增tool_unselected_git/nvidia-smi/wslpath不在dict中，if之前已失败。先按分支选择目标marker或用完整映射；每个单工具缺失仍断言精确工具名。
2. **tool_wrong被seal mismatch提前遮挡。** profile用例直接重写tool-bindings.json，真实validate先比较bindings_hash，会在选择规则之前CHILD_SEAL_MISMATCH；这不是错选工具谓词。保持healthy child与bindings不变，仅在真实外部选择lookup边界令实际选中工具变成不同路径（其余健康），让共享选择器真实拒绝ROOT_ACK_TOOL_SELECTION_MISMATCH。不要修改被测验证器或对tampered fixture重签绕过授权；保留独立child_tampered用例证明seal拒绝。
3. **生产run custody在赋值前捕获了旧/None process。** spawn_with_custody内process=await real_spawn(...)之后，runtime.start尚未执行self.process=await self._spawn()的赋值；_capture_generation_custody(self,self._native)仍从self.process取值，可能None/上一代。必须显式传入刚返回的原process，并保存其transport、与当前native匹配的reader tasks；不要通过提前改生产self.process来改owner语义。真实alive/清理成功或失败后每代原引用都能收尾。
4. **inventory等待点缺口仍在。** 原test_10_5对reader_eof/cancel/error/occupied_lease设point=None；新增test_10_6只覆盖snapshot，typed两个例才覆盖inventory。因此缺WAIT-I的这四类。补复用driver的inventory四case，保留原早期拒绝例；point已指定的后等待case不能在setup阶段先取消/置错reader或占lease，必须进入该wait后触发目标状态再release。coverage_table211行文字不能替代这些实际路径。仅补原纠偏07矩阵内的缺项，不扩表外组合。
5. **NTFS不能用stable_identity真值作代际证明。** 当前return bool(ntfs_acl_proven(current) and current.get(stable_identity))没有比较original/current稳定文件身份，等于留下另一个True逃逸口。当前owner不采集这些身份时明确False/unknown；只有真实采集的具体volume/file tuple及原capture精确相同时才可证明。按原包本轮不新增外部工具/Windows平台；纯ACL helper正负例保持独立职责，真实NTFS仍待受控原生验证。
6. **关闭请求不等于FD关闭。** _finish_peer最终只检查transport.is_closing；原警告恰好包含closing但fd open。保存原stdin/stdout/stderr的实际pipe引用/FD身份，有界等待实际关闭并断言closed/原FD对象不再打开，不能仅is_closing或聚合count+1。失败报告原PID/nonce/node与具体未关闭pipe/task，不能吞异常后当成功；原业务UNKNOWN/拒绝结果保持，不回写已知终态。复用现有helper，不改生产_close_control_channel。
7. **节点表delta不一致。** 当前完整静态列表179相对CPU19真实152确为27新增，但test_nodes.new_node_ids只有13（漏原参数化函数新增的14个参数节点）。下一ACK需要完整27及继续补齐后的所有delta；从最终完整列表与原152集合差派生，不仅列新增def的参数。保持原152全部存在。不要把静态列表称实际collection，权威计数等受控执行；coverage_table可多行对应同node，但准确说明覆盖角色而非以行数证明功能。

修正后给最小source commit/导航tip、相对本候选的变更、完整节点delta、PEER_SOURCE AST摘要和上述七点的准确位置。NOT_RUN，不pytest/import/collect/repro/build/native/model/GPU/browser/网络/原账；不自签Major关闭。旧387通过属于旧候选，不与未来定向测试拼接。保持原Task开放，status/merge_ready后等待root新有限ACK；首次429/审批拒绝立即停。

Placement: this machine (local), original visible ClaudeCode window; user GPU hold remains active.
