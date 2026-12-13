# R1保存重开与Comfy来源接线：下一包准备

状态：DESIGN_PREPARATION，不是实现/运行准入，不改旧冻结manifest。当前运行与独审候选29a44f92保持不动。用户完整V1 goal及Codex接手授权持续有效；当前语义质量缺口不因本设计关闭。

## 复用而非重写

从c2ff8a9核对storage.py/repositories.py/revisions.py/shots.py/workbench.py/workbench_models.py、对应旧测试及前端保存/历史辅助模块，保留已修WB15–20。旧工作树的临时DB、运行日志、私有数据不搬入新产品。main.py/media.py/models.py/App及资源控制均按功能合流，不整文件覆盖。当前Comfy默认、Ollama禁选、人工稿保护和60秒profile保持。

存储owner：storage负责版本/事务/约束准入；repositories唯一SQL写owner；media持久上传元数据、原hash与工作副本hash；shots/revisions负责CAS与不可变修订；workbench负责六编辑字段原样保存、来源快照及幂等；前端单一编辑上下文负责dirty/历史选择，不创建第二个草稿owner。

## 来源桥接必须满足的具体语义

旧ModelRun/Job没有provider枚举，不能因此假定当前PreviewRecord已是这两个公共实体。桥接应是实际Preview执行的服务端不可变来源表示，不是浏览器raw反序列化或伪造另一条已执行任务。

- 浏览器只能提供服务端返回的来源标识，不能提供raw、模型digest、Job状态、帧hash。新增preview来源标识采用兼容overlay并明确版本，不变更strict Job字段/枚举，不改旧SaveRequest的幂等语义。
- 来源ID绑定真实preview_id、实际prompt_id及本次尝试；尝试ID由服务端执行创建时产生，不借旧Ollama run_id。若将实际Preview任务投影为通用Job快照，必须逐字段说明真实对应关系、状态与资源语义；不是另造一个假任务或第二个执行器。
- 只接受真实成功、非取消、execution终态且本轮工件cleanup released的记录。记录模型tag、已核实digest（不可核实明确null）、workflow hash、profile/生成及采样配置hash、原媒体hash、分析副本hash、raw和解析结果；unknown不能写成released。共享模型常驻不冒充已卸载，Job资源状态只指明该次执行/工件的实际终态。
- 模型观察陈述不自动成为已核实事实；raw与推断/unknown独立保留，创作video_prompt进入创作域。机器采纳标记model_adopted，后续人工修改是human后代；不偷偷将采纳存为manual以绕过来源验证。
- 预览只有近似副本秒，不能构造decoded_pts或无证据的FrameRef hash。缺少正式帧证据保持unknown，保留原始reader_input供审阅，正式M1再补真实PTS/帧证据。
- 源快照由服务器生成并绑定hash；旧raw/修订不改写。保存后重启读取存储快照，不重做模型调用；缺少旧运行内存不能丢失历史或把机器稿改为人工稿。

进入实现前一次选定兼容来源overlay及固定DTO，把上述映射落为可验证合同，随后冻结允许文件和精确检查命令；不边实现边扩大Schema。

## 同一实现包的工作顺序

1. 复用旧存储及不可变修订owner，合流当前媒体/资源入口并跑已有PP01–16实际公开入口及事务/CAS/幂等负例；所有DB为新隔离临时根，不读用户数据。
2. 来源桥接及旧/新来源兼容，旧RW15–20负例复用；每个真实状态都有生产owner，不用fixture字符串证明接线。Comfy缺失时人工保存仍可用。
3. 复用保存/文档列表/重开/历史/复制上下文UI；一次覆盖dirty拒绝、迟到历史、机器稿血缘、中文六字段原样及导出一致，不在后端完成后再临时发现UI义务。
4. 封存新候选，以两个独立服务进程验证保存→退出→重开→编辑新修订及旧历史不变；不加载模型也可先验证人工路径。模型采纳来源的真实验证使用合法有限授权，不拿旧fixture冒充真实来源。
5. 同一R1集中审查与正式义务覆盖复算。后端/切片通过不自动关闭完整R1；六模式四目标及累计义务、旧V0依赖、人签和完整V1质量单独列账。

本文件不把WF质量失败降级，不推断S3依赖已通过。正式R1入场需核对既有源码准备准入、必要依赖与当前合同映射；原工作流MVP不是完整R1的替代物。若必须调整依赖，只能显式裁决及保留延期目的地，不能静默跳过人签或固定门禁。
