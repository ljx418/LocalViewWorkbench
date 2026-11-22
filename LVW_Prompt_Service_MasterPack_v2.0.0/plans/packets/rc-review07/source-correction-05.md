# RC-FINAL 独审09集中纠偏05

同一 R1/RC-FINAL、原 Task `task_8a1f96ceb8f3`、Run `run_f2cd2a2d7fcd`、原计数器与累计预算。输入候选 `aaf413f6c6e78a2bb8dc47327a0ffa3a83f4f514`。独审09的 review/findings/receipt 为正式输入，Fatal 0 / Major 5，Codex核对源码后接受09-1至09-5。旧报告与失败不改写。

## 两轮未收口后的架构/Oracle复盘

根CPU327/327、独立54/54通过不等于五项义务已覆盖。两轮的共同缺口：helper验证比实际调用方完整；对健康成功终态缺少驱动；预排空快照被当成终态；同值相等被当成类型/身份相同。不是pytest运行太久（本轮约32/35秒），也不能靠增加一层通用Harness解决。此前root封存漏输入的失败也保留，不能归为产品缺陷。

本轮收敛为三个现有owner边界：①native协议与取消custody；②实际run排空后的终态装配；③实际sealer/profile副作用前准入。每个边界的正例、反例、最终副作用一起交付，避免逐条发现后逐条重开。复用已有fixture peer、可信CPU执行器和真实隔离SQLite权限模块，不建设新平台、不扩大产品范围。原SOURCE_ONLY执行权限保留；代码完成后root统一封存并运行，不能自行执行候选。

## 范围/角色

沿用 source-correction-04 与 fixture-adaptation-01 文件边界：runtime.py/native_runtime.py/provider.py（仅原准入职责），现有 tools/execution/{candidate_membership,monitor_drain,cleanup_terminal}.py、next-profile/live_harness_next.py、seal_next01.py、profile.md、baseline-reproduction.md、source-receipt.json、lvw/tests/test_cleanup_review07.py，以及原两个旧fixture的运输层。无必要不动provider或旧fixture。禁止更改authority、CPU runner/root ACK、native-probe、历史报告/日志、公共Job/API/DTO/枚举、固定合同/manifest/坐标。不是持久化实现；不动23bd8da工作区。

Codex裁决架构与Oracle；ClaudeCode只实现及提交NOT_RUN收据；独立实例复算，不自签Stage PASS。无需重读所有历史包：本包、独审09与04原包中仍适用的义务足够，按需读相关源码。

## 09-1：同一typed identity与取消归属

- native_runtime内复用一个小型 exact-positive-int identity 校验，JOB_STARTED、LISTENING、JOB_EXITED及磁盘proof均检查 `type(x) is int and x > 0`；其他帧若携带身份也不得接收bool/float/缺半字段。随后才比较nonce/PID/birth。合法不带身份的原STOP_REQUESTED帧不改协议。拒绝缺失/畸形/不一致，并保留合法启动前停止与EOF路径。
- runtime._drain_protocol收到CancelledError先持久记录UNKNOWN。reader自身已取消时属于未知reader终态，保持custody并返回UNKNOWN；当前调用任务真正取消时继续向上传播，不吞取消。显式区分当前任务cancel请求与reader.cancelled()，覆盖两者同时发生；不把取消伪装DRAINED。
- 测试同值float/bool、0/负数、缺失的后续帧和磁盘proof，以及reader取消/调用者取消。关键负例通过真实runtime owner和ASGI准入证明不发布lease、不发送，不能仅parser assert。

## 09-2：先drain，再封存完整终态，再结算

- 实际run不再在monitor.stop之前复制outer series、计算峰值或装配prepared。在现有ProfileTerminal.finalize中统一顺序：完成既有关闭与末态探测 → await真实monitor.stop → 从排空后的最终列表取得不可变快照 → 完整装配/校验 → durable prepared/fsync → settle或retain → terminal。run传原始事实或薄装配回调，不能传旧prepared再result.update覆盖新事实。errors/blocking/known等决定字段不可被传入evidence覆盖。
- prepared明确保存原始outer/provider两套series及独立来源/峰值/计数、原provider ledger归档路径/hash、final listener、真实process/native/cleanup_pending/lease末态事实、所有已准备generation的early/final身份及root审计。通过真实owner读取末态，不以文字“closed”替代进程身份/returncode等事实。缺任何必要事实拒绝settle；失败可持久化不完整诊断但仍retain。
- root审计遵循native_private既有两类隐私机制：WSL私有POSIX目录证明真实dev/inode/uid/mode/非alias及当前uid；NTFS根通过有界只读PowerShell记录真实owner SID、protected DACL/允许项、reparse属性，按现有current SID + SYSTEM策略校验。不把NTFS chmod当DACL，不要求POSIX UNC根虚构Windows DACL。只加在现有profile审计职责中，不改管道帧、不新增通用审计平台；外部OS元数据读取可由CPU fixture替代。若实际根已移除，须有先前身份/隐私证据和本轮清理事实；没有就unknown，不从不存在推断安全。null root_identity不得通过，不能承诺尚无证据的post-create ACL race防护。
- 实际run健康晚到的更高资源样本必须进入prepared series/峰值/计数。listener不明、原始账归档失败、root/末态事实缺失、lease/pending残留均retain。完整健康两次debit正例也必须有，不能全是提前失败用例。

## 09-3：所有实际工具与只读原账结构在副作用前验证

- 一份实际tool选择规则供sealer/profile共用。最小实现可放在现有sealer纯函数中，profile像现有trusted helper一样校验sealer字节后装载调用；sealer不得反向固定profile hash形成循环。无需新模块/服务。若用另一等价薄方案先说明边界。
- real profile七工具全验证：Python=sys.executable实际解释器；Ollama=Runtime实际固定exe；git/nvidia-smi/wslpath/powershell按实际选择（保留当前明确fallback）；chromium=已绑定并实际传给browser的路径。不能只检查“另一个同样有hash的文件存在”。工具路径/字节/缺多项负例在out/private/claim/reserve/start前失败；CPU仅替代外部工具定位边界，真正main/run准入不mock。
- 原ledger先逐级lstat拒绝文件/祖先alias、确认regular file及ACK path/device/inode，再只读连接并验证实际children表列名、SQLite类型、主键。对照不改的authority DDL：run TEXT PRIMARY KEY；stage TEXT；cap/seconds/full/cpu INTEGER；starts TEXT；issued/expires REAL；calls/checkpoint/active/elapsed INTEGER；child_path/child_hash/bindings_path/bindings_hash TEXT。验证required字段与PK/type，不以只有同名表作通过，也不自行升级/修复schema。连接前后重核实际打开目标身份，不能lstat symlink但SQLite读resolve目标。程序实际使用的原ledger与ACK一致，不重新派生空账。
- profile复核同一规则。保持readonly Git metadata操作的原已审边界：实际Git字节/选择在它执行前确认。所有负例证明原账/计数不变，无out/claim/启动；不修改authority模块或真实原账。

## 09-4：真实枚举失败与working root别名fail closed

- 现有candidate_membership在resolve前逐级检查working_root及祖先，拒绝alias。os.walk明确onerror转稳定MembershipError，任何受选子树不可枚举即拒绝，不能无声漏掉额外代码。保留既有命名树/实际树双集合和hash证明。
- 从实际sealer main/profile run驱动：working root symlink、祖先alias、额外子树不可读均在output/claim/reserve/send前拒绝。权限受elevated用户影响时可替代外部os.scandir抛PermissionError，但真实os.walk与调用方保持；不skip测试、不仅直接调用helper。

## 09-5：一个生产run驱动覆盖成功与末态故障

- 保留现有327节点（92候选、旧146及受影响组合），不得改名/删参数/skip/xfail/放松断言。新增节点集中参数化，不大量镜像helper。交付 node → 生产owner → 正/负Oracle → 末态证据/清理映射。
- 复用现有fixture建立真正走到teardown的实际run驱动：两次通过真实authority函数扣隔离fixture SQLite账，并在实际provider的MockTransport发送时观察debit。不能用RecordingReservation或literal actual_calls=2替代这条成功链。原累计账零写入；fixture收据明确不等于真实验收。
- 外部OS进程、GPU探测、浏览器和HTTP transport可替代；服务socket/server也需替代以保持CPU无listener。被审monitor接线、清理谓词、ledger归档、证据装配、settle/retain决定及run入口均真实。假page只证明控制流，不冒称真实UI。
- 同一驱动分别注入late健康高峰、监测drain失败、listener缺失、归档失败、lease/pending残留、root隐私/identity缺失和实际claim close失败。claim write/close失败后通过实际run验证无body/无send/无泄漏fd且原失败不被覆盖。必要时各故障共享一个参数化fixture，保留每种稳定Oracle。
- ASGI真实analyze入口+实际runtime/native状态，分别hold inventory与snapshot的await，注入stop意图、EOF、reader取消/错误、代际替换或被占lease；最终无新lease/lease_acquired、无send且原lease不被覆盖；健康管理/外部服务及正常协调恢复正例保留。不能把admission callback换成预设False来冒充runtime接线。
- actual main/run驱动root ACK缺/false、工具错选、账结构错/alias、成员枚举失败，不只是helper单测。保留已有真实run取消与debit-before-send证明。

## 交付/停止

仍SOURCE_ONLY：仅静态文本/AST/JSON与显式Git提交，不pytest/候选导入/build/模型/GPU/服务/浏览器/预算动作/环境探测。先提交新增反例源码，再实现，再准确NOT_RUN source receipt；不得声称未运行的红测试已失败。节点/peer/helper hash按实际文件输出。若超出原owner或发现合同歧义先ask，不自行放宽。

完成后worker_done回原Task，root以新候选封存guard/精确节点/工具/私有根/预算/root ACK，再集中执行CPU反馈及独审；若改runtime/native，之后还须有界零模型原生影响和加载/公开图片/UI真实验证。未过离线源审不启动真实模型。正式189/29、原阈值/预算/人签不变。首次429或审批拒绝立即停；不循环换包装/路由/配置，不自动由Codex接手。

Placement: this machine (local), the user named it.
