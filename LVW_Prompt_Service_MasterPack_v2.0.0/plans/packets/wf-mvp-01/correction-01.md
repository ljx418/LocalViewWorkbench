# WF-MVP-01｜唯一集中纠偏包01

基准786356cf2cd4e4bed7d504942a83f386de06f8c0；依据隔离独审source-cpu-review.md，Fatal0/Major8。首次真实图片/视频尚未运行，槽位未消耗。本包是同一WF-MVP-01的一次纠偏，不是新Stage或新预算。不要逐问题拆派/独审或增加框架。

## 一次完成以下修正

1. UI生命周期：终态重置请求running，区分远端admission/cleanup；保持同文件可再运行。运行期间统一阻止换文件/拖入/素材类型切换，或确保已接收ID继续受控跟踪，不能只丢epoch导致parent永久busy。读状态失败做有界只读重试，不使轮询静默停摆。重跑前保留已编辑卡片，需要显式替换；不要在run开头清空它们。
2. 取消：点击即同步撤销本次结果发布，晚到success也不能填卡。取消POST响应和GET都绑定epoch/ID。cancelled UI状态仍须跟踪已知id到execution terminal与cleanup released/明确unknown，按真实admission锁跨引擎禁用重负载。不得为了恢复按钮而谎称GPU已停止。
3. 文件归属：记录自己确实创建的输入文件/目录；校验配置父根、token、返回SaveImage的subfolder/type/filename及真实文件边界，拒绝链接/逃逸/错误归属。删除验证的本轮文件并只移除空目录，不rmtree可能含其他内容的推测output目录。无输出receipt时不能声称未知输出已清理；图片不触碰推测的视频output目录。
4. 准入：队列字段必须结构正确，缺字段不是idle。副本准备后、唯一POST之前再读队列并复核取消。承认Comfy无原子外部队列租约，不承诺消除所有外部竞争，但不忽略已知占用。preview_conflict复用旧service.ensure_resource_admission的无副作用lease检查；资源清理body校验后紧邻控制交接再次检查preview准入。
5. 提交/终态：发送前标记identity-unconfirmed，POST取消/传输未知时保留文件与锁。仅接受有效prompt_id。已知id的短暂history错误在总deadline内有界恢复，绝不重发POST。异常/非终态history不当terminal；无法证明仍unknown锁定。保留既有partial-node-error跟踪逻辑。
6. 固定权重/来源：该profile只可选择指定完整9B文件，移除任意模型override或明确拒绝不匹配，不破坏Ollama。静态常量是expected_model_sha256，不能宣称另一/未验证文件的actual hash。实际9B摘要由root真实运行绑定；添加固定图hash到preview/export/现有build_id（不新建指纹系统）。
7. 结果/边界：拒绝顶层和单镜头_raw/_error、空描述/提示词及无用占位结构，raw继续保留。允许真实unknown文本，不要求模型编造填满。时间只能为有限合法成对区间或同时unknown，不发布单端越界值。利用既有上传元数据早拒绝>10秒源；实际分析副本必须证明正的有限duration/fps/尺寸/frame_count且≤80帧/640/8fps，未知不按0放行。不扩新数值质量门槛。
8. 本机启动：修改现有START_LVW.cmd可靠转发/规范化可选Comfy根和endpoint到WSL；提供一个ASCII+CRLF的START_LVW_COMFY.cmd（或等价现有入口薄配置）使用已明确本机C:\ComfyUI-aki-v2\ComfyUI，不写永久配置、不启动可见浏览器自动化、不重启Comfy。复用旧服务时配置不一致须选空闲端口/要求明确重启，不能误用未配置Comfy的旧实例或kill它。保持原Ollama启动方式。不要改Launcher.cs/重编可信exe。

同时处理低成本相关Minor：图片编辑写positive_prompt而非影子video_prompt，清空不复原旧字；采纳混合来源清除旧adoptedRun标记；active profile提示10秒/8fps限制；兼容错误envelope。按媒体类型判定节点可用性如需额外范围则列限制，不新增后台自动下载/管理平台。

## 范围及自检

原implementation.md允许文件内修正；额外只允许`lvw/backend/app/build_info.py`、`START_LVW.cmd`、新增`START_LVW_COMFY.cmd`及必要相关现有测试。这是精确范围扩展，不改旧合同/SQL/Stage包/原WIP/运行授权。原packet保留字节，纠偏包单独hash。

同一工作区/原实现owner交付一个新commit、同范围CPU自检原始输出、build、与8组finding逐条映射的简短说明。既有快速pytest4文件+前端test/types/build按影响执行一次，保留旧失败。新增测试优先实际入口/状态/文件归属负例，不按条数堆测试。无模型、服务、浏览器或外部网络运行；root将统一绑定真实DOM/图/视频，不让实现者自签验收。

建议≤90活跃Agent分钟，原8h累计上限不增加。不能完成时集中列具体剩余，不再启动下一轮纠偏。FIRST429/审批拒绝立即停止。真实样本/模型/图profile不变，禁止下载或改Comfy安装。
