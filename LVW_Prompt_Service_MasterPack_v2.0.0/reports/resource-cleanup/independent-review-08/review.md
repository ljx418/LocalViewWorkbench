# RC-FINAL 隔离离线独审 08

**CHANGES_REQUIRED · Fatal 0 / Major 7 / Minor 0。** 其中 6 条为产品或受控验收工具的可达源码缺口，1 条为生产调用方覆盖不足。独立离线运行退出 0，215 个节点逐一通过。真实加载 + UI 组合与最终出门仍待；本审查未签 Stage 或人工体验。

候选 `b3b7a67fbcf0dc951ecdb5457dc18f5bea813ad9`，资源基线 `1f55a4687a392c002538e135863ad71ec87b3376`。主仓库读取规范、收据与命名对象；独立副本路径、精确命令、控制器与规范 SHA-256 见 [review-receipt.json](review-receipt.json)。检查了候选 984 个文件与 ACK，983 个与原始 Git blob 完全一致，open_lvw_browser.cmd 仅 Git 检出属性 eol=crlf 不同，未执行。补充 Oracle 独立封存，未计入候选源码。执行前核对工具、标准库加载路径、runner 的前置散列、audit 安装与 pytest 入口顺序。一次有界执行，独立 data/pytest 目录，合作式 Python guard，仅受限 Git/指定字节 peer。controller PID 533702 正常回收，170 个夹具子进程逐一回收，无强制清理、重跑、模型动作或原生模型启动。

## 三个旧缺陷

|义务|基线原始证据与候选结果|
|---|---|
|07-1|baseline-check-03/stdout.log 的线程确已发出并完成，旧 V7 取消后留存样本/错误均 0。候选 monitor_drain.py:112–179 在 stop 后禁止派新样本，shield 保留已发 task，settled 与 dispatched 对账，超时记 UNKNOWN。新 profile:525、684、722、738 的运行中止和 teardown 顺序正确。迟到违规/错误保留并阻断结算。该旧缺陷在离线范围关闭。|
|07-2|旧 _stop_owned 在返回 RESOURCE_RELEASE_PENDING 前已经向拒绝根写了 nonce，sentinel 本身未变。候选 prepare 只在隐私前置异常发 PRELAUNCH_REFUSED；生产 runtime.py:412–435 只走原管道，退出并排空后才协调；其余异常留 custody。Windows 既有三种根均无控制文件写入。旧落盘缺陷关闭，状态准入仍有 08-1 至 08-3。|
|07-3|旧 sealer 在已删跟踪 CSS 时只枚举幸存文件，V7 校验接受。新成员 helper:78–155、209–249 从命名 commit 先取树、再比集合/类型/blob/工作字节；删除成员无法消失。生产 sealer:94–106 早于输出/reserve，profile:415、454 早于 claim，521、541、614、632 在启动/模型入口前复验。原删除缺陷关闭；实际工作根额外文件/父目录别名见 08-6。|

复核了旧独审 07 的三项触发、baseline-probe-01.py 对原 owner/AST 的调用及 baseline-check-03 原始源码散列（命名基线 Git blob）、stdout 三行结果与 controller exit 0/reaped。exit 0 表示复现了三项原义务 FAIL。保留 check01 依赖准备失败和 check02 的 __file__ 夹具错误。

## 需修正的发现

### 08-1 · Major · 产品

**义务与位置**　C2 / correction03 停止开始、通道丢失或清理中立即关闭准入。lvw/backend/app/runtime.py:123,145,166,263–279,330–348,403–415；resource_cleanup.py:138。

**触发与预期**　原代际已监听。原 owner 已发出 stop、wrapper 尚未回 ACK；或 stdout 在 LISTENING 后提前 EOF，但 wrapper 仍存活。 停止开始或失去协议观察时应拒绝 ready/generation，保留原有清理通道。

**实际与最小复算**　_send_stop 在首次 await 前未记本地 stopping。_read_protocol 遇 EOF 直接返回；被取消也不记错误。native_admission 只看既有帧、drain==UNKNOWN、wrapper 是否活着，仍可 admitted；current_generation 还不检查 _cleanup_pending。公共 runtime_control 的 busy 能挡住其操作期间的新 submit，却不能纠正 readiness/generation，且提前 EOF 不需要 controller busy。 静态沿 LISTENING→本地发 nonce→第一次 await（或 EOF→return）→native_admission→main.py:95–99；与预先注入 STOP_REQUESTED 的 test_cleanup_review07.py:1388 比较。

### 08-2 · Major · 产品

**义务与位置**　C2 / correction03 不准入时不得获取新租约。lvw/backend/app/provider.py:341–360；main.py:37–39；service.py:140–146。

**触发与预期**　acquire 入口通过后，在等待 inventory/snapshot 期间，原代际出现协议错误、未协调退出或停止帧。 发布租约前应重新校验同一可用代际；合法外部服务另按现有规则处理。

**实际与最小复算**　最终 getter 按新状态返回 None，随后仍写 _lease 并记录 lease_acquired。该 None 与合法外部服务无区分。 按两处 await 前后分别求值；现有 API 负例在事务开始前装入坏状态，不覆盖 await 中途变化。

### 08-3 · Major · 产品

**义务与位置**　I2/C2 严格协议身份、次序及未知排空。lvw/backend/app/native_runtime.py:68–90,103–129,219–240；runtime.py:371–375。

**触发与预期**　省略 ROOT_READY 后先收 JOB_STARTED，或重复相同的 LISTENING，或终态帧缺两项身份；reader 记录缺失。 非法/重复帧应留下协议错误，不能以缺 reader 证明 EOF。

**实际与最小复算**　只拒逆序及内容不同的重复。JOB_STARTED 不要求已有根帧；相同 LISTENING 可重复仍准入。JOB_EXITED 两项身份都缺时显式接受，disk 仍须匹配；reader 缺失直接 DRAINED。缺 ROOT 的序列最终仍被 ready 拦截，不能把所有这些路径都写成已发生误放行。 逐行跟踪 feed_line、terminal、ready、_drain_protocol。原生 run03 展示正常序列，未注入这些故障。

### 08-4 · Major · 验收执行器

**义务与位置**　C4 / review06-1,3,6 完整清理是 settle 前提；持久化 listener、双序列及私有根证据。reports/resource-cleanup/next-profile/live_harness_next.py:296–299,509–510,715–751；tools/execution/cleanup_terminal.py:96–113。

**触发与预期**　两次 debit 且操作成功，关闭调用返回，最终三样本及监听检查通过，但 provider 仍持 lease 或 cleanup_pending 未清；或复核者只读已持久化的 prepared/terminal。 settle 必须以最后时刻的 runtime/provider 无残留为条件，prepared 应包含可重算终态的证据。

**实际与最小复算**　reconciled_runtime 有定义无调用。cleanup_known 丢失该谓词。final_listener 只加在局部 result，传入 finalize 的 evidence 不含它，写完后才 result.update(outcome)。provider.jsonl 落私有 data，未在 prepared 绑定或归档；缺逐代根身份和两套来源标识的峰值。最终 may settle 的是较弱谓词。 比较 V7:523–529 与新 run:733–750。真实失败原件 real-preflight-01/received/receipt.json 已有三样本但无 final_listener；此失败未结算。

### 08-5 · Major · 封存器

**义务与位置**　第7项 / C5 原累计 ledger、实际工具与 ACK 在 reserve 前同源。reports/resource-cleanup/next-profile/seal_next01.py:143–147,152–195；tools/local_program_authority.py:17,92–101；tools/execution/candidate_membership.py:48–51。

**触发与预期**　相同 archive 被放在不同祖父目录，或 actual PATH Git 与 ACK 绑定工具不同。 sealer 在输出/reserve 前验证真实根、已有原 ledger，以及实际将执行的工具身份。

**实际与最小复算**　main 未消费 root_ack 布尔值、source_root、git_dir 或 ledger_expected。工具循环只散列给定路径，不验证全集与实际选择；成员 helper 使用 PATH 中 git。ledger 从 __file__ 位置推导，reserve 可初始化另一数据库。随后 profile 的 ledger 比较是同一派生值，实际工具比对也晚于 reserve。 静态代入不同 archive 父路径，不运行 sealer。实际 rc07-live01 的根位置、GIT_DIR、7 工具和预算路径核对一致，没有观察到新建 ledger。

### 08-6 · Major · 成员验证

**义务与位置**　I3 非法额外成员、越界/别名拒绝。tools/execution/candidate_membership.py:229–249；lvw/tests/test_cleanup_review07.py:1736–1746。

**触发与预期**　完整 manifest 不变，选择根内另有未跟踪 Python/静态资源，或已跟踪文件的父级目录为外部路径别名而末级是相同字节普通文件。 拒绝实际输入目录中的额外受选文件及越界成员，保留从 Git 派生期望集合。

**实际与最小复算**　只枚举 expected 读取工作树，忽略未列入 manifest 的额外文件；只对末级 is_symlink，不验证父级路径归属。现有 extra 测试先手工将额外文件 append 到 manifest。 对照 sealer 从树构造 manifest 的路径与 verify 两个 for 循环；本次真实 archive 的 58 个命名成员正确。

### 08-7 · Major · 覆盖

**义务与位置**　C1/C3/C4/C5 生产调用点负例。lvw/tests/test_cleanup_review07.py:634–685,1705–1721,1857–1950,2022–2058。

**触发与预期**　生产 run 漏接 monitor、遗漏终态前置、provider 不再使用受验实例，或 create_claim 写/关闭失败。 关键故障应走生产调用方并观察副作用、收据和 reservation。

**实际与最小复算**　若干节点确实驱动共享 owner，但监测取消作用于自造 sleeping task，删除成员测 profile.verify_membership，预算故障驱动 TerminalProtocol，authority 测同名 import，无实际 provider debit，claim 故障旧测试针对 V7。故 215 全过仍不能发现 08-4。 核对上述测试调用目标与 run:454,459,525,738、provider:550；补充 API 节点则真实经过 ASGI 路由。

## 生产路径与机器证据

- C1 保留先前发现的用例，两个适配文件的测试函数名/参数装饰器与 1f55 AST 对等。冻结新增 64 个与实收逐名相同，146 个既有节点与先前批次逐名相同，主控补充 5 个。独立及 cpu-feedback-05 的节点集合 SHA-256 均为 `6ccfff575ed4aa6d374082b21459843e1d930790be5096cfee90d34dad7983d4`。组合在此上加七套、84 个独有节点；299/299，通过集合、逐节点结果、控制器和全部子进程交叉复算。组合的一条提示来自 test_provider.py:437 的 Pillow getdata；未见此前 asyncio transport 警告。299 不是完整295或正式189/29。
- C2 对无代际沿用外部 provider，generation=None；有代际但未证根、仅 ROOT_READY、仅 JOB_STARTED、错误 nonce/错误 reader、标记 UNKNOWN drain、已收到 STOP_REQUESTED、JOB_EXITED 但 wrapper 尚活、wrapper 退出尚未协调，均经 runtime.py:106–172 拒绝。只有同代身份 LISTENING 且 wrapper 活着的稳定状态允许；终态不能光凭管道清空。main.py:93、103、153 与 service.py:33、49 将判据接到公开 ready/status/submit。原 nonce/原始进程退出、reader drain 与 disk Job-empty/相符身份完成后清空，外部服务范围恢复。正在发送 stop、意外 EOF、异步租约发布不满足同一表，详见发现。
- C3 连续 GPU >=23552、RAM <2048 拒绝，终态额外要求 GPU <=baseline+1024；准入 GPU free >=19047。新 profile 先看 listener absent 后独立采样三次，数量/阈值/探测异常均阻断。观察到违规时 AbortWiring.cancel 主任务，begin_teardown 后继续记错而不取消清理。已超时未排空的 snapshot 只记未知。
- C4 两代身份由 run:484–495 在监听时捕获，终态 helper:54–80 对每一项核原对象、nonce/PID/birth、disk exited、listener false、原 wrapper exit0，并拒重 nonce/缺早期记录。两次动作及两代另在 run:673 验证。helper:95–138 对失败时 0/1/2 debit 均 retain；成功恰 2 且清理谓词真才写 prepared（EvidenceWriter fsync 文件及父目录），之后 settle，最后落 terminal。claim 创建后写/关失败尝试 retain 并报告失败；prepared 写失败 retain；终态写失败返回非零，已成功 settle 的账不能称为仍保留。08-4 是传给该协议的前提与证据不全。
- C5 固定 SHA 的 authority 及三个 helper 均 compile 已校验 bytes。profile:52 注册同一 authority；实际 provider.py:550 在 debit 点动态导入，见 08-7 的测试边界。显式成员覆盖 profile/sealer/controller/authority/三个 helper 及包 init；独立以命名树枚举 app、dist、bridge、templates 及固定 sample，与实收 57+1 的路径与字节一一相等。已提供工具条目的 hash 漂移在 main:189 拒绝；实际工具与 ledger 绑定缺口见 08-5。
- Windows run03 复核 probe.py、ACK、prepared/terminal 所引 result/controller 散列及五份原始帧顺序。N1/N2/N3 各仅 PRELAUNCH_REFUSED，exit3，sentinel/SDDL 不变，宽 ACL 的 WD ACE 存在；junction 有 reparse 标记且目标单独前后比对。N4/N5 新根的原生 SDDL 为 protected、仅 SY/LA 两条继承 FullControl；probe:184 只断言 protected/non-reparse，逐 ACE 由本次读取原始快照补核。ROOT_READY 在 Job.Start 之前；nonce 代 PID 20644 有 STOP_REQUESTED，EOF 代 PID 35684 独立；均 JOB_EXITED job_empty=true，disk 与早期 nonce/PID/birth 对等、wrapper exit0，无 .stop。30 秒睡眠 peer 与全批次 5.90 秒相符，未靠自然到期。最后先非递归删除已绑定 junction，再清理私有根，20 个 PowerShell 进程及 controller 均回收。六个结果条目中 cleanup 独占一条，N4 与 N5 在同代验证。run 与 run02 分别因 import 及 junction 诊断投影失败，均保留。未覆盖创建后 ACL 竞争、Ollama 监听/加载或质量。
- 真实 archive 位于原项目同级隔离目录。核对 ACK 所列 324 个 archive 哈希，独立核对上述 58 个产品输入的原 Git blob，收件清单 13 个文件均与真实原件一致，request 与 controller intent 一致。GIT_DIR 指原 .git，helper 只读 rev-parse/ls-tree/cat-file，计算出的 ROOT.parent.parent 及子授权 ledger 字段均指原累计 program02.sqlite。未打开或改动生产 ledger。rc07-live01 实测 GPU free 18607 MiB <19047，入口失败，controller exit1/reaped，0 代、0 动作、reservation retained。三个最终样本合格不能推翻准入失败。未复活该 run，未以 1f55 历史 22 项拼接新候选。

## 交付边界

本轮只写此目录三个报告与获准执行器输出。未改候选、Git 索引或提交。真实加载 + UI 组合、最终 189/29 出门、隔离终审及人工体验仍待。当前 R1 / RC-FINAL；以下为 execution-control 的正式子步数，本轮未改变进度。

V0-S0 1/2，V0-S1 5/5，R0 1/2，R1a 5/5，V0-S2 7/8，V0-S3 0/6；R1 0/4，V1-M1 0/3，R2 0/4；V2 R3 0/4、R4 0/4；V3 R5a、R5b、R5c 各 0/4。
