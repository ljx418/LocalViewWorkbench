# M1-B 同Stage连续实现包
状态CODING_ONLY；基准108c2c9aaef6ccbf08e723a3e900889faa3d448a。M1-A独审F0/M0/m1已足够支持编码依赖，不签正式MS01–08/完整R1/V1。原CPU/真实/独审失败与原母预算保留。此包没有真实服务/模型/GPU运行授权。
依赖：ADR16分层准入、已独审Scene/FrameRef身份与v2持久基础、既有v1-multishot Schema/overlay/migration、配置profile及draft中实际代码核对。Codex唯一写owner，隔离审查非实现者。M6-m1在本包加键存在性判定并加入明确null/坏格式负例，不为此重开独立微包。
## B1→B2→B3连续交付
B1 app/shot_evidence.py：严格typed机器输出、JSON重复键/非有限值/拒答退化失败，服务器FrameRefs/actor/时序引用校验，实际domain mapping及纯CPUcanonical PromptSpec；app/shot_workflow.py：既有ComfyClient和真实图片节点图语义，按实际PNG顺序LoadImage1..4→TextGenerateV2→文本history。同次history字符串原样保存，不修补、翻译或让模型填来源；schema允许缺失一侧语言时保留不足，不把双语质量宣称通过。单帧不启动动作变化叙述，静态姿态放character描述。
B2 app/shot_repository.py / shot_jobs.py / shot_routes.py：复用v2 shot_scene_binding/model_run/attempt/分析/父子seal表；只补必要私有运行详情/intent与输出binding，不改canonical Job和旧batch。绑定/父全子计划/claim与seal/CAS/取消/过期/重启/显式重试全部走生产入口。单GPU与现有预览/资源控制共用准入，未知占用阻断。
B3 SceneTimeline/薄ShotAnalysis UI：保留每镜头独立人工稿和版本，来源与建议分开，显式adopt→人工编辑→保存重开/复制TXT/JSON/CSV。所有计划项保留状态，不隐去失败；编译/编辑/导出零模型调用。完整M1-C与R2余项仍按正式范围收口。
## 关键边界
所有新公开DTO与路由直接按冻结v1-multishot Schema/overlay；新增内部DDL/事务状态表在B2首次写前补至同包并pin。旧canonical/schema/version/固定189/29及MS分母不改。新public行为若合同不足先明确增量，不偷偷扩大旧body。
持久任务只短事务；先intent/计费后send、精确prompt_id/history、原raw落盘后解析，source/Scene revision/hash/config/frames/model digest逐项绑定。内存状态不证明对端退出/物理释放。取消/失联不盲重放，不全局interrupt/free共享Comfy；释放未知保留工件/预算并禁止新重负载。
adopt同事务复查Scene current、Shot head及关联、attempt/token/cancel epoch/lease和真实释放；模型只成建议，人工锁优先；canonical revision、revision_source_binding和Workbench snapshot/head一致提交，不能嵌套save_document事务假称原子。原人工/导入/旧Comfy resolver继续有效。
固定profile的num_ctx=null、temperature=null表示本节点不配置这些跨引擎参数；记录实际sampling-off传参默认值，不谎称执行Ollama的ctx4096/temp0.2。完整submitted graph/profile/template/node/model身份均保存。
## 定向检查与运行准入
先B1–B3必要CPU生产路径/负例、类型构建，自检收据由真实退出码/原日志生成；一个集中审查包，不按文件派审。guard/controller沿用现有，source节点从实际AST封存，不预造测试PASS。输出父目录前置必须可证。
真实运行另需候选/工具/模型/样本/图/端口/有限动作/时长/清理子授权；母COMPLETE03账本不清零。首个公开短片pilot后再完整固定矩阵；旧WF试验预算耗尽不复活。普通JSON/HTTP成功不证明人物/场景/动作语义质量。
