# WF-OLLAMA-ADMISSION-01 — 环境切换后资源准入诊断与最小修复

用户2026-11-29反馈“Ollama似乎无法解析视频”，补充实际错误为：切换两个环境后检查显示“本机 Ollama 服务可达，但没有可用的视觉模型：资源释放尚未确认，请先完成资源清理”。本包处理该实际错误，不将其误诊为视频解码失败或借机重构视频引擎。基线3e327cb46e1da83e100a8ba21eb5d1a3d207fdd2，旧R1主干暂停，既有预算与失败保留。

## owner与范围

原Orca可见ClaudeCode实现owner，原工作区lvw-wf-mvp-01；Codex门禁。先读AGENTS、当前执行坐标、本包和相关源码。主目录的治理/文档WIP不复制覆盖、不提交。单包最多45活跃分钟，零真实服务/模型/GPU/浏览器/下载/外部请求。首次429或审批拒绝立即停，禁止循环、换供应商或自动Codex接手。若仅凭源码无法确认现场具体原因，如实给出可能分支与还需的最小只读观察，不猜测实际进程状态。

允许改：lvw/backend/app/runtime.py、service.py、resource_cleanup.py、main.py和provider.py的必要局部，以及frontend/src/App.tsx、enginePreview.ts、types.ts及直接定向tests；需要时构建dist。仅为当前准入问题改动，不重写资源所有权协议，不改公共Job/SQL/工作流/提示词/固定分母。报告写reports/wf-ollama-admission-01/implementation。既有node_modules可复用，不安装依赖。

## 必须完成

1. 沿生产runtime.status/native_admission、provider lease、service admission、前端环境切换/检查/资源清理复算：哪些具体分支导致RESOURCE_RELEASE_PENDING，是否纯切换/晚到读取能污染其他环境，是否已证明终态仍不释放。给源码位置和实际可复现CPU证据。
2. 修正确定的错误，且真实遗留lease、未证明EOF/Job-empty、身份歧义、清理未知必须继续fail-closed。不能清空_native/_lease/_cleanup_pending、假装释放成功、关闭未知进程或因为API可达而接管外部服务。
3. 前端不再把资源准入阻断描述为“没有视觉模型”。区分服务可达、模型登记、资源准入；给正确的下一动作。若当前控制状态无法安全清理，不展示可行的假按钮或一键跳过保护。
4. 状态/诊断需保留真实具体原因（既有兼容字段优先），避免所有失败都只剩同一句话；不要泄露凭据、绝对私有路径或原始异常堆栈。
5. 定向验证正常外部/托管Ollama可用、真实遗留资源被阻止、已证明终态恢复、两环境切换/迟到观察不污染、人工稿保留；只覆盖实际修改影响，已有绿证据复用。类型/构建按前端改动执行；不跑完整GPU矩阵。
6. 不改Ollama“最多4帧逐帧外观”的分析合同或声称已达Comfy分镜能力。本轮不解析真实视频，原用户视频解析报障尚须现场准入恢复后按影响验证。

## 交付

提交候选与真实命令/退出码、修改文件、根因/不能确认项、CPU证据、风险、实际活跃分钟。只报告READY_FOR_REVIEW，不能自签Stage或真实现场恢复。不在无新证据时扩成多轮微包。

Placement: this machine (local), the user named it.
