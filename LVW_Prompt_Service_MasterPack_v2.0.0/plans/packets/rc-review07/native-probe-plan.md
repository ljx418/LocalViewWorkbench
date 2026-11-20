# RC-FINAL Windows零模型探测执行设计

状态：DESIGNED_NOT_RUN。候选待纠偏02交付及离线绿后绑定，不复用f810或1f55证据宣布新候选通过。本文件补充既有interface-and-fault-plan，不新增产品门限/Stage/完整checkpoint。

## 复用与差异

旧`reports/resource-cleanup/loaded-validation-01/runs/native-job-probe01/`证明了当时冻结JOB_SOURCE的挂Job/停止原语；旧wrapper为stop文件协议，不能证明新原始stdin/stdout管道。复用其有界controller、工具封存和Job核验方法，创建新run/子授权/证据，旧收据不改写。

执行前root ACK绑定新候选树及实际native_runtime/native_private/native_job字节、root探测脚本、PowerShell/编译器或生成exe/wslpath/controller哈希、私有目录、有限进程数和清理。禁止在ACK前import候选，禁止自动下载。Windows路径/权限必须在Windows原生观察，不以WSL chmod/stat充当DACL或junction验证。

## 最小真实矩阵与Oracle

| 编号 | 受控输入 | 实际生产路径及预期 |
|---|---|---|
| N1 | 本轮创建的可写既有NTFS叶目录，内有sentinel | 精确生产prepare生成wrapper，实际原生privacy preamble拒绝；只有PRELAUNCH_REFUSED，无ROOT_READY/JOB_STARTED，wrapper已退出；目录清单/hash不变 |
| N2 | 本轮既有叶目录设置宽DACL；仅该叶目录 | 同上，既有根优先拒绝即足以证明本场景不写。记录实际拒绝阶段，**不得声称覆盖创建后DACL核验分支**；不改系统或既有用户目录权限 |
| N3 | 本轮私有父目录内的junction指向本轮sentinel目录 | Windows确认ReparsePoint，精确wrapper拒绝；链接与目标前后均不变；仅删除本轮链接，绝不递归清理链接目标 |
| N4 | 本轮新随机不存在叶目录 | 不存在叶目录是正常创建输入，**不是天然拒绝条件**；必须ROOT_READY发生于Job创建之前，并原生证明新根受保护、owner/SYSTEM规则符合生产要求。使用有界无网络CPU测试exe启动原始Job，无Ollama模型服务 |
| N5 | 与N4同类新代际，保留原始stdin并发送精确nonce | 精确wrapper、未改JOB_SOURCE、原始pipe；JOB_STARTED带真实PID/birth；STOP_REQUESTED、JOB_EXITED job_empty、同身份disk owner、持有wrapper退出均成立；无stop文件 |
| N6 | 独立新代际，在JOB_STARTED后关闭原始stdin | EOF仅停止本轮Job，原始process/Job-empty/wrapper退出证明完整，无任意PID选择或HTTP卸载 |

N4/N5可在同一代际连续核验；N6独立代际，不拼接身份。CPU测试exe仅睡眠并自然有限退出，不监听11434、不加载模型、不访问网络；exe源码/编译输出必须各自封存，标记为原生控制替身，不能声称真实Ollama已验证。编译产物仅本轮私有根。若使用现有可信exe，须证明其行为足以覆盖管道控制，不能用立即报错退出的cmd.exe serve假装验证了主动停止。

本机探测初始上限：0模型/Provider动作、0GPU推理、0API/浏览器、0完整checkpoint；一次有限批次，最多2个受Job约束CPU原始代际，单代际30秒、总180秒（含拒绝case及编译/清理）。准确wrapper/编译进程集合和退出证明在执行ACK确定，不以本设计代替授权收据或预算reserve。任何无法证明的原生子进程停止即阻断，禁止重新运行相同run、杀未知PID或通过放宽门限继续。

坏nonce/重复帧/部分行/reader不排空/丢失管道等先使用候选CPU协议peer驱动真实runtime和API；每项如实标记CPU模拟。原生probe不向生产wrapper stdout注入伪帧、不篡改JOB_SOURCE、不借测试模式替换产品owner。Windows异步终态与真实Ollama listener/加载路径在随后最多2模型动作的独立有限真实运行核验。

## 收据与退出

每case记录输入身份、实际命令hash、前后目录/hash/DACL、原始stdout/stderr、解析帧、原始wrapper PID/birth及退出、Job源身份和Job-empty。拒绝根不写任何诊断；证据写到独立已验证的本轮私有证据根。成功根核实后清理仅本轮工件并留清单；失败/未知保留脱敏诊断及可追溯清理状态。只有全部必要事实成立才进入下一真实路径准入；该probe不产生Stage PASS。
