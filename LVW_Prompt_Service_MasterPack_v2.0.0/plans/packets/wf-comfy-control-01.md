# WF-COMFY-CONTROL-01 · 统一页面真正启动/停止ComfyUI

用户2026-11-29反馈页面不能手动启停Comfy。root核实：App.tsx高级管理只给Ollama启停，Comfy只有连接；main.py无Comfy生命周期API，这是缺失功能，不是已实现按钮偶发故障。本包冻结于候选bdccdcf393bc651644b60a4bd527ad857452ac41，R1预览增量，旧主干仍暂停。WF-PROMPT-01源码补丁已安装/独审通过，但端口探测超时、运行中加载/语义效果仍UNKNOWN/NOT_RUN。保留所有历史预算、失败、签署与正式完成数。

## 用户体验与权限边界

同一个可收起的本地环境面板，不增加tab/新窗口平台。选择Comfy后有明确“启动服务 / 停止服务 / 重启服务”，显示启动中/运行/停止中/外部服务/失败/状态未知及按钮禁用原因。保留检查、应用连接、断开连接与模型就绪等既有信息，断开不是停止。外部Comfy继续可连接/分析，但不冒充LVW拥有，停止/重启禁用并解释；不做自动接管、按进程名kill或关用户整合包GUI。

启动的是本机固定已登记root_id对应的ComfyUI/main.py，配套已存在Python；本机 aki 根为C:/ComfyUI-aki-v2/ComfyUI，配套C:/ComfyUI-aki-v2/python/python.exe。不能运行用户任意脚本、批处理、命令串或任意exe；缺配置/文件明确失败。默认loopback，端口取已验证并已应用连接；有监听者/外部服务/队列未知时不抢占、重复启动或误判自有。固定参数--listen 127.0.0.1 --port ... --disable-auto-launch --offline；--offline仅限制前端/partner nodes，不宣称是进程网络沙箱。直接Python/main.py，不启动整合包启动器/浏览器/安装器。避免其他插件的自动更新/外联：本任务固定图所需插件白名单可采用实际已存在的ComfyUI-ReaVideoBreakdown、ComfyUI-Custom-Scripts配合--disable-all-custom-nodes/--whitelist-custom-nodes，须说明管理模式仅保证本项目反推图，不改变外部用户服务。私有user/temp/log目录；input/output须与现有previews每轮token目录对应（不能把服务指向一处、上传却写另一处）。不改模型/提示词/采样/永久系统配置，不下载。启动不等于模型已装载。

停止/重启只管理本次LVW创建并证实身份的服务进程树，不能因端口/API200/目录匹配认领外部服务。复用现有native_job/native_runtime的WindowsJob、出生身份、原控制管道/EOF和终态证明，不能WSL中只kill互操作代理或按python.exe名结束进程。异常/超时不能写已停止、已释放；未知保留needs_attention和禁止重复启动。UI不可将“停止请求发出”当完成。退出LVW时只清理自有服务；外部服务保留。队列有任务/状态未知、已有图预览/旧分析/清理进行时不能停/重启，先明确失败/提示等待。取消、停止进程、释放模型/显存各是不同状态。

## 最小架构与兼容接口

新增窄Comfy生命周期owner（建议comfy_runtime.py），复用已有原生所有权原语；不要把OllamaRuntime整套copy成新Harness。若native_job需要支持参数，仅增兼容的命令/argv方法，旧Start(exe,...)=serve默认和Ollama路径保持；native_runtime.prepare可添加受限的显式命令入口/参数，旧默认不改变。不做全局运行时重构，不先建设worker平台或改资源清理整套协议。

兼容新API：GET /api/v1/runtime/comfy/status；POST /api/v1/runtime/comfy/start、stop、reset。沿用envelope、same-origin/Host/loopback及X-LVW-Control: local-ui，POST拒绝body/query（不接受路径、PID、argv）。当前用户明确请求页面控制该服务，是本机管理入口的产品授权，不授予随意停止外部进程。启动配置只来自服务器已登记/已应用的连接，不能浏览器提交shell。POST与既有service.runtime_control/previews.assert_idle串行，控制期间新分析/清理/连接切换禁止；持有自有generation时不能悄悄切root/endpoint丢失所有权。

建议status单一DTO {protocol:'lvw.comfy-runtime/1', service:{state,reachable,managed,pid,root_id,endpoint,reason,last_error},actions:{can_start,can_stop,can_reset,reason}}，状态含stopped/starting/ready/stopping/external/failed/unknown。pid仅已证明自有时给，不把可达服务都算managed。新增DTO不改旧/runtime/status/Ollama DTO、strictJob/batch。UI运行时可达和视觉模型已注册/提示词输入已加载分开呈现，调用现有EnginePreviewStatus而非伪造模型就绪。

## 一包实现owner与文件范围

原可见ClaudeCode工作区lvw-wf-mvp-01，当前HEAD同baseline。允许lvw/backend/app/comfy_runtime.py、新增必要小原生适配文件；main.py、config.py、engine_preview.py最小接线；native_job.py/native_runtime.py仅兼容原语增量（runtime.py若绝对必要先读后最小改，不重写旧owner）；frontend src/{App.tsx,api.ts,types.ts,enginePreview.ts,styles.css}及直接相关tests；dist构建产物；直接相关backendtests和reports/wf-comfy-control-01/implementation收据日志。禁止改固定workflow/image/videoJSON、已安装插件/模型、SQL/Job/batch/治理/计划/原有冻结证据。不整文件覆盖最新App和资源控制WIP。

源代码+CPU自检：本派发不启动真实服务/浏览器/模型/GPU/外部网络，不下载。先复用fake transport/native Job double与productionpublicowner检查；真实本机生命周期由root封存候选/命令/rootACK后派生有限子授权执行，用户在范围内无需重批。不造新Harness。实现目标<=45活跃分钟，root集中审查/影响验证，报告实际时间，原累计预算不清零。首次429/实际审批拒绝立即停，不能自动换供应商/root接手/新任务绕过。一个实现包覆盖后台+按钮+状态，自检后一次汇报，不逐文件问。

## C01–C06行为Oracle（不是按测试条数验收）

- C01：实际公开start→status→stop生产owner状态转移，UI按钮POST正确同源路径，显示真实状态/错误/禁用原因；重启先确认旧generation终态再启动，停止不修改草稿/媒体。
- C02：配置仅root_id绑定路径和已有exe/main.py、固定loopback/端口/argv；缺文件、无效配置、body/query或Origin/control头错误无spawn；无shell/download/可见浏览器。不要HTTP200常量证明启动。
- C03：外部/占端口/未知身份不能start抢占或stop/kill；自有停止有确切generation/原生Job-empty/进程退出证据，超时/错误failclosed无假释放；旧服务仍活、PID重用、后端重启等不猜测重新认领。
- C04：preview/旧分析/清理/服务切换/Comfy队列有任务或不可判定时阻止stop/reset与冲突start；快速重复点击/请求串行无重复spawn；配置编辑不丢失旧owner。
- C05：实际参数/工作目录/输入输出/私有日志和清理一致、未启动模型也不标model_loaded；核心图两个插件、固定模型注册/提示词能力仍按旧公开检查，旧Ollama/人工/图片/资源清理不回归。
- C06：定向backend+frontend/type/build退出码和原始日志、候选文件/生产调用路径/限制/耗时；root后续一次真实本机启动→页面状态→停止无推理闭环+隔离独审。源码fake不算真实进程验收，不签Stage/人工/完整V1或prompt质量PASS。

若实际Native复用需要超出此窄包，不扩成数轮协议重写；先给一个集中技术缺口与最小可交付路径，不自行放宽所有权标准。

Placement: this machine (local), the user named it.
