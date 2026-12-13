# WF-MVP-01｜CPU纠偏03：按真实DOM失败闭环，不重复helper假绿

基准 `fb0389b148f3e06f80334851e731c0bf953bd8aa`；原实现owner/工作树。用户已批准无GPU的同范围后续纠偏（主树 cpu-correction-approval.json / AGENTS34），不再索要相同许可。保留原8累计Agent小时和历史计数。原包文件范围不扩张。本包目标30、硬上限45活跃Agent分钟；无模型/GPU/服务/浏览器/端点/下载。

## 已有行为证据与根因

主树 `reports/workflow-mvp-01/cpu-dom-01/result.json`、四张同名PNG：根控已用**真实构建JS**在headless Chromium中驱动页面，全请求本地fulfill，未启动HTTP服务/模型/GPU或访问Comfy/Ollama。四项全FAIL，浏览器已关闭，旧母授权CPU子收据已结算0模型动作/16秒。这是合成DOM负例而非真实模型质量证据。

- upload-refused：上传422后Run仍“工作流执行中”永久disabled，无acceptedId/后续GET。
- create-refused：创建409后相同锁死。
- cancel-before-id：上传挂起期间点击取消，上传回包后仍发POST engine-previews。
- cancel-unknown-then-terminal：仅GET一次 cancelled/unknown/not_started 即停读，后续真正terminal/released未被获取，Run长期disabled。

原独审 `independent-review/correction02-source-review.md` 另有取消回包倒退、配置父根链接、启动器JSON层级及成功warnings披露回归。前两轮仅修helper和局部结构，没有证明组件调用路径和完整状态组合，这是重复返工根因。不要再以helper用例数量宣布关闭。

## 一次实现以下最小协议

1. 明确本地阶段 uploading/submitting/accepted（可用ref，不建新平台）。上传/创建明确失败必须终结本地queued占位，释放busy，错误仍展示。创建传输未知不能假称远端没工作，继续以服务端admission状态保护；后端仍拒绝重复并发。
2. 上传尚未提交时取消：撤销后续提交，可通过已有AbortSignal/epoch实现，原上传返回也不得触发POST。创建POST已发送但ID未返回时取消：保留接收身份，不盲目中止并丢ID；返回ID后立刻对该ID取消发布并继续跟踪。只在本地上传阶段终止上传，不全局interrupt。
3. 取消意图和物理进度分离，使用可触发渲染的状态。该请求晚到success不得显示“本次请求已完成”、raw或新卡片；旧展示属于旧来源可保留。取消POST是命令回执，不得用旧回执覆盖更新的GET终态；最小方式是只记录取消命令确认，状态由GET单源驱动。捕获原epoch/id，不能比较epoch.current与自身。
4. 后端取消/提交中状态必须标记仍有工作。既有DTO即可：_execute仍运行、等待POST/history/清理时 cleanup保持pending，不能以cancelled/unknown/not_started伪作终局。执行函数finally完成跟踪后才发布released或明确终局unknown。前端只在可证明清理released或明确最终unknown时停止轮询；暂态unknown不能停读永久锁。未知终局仍锁重负载，不假装GPU释放。
5. 配置信任边界包含base本身及其祖先，不只base/input、base/output。使用配置及写/收集/删除前均拒绝链接/可用平台上的junction/reparse替身；不要先resolve把链接身份抹去。删除空目录使用同一可信边界。无receipt时先证明边界可信可读，才可写absent。保留未知时failclosed。
6. START_LVW.cmd从真实envelope的 **data.comfy_config** 提取，整串比较，配置不同跳过不杀旧实例。以真实capabilities形状补定向断言，不用字符串存在代替执行语义。
7. 成功结果旁显示displayed.warnings，不能只在失败时显示。失败诊断可读但取消请求的raw不发布；采样近似/遗漏披露保留。不新增硬质量门槛。

## CPU自检与交付次序

沿原命令，先跑新增负例，再受影响后端预览/API/合同/统一视频套件；前端 npm test/typecheck/build。只用已装工具，不安装DOM依赖，不擅自运行根控headless脚本（它需要一次性子收据，旧child不可重放）。每命令≤240秒，累计自检≤900秒。收据应指出上述四条真实DOM失败各自的修正调用路径。

交付新commit及 `implementation/correction-03-receipt.md`、原始日志/退出码/残余风险，READY_FOR_REVIEW。根控**先**封存新候选并复用同一DOM场景自动验证（低成本0模型），通过后才做同一独审上下文差异复核，避免先审一轮才发现页面仍坏。真实模型仍等空闲Comfy和有限child，不作为本包CPU依赖。首次429/审批拒绝即停；总预算及连续两次无新证据停止规则不变。

Placement: this machine (local), the user named it.
