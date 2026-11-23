# RC-FINAL 独审11集中纠偏07

原Task `task_8a1f96ceb8f3` / dispatch `ctx_fe422181d8b5` / Run `run_f2cd2a2d7fcd`，基线 `1efbb1ef31fee9b7f6a29762fc713d13c194a333`。正式输入为canonical `reports/resource-cleanup/independent-review-11/{review.md,findings.json,receipt.json}`，不继承实现者归因。原五项中的09-1、09-4已离线关闭；09-2、09-3、09-5仍有剩余触发，新增11-1为fixture清理缺口，共Fatal0/Major4。旧报告/失败不改写。

## root裁决、范围与集中执行

root核对原始114PASS、773子进程reaped/forced0、源码validate的ledger_row先于verify_ledger、root_facts_proven未比较早期/末期inode，以及公开入口夹具的等待点/EOF teardown后，接受本轮四项Major。CPU19的387PASS仍成立，但不能据此声称义务完整或Stage通过。

两轮未收口的共同根因是证据/Oracle缺少“与哪一原对象、在何种等待点、由谁保持custody”的绑定，而非再加一个通用平台。原“告警必属生产owner”的推断撤回：stderr的asyncio transport仍running，而guard Popen最终reap可发生在所属loop结束后；fixture close异常被吞掉、原process引用丢失是明确缺口。先修fixture，不盲改runtime把未知物理终态伪装已清理。

仍同一RC Workpack、一个Claude owner顺序实施：A身份/准入两处owner最小修复 → B现有驱动的指定缺失Oracle与fixture custody → C一份精确覆盖/NOT_RUN收据。不是新Stage，不提前做持久化/M1。只读本包、独审11、相关源码；旧历史按需，不重新泛读全部材料。

允许：既有 `reports/resource-cleanup/next-profile/{live_harness_next,seal_next01}.py`、同目录profile.md/baseline-reproduction.md/source-receipt.json、`lvw/tests/test_cleanup_review07.py`。不得修改runtime/provider/native协议、authority、可信runner/controller/ACK、旧证据、固定Stage manifest/坐标、公共Job/API/DTO/分母/阈值或其他工作区。若确实需超出owner，先向root ask。已有三个共享执行helper无必要不改；不要新建Harness或平台。

本次SOURCE_ONLY：可静态AST/JSON/显式Git提交，不pytest/import/collect/repro/build/真实模型/GPU/native/browser/服务/网络/原账动作。GPU hold ACTIVE，连探测/回收也不做；首次429/审批拒绝即停。新源码冻结后root再派精确有限CPU ACK。保持原Task开放，中间交付status/merge_ready，不提前worker_done。

## A1｜09-2：最终隐私事实必须属于原根身份

当前“同UID/0700/非alias”只证明当前目录私有，不能证明是原generation的目录。沿用现有capture和generation_audit，明确比对原capture与final根的稳定物理身份，缺失、替换、不一致均缺证retain，不写可结算prepared。POSIX至少同privacy机制、真实device/inode/uid（字段存在且类型正确，不能两个missing相等）；权限/alias现有检查保留。不能只比路径/owner/mode。

NTFS如已有稳定volume/file identity事实则同样绑定；只有SID/DACL而缺稳定文件身份不能冒充证明，应明确unknown/fail closed并列为后续受控原生验证项。不要在本轮引入fsutil/新外部工具或承诺未验证的平台保证；当前真实Windows/NTFS门禁仍待。纯ACL检查可以保持其职责，完整generation证据必须另经身份匹配，不能回退到弱路径。若需要同目录薄probe增量，先给root方案，不自行建设Windows平台。

root_removed不能再由not exists推断。本run无owned删除动作，缺失标root_missing，root_removed为false/unknown及明确未观测动作；已知缺证不能标已删除。增加现有post-reconciliation fault：移走原POSIX根，在原pathname创建同UID/0700的新目录，证明最终identity mismatch使retain，健康两次debit与其他事实完整。原absence/alias正负例保留。旧终态fixtures需要补capture身份时用真实临时目录事实，保留原Oracle，不用手写True充当身份。

## A2｜09-3：原账路径证明先于第一笔child-row读取

validate目前ledger_row先readonly connect，随后才shared verify_ledger。调整现有owner顺序：读取child文本/检查grant后，绑定child.ledger、child.budget_ledger与实际authority.LEDGER；在第一次child-row连接/SELECT之前，完成已有lstat祖先alias、regular file、device/inode、只读schema/default验证。验证对象必须就是authority之后使用的路径，不是另一个健康账。允许验证器在路径身份确认后做只读schema查询；禁止先跟随alias读child row，再用后面的拒绝掩盖它。

不改authority或真实原账。现有healthy-seal→alias故障用例记录ledger_row调用/child-row read次数为0；无claim/debit/start，保留原预留行和原失败。健康流程及7工具规则不变，不因移动校验顺序跳过child seal/hash复核。

## B1｜09-5：冻结指定等待点与实际入口矩阵

以下是原冻结义务的明确有限补齐，不扩展到表外组合。保留全部原387节点/参数/断言、现有早期拒绝正负例，不用删除旧用例来替代新增后等待证据。复用现有ASGI driver、真实runtime/provider、wrapper peer与inventory/snapshot屏障，不固定guard=False、不仅源码字符串/函数名检查。

| 固定义务组 | 本轮必须覆盖的实际入口/条件 | 独立Oracle |
|---|---|---|
| WAIT-I / WAIT-S | acquire内部inventory与snapshot两等待点，各自注入stop意图、reader EOF、reader cancel、reader error、真实managed→managed替换、已有lease、typed float identity、typed bool identity | 等待点已进入；目标状态真的发生后才release；无新lease/lease_acquired/send；原lease不被覆盖；typed错误由真实retained reader处理 |
| WAIT-S协议 | snapshot等待点的identity_drift和malformed protocol（inventory原有对应例保留） | 同上且不是其他stop/早期拒绝代替该谓词 |
| STOP-before-ACK | 已有stop意图例 | 观测原native.stop_requested、原wrapper尚未应答STOP_REQUESTED时释放acquire，不仅sleep0.05 |
| PATH-selector | sealer与profile各自只移除git、nvidia-smi、wslpath中的一个，其余健康 | 精确缺失工具名/原因；不能同时移除三个后让Git第一个错误冒充全部覆盖 |
| PROFILE-input | 缺child文件、畸形child JSON、tampered seal、错选实际tool、wrong ledger结构、受选子树不可枚举 | 实际profile.run/validate达到各目标拒绝；无claim、debit、start；健康seal后在外部边界注入，不能准备阶段被sealer拒绝 |
| ENTRY-ancestor | 实际sealer main及profile run各自经祖先alias到达 | raw根及祖先拒绝；无输出/reserve或claim/send；不能只直接helper调用 |
| CLAIM-close | 现有close失败例 | 捕获实际原claim FD及身份，在真实fallback close的外部syscall边界证明该FD已关闭；聚合fd count允许+1不是证明。注意随后文件可复用同一FD数字，核对原对象/即时关闭事实 |

工具故障只替代外部只读lookup，不mock被测选择器；ledger wrong结构在仅fixture DB同文件内变更并保留预留行；child tamper应以真正seal校验拒绝。与特定predicate无关的早期失败不可作目标PASS。Reader/协议事件采用fixture transport明确触发和有界Event屏障，不用启动后固定延时猜阶段；PEER_SOURCE若变更需静态重算下次ACK摘要，生产管道协议不改。

每个矩阵行给实际pytest node ID、owner、wait/注入点、精确target marker、终态/清理Oracle。新增分母按实际节点追加，不谎称原387覆盖了新行；正式189/29不变。无需表外cartesian combinations或新的质量性能指标。

## B2｜11-1：fixture保留原wrapper/readers，失败也在原loop回收

明确问题：reader_eof peer关闭stdout后仍睡眠5秒；runtime.stop超时较短，业务owner正确保留未知custody；fixture吞close异常后结束loop，guard稍后可记录正常退出，却不能证明asyncio管道已关闭。修复在fixture：每generation捕获真实原wrapper/process、protocol/stderr reader task及transport；不依赖之后runtime.process仍存在。共享_finish_peer可接收这些原引用，不能process None就跳过旧pipe。

业务/UNKNOWN结果先保存，finally无论runtime.close成功、清空引用或抛超时/协议错误，仍有界完成fixture自有原peer、读任务、stdin/stdout/stderr/transport处置，并显式断言资源关闭。需要kill时仅该fixture自己捕获的原peer，不操作任何他人PID。不能靠asyncio.run自动取消、runner之后poll/reap、屏蔽ResourceWarning/析构器、改loop组织或篡改UNKNOWN→DRAINED制造绿。清理失败给node+原PID/nonce+任务/FD证据，不能吞异常；正常/失败分支都可归属。

本轮不修改生产_close_control_channel，也不将fixture强制收尾算成生产已安全终态。真实Windows impact、加载/UI与人工签署仍待，GPU hold保留。若修fixture后有独立可复现生产缺陷，整理实际owner证据给root，不预先归因。

## C｜交付与下一门限

先提交必要新增反例源码，再实现owner/fixture修正，再准确NOT_RUN收据；没有执行就不说已红/已绿。提供owner顺序、全矩阵覆盖表、变更文件、最小source commit/导航tip、当前完整节点静态预计和PEER_SOURCE AST摘要。旧09-1/09-4关闭结论保留，不能自签其余四项关闭。root先做一个健康+关键负例有界组，再一次完整影响回归，随后集中独审；不每commit全矩阵，不逐项重开独审，不自行执行。

Placement: this machine (local), original visible ClaudeCode window; user GPU hold remains active.
