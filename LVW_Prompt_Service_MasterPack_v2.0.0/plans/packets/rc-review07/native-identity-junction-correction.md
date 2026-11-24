# RC-NATIVE-ID01-1：真实junction路径边界纠偏

原V1母授权/Run/预算不变，用户GPU空闲通知仍有效。review16 CPU27全PASS；真实Windows同根重复/ACL不足拒绝/替换目录拒绝已观察通过，但junction collector错误返回目标stable_identity且reparse=false/alias=false。旧run失败保留，原始16子进程全部reaped、私有parent已删除、reservation retained，不退还预算。review16为当前唯一增量Major；以前offlineclosures不回开。

## 源码最小修正

仅next-profile/live_harness_next.py的NTFS路径采集边界、相关test_cleanup_review07定向节点和必要profile/导航说明。现直接native_runtime.windows(root)可能在wslpath阶段解引用已存在junction，之后CreateFileW OPEN_REPARSE_POINT已无法观察原leaf；应保留原leaf的Windows路径，或对无法可靠保持该含义的映射failclosed。复用现本机已知mount/Windows路径规则，不能解析到target再谎称原root。可参考既有native-probe-01/probe.py的parent映射+lexicalsuffix做法，但不得以未验证parent/string拼接冒充任意路径安全。未知平台/映射保持unknown，不增加外部工具/下载/新路径平台。

实际送给Windows探测的路径应随内部采集事实留诊断，便于比对，不用于前端公开绝对路径。保留所有owner/DACL/reparse/稳定身份/类型/未知保留义务。实际root_privacy_facts包装入口与ntfs_root_facts collector均不能为junction产生target的有效根证明；不修改生产nativeRuntime/Job/API/189/29。

## 一次覆盖真实目标Oracle

给对应有界CPU路径负例（原始leaf不变、未知映射拒绝），不扩大旧矩阵。root后续真实Windows复验会记录实际mapped input并分别调用collector和root_privacy_facts；以junction目标当前真实facts作为prior_identity，不用已经不等的旧目录facts，否则单纯identity mismatch也可能假绿。无论reparse标签是什么都实际计算root_facts_proven，必须不接受目标tuple。正常同根匹配保留，链接/目标清单不被改写；只清理本轮目录/链接。

以上是实测失效的最小修复，非新极端场景。source-only只AST/JSON/hash，不pytest/import/collect/repro/PowerShell/native/GPU/model/API/browser/网络/原账；等root绑定新候选与新run。旧原生N1-N6不重复，旧27CPU按影响选，不全440。第一429/审批拒绝立即停，不循环或换路线。集中交付最小diff/节点/边界/未验证项；无需再次worker_done抢先关Task，status/merge_ready后等root裁决。

Placement: this machine (local), same existing ClaudeCode implementation workspace and project run.
