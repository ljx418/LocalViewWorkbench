# WP-WF-ENGINE-CONTROL-UX1｜人工体验反馈：引擎/路径选择和真实状态

用户最新要求：Comfy已启动但前端仍“模型未就绪，可人工编辑”，右上角应可选择加载路径、显示真实加载状态，按钮须有实际作用。此前WF-MVP-01已在f0b60f627e36288c1c14fff0916636ad6c9829a1自动验收通过，人工未签；不得重写旧通过/失败。本包是用户此次追加的控制面板体验修正，不恢复旧R1主干，不重置旧8小时或母运行账本。内部调度目标：实现≤45活跃Agent分钟、root验证/差异审查≤30分钟；不是虚构用户新增数值预算批准。

原ClaudeCode唯一实现owner、原lvw-wf-mvp-01工作树，基准f0b60f62。根控已核实旧实例退出/容量。按已通知假设实施“引擎＋本机已登记目录”，不是任意权重文件上传；若用户后续纠正偏好，及时接纳。

## 根因与交付行为

App.tsx的engine初始永远ollama，statusText和runtime-panel永远读Ollama；选择Comfy后resourceLocked整体禁用旧按钮，状态探测还停止。这使用户看到错误引擎状态，与真实Comfy连接脱节。

1. **右上角**可选ComfyUI/Ollama，同一个App选择状态驱动顶栏、控制面板、分析入口；原左侧按钮如保留必须同步，不再有两份引擎选择。初始读取服务端建议（已配置Comfy或已知安装目录存在则推荐Comfy，否则Ollama），用户手动选择后异步探测不能夺回选择。
2. Comfy显示本机目录选择、loopback连接地址、固定完整9B权重文件名/相对位置。默认登记范围仅Settings已配置根与用户明确给出的`C:\ComfyUI-aki-v2\ComfyUI`（Windows/WSL规范化去重），不递归扫描或猜测其他用户目录。目录通过服务端root_id选择；不接受浏览器任意绝对路径/模型/工作流。UI说明目录设置仅本次LVW服务会话，重启不假称持久保存。
3. Comfy按钮为真实有意义的**检查连接、应用路径/连接、重新连接、断开本项目连接**。不显示无效Ollama启停按钮，不把“断开”冒充关闭共享Comfy，不调用全局interrupt/free/terminate。Ollama仍显示原有受控启动/重置/关闭/清理，仅有ownership允许才可操作，禁用给出可见原因。无论服务如何，手工稿编辑与下载可用。
4. 状态分离：服务在线/离线、节点是否齐、指定模型是否已登记、队列忙/空闲、执行/清理状态。仅“服务HTTP可达”不等于就绪/模型驻留。Comfy现有public API没有按指定模型查询显存驻留的可靠接口，必须显示**驻留未知／按需加载**和解释，不能把显存占用或旧成功记录当当前已加载；Ollama沿现有/api/ps真实loaded状态，失败不当已卸载。不要为此安装插件、改Comfy源码或发起无输入的假装载推理。
5. 顶栏文案跟随当前引擎：Comfy就绪为“Comfy可分析（按需加载）”，队列忙/路径缺失/节点或模型缺失各自准确说明；不能因Ollama离线显示全局模型未就绪。正常轮询Comfy状态不加载模型、不启动Ollama。App集中拥有Comfy状态并传给预览组件，避免顶栏与组件独立轮询出不同结论；父busy/锁随最新状态更新，人工稿/展示来源不受选择或配置覆盖。

## 最小兼容API/安全协议（本薄预览overlay，旧合同不变）

- `GET /api/v1/engine-previews/locations`：envelope内`locations:[{id,label,root,available}]`、`current:{root_id,endpoint,enabled,revision}`、`recommended_engine`。只枚举上述服务端登记根，路径可显示但写入只接受id。
- `POST /api/v1/engine-previews/connection`：strict body `{root_id:string, endpoint:string, enabled:boolean}`，沿require_runtime_control及现有Host/Origin，返回同一current+即时status。endpoint仅无凭据/查询/fragment/basepath的literal HTTP loopback（沿现有ComfyClient校验），不跟redirect、不读环境proxy。禁止任意文件/HTTP/SQL/shell。
- session内更新EnginePreviewService的本地有效settings/client配置即可，不改Ollama provider或全局Settings/永久配置；有active预览、unknown retained admission、旧analysis/controller/lease时拒绝配置，且最终mutation前再检查，不能借重新连接清除未知任务/清理锁。没有await的原子配置切换，revision单调递增；晚到旧配置status不得覆盖新配置结果。
- status新增兼容字段可表达service/model/load state与来源，旧字段和原入口保留；disabled明确CONNECTION_DISABLED，缺路径仍能单独反映服务是否在线，不能把路径缺失误报成服务没启动。当前默认固定9B不开放模型替换。

## 文件/检查/收据

允许`lvw/backend/app/{main.py,engine_preview.py,config.py}`，必要时一个小的本地connection helper；前端`App.tsx/EnginePreview.tsx/api.ts/types.ts/styles.css`及必要小RuntimePanel组件/helper；直接测试、dist；本包reports/engine-control-ux1/implementation。禁止改旧runtime/native_runtime/provider核心、SQL/strict Job/Stage门禁/旧报告、Comfy安装、个人技能或启动未知进程。

先定向backend公共入口/配置负例及frontend测试，再类型/构建；每命令≤240秒，累计自检≤900秒。可复用主树node_modules只读链接，用后移除。不得安装新工具链；**不启动API/Comfy/Ollama/浏览器、不读真实端点、不加载GPU模型/下载**，root封存后派生原母授权有限child做0模型真实API/DOM验收。不要重跑已关闭模型矩阵。

必须覆盖：默认Comfy和明确手选不被抢回、状态不会串引擎、不同路径/断开/重新连接有准确结果、错误root_id与非法URL拒绝、配置切换busy/unknown failclosed、模型登记≠驻留、手工稿保护、旧Ollama入口和受控按钮逻辑。CPU模拟仅证明接线/负例，不自签体验PASS。

交付commit、implementation/receipt.md、变更/风险/原始命令退出码日志，READY_FOR_REVIEW；工具实际时钟记录，首次429/审批拒绝即停，不自动切供应商/root接手。root随后先实际DOM/元数据闭环，必要问题一次汇总，最后同一隔离审查上下文做差异复核。

Placement: this machine (local), the user named it.
