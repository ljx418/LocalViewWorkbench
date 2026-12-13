# 架构审计、差距与落盘迁移图

## 审计结论
React/FastAPI/SQLite/Comfy单体保留最贴近目标且复用现有代码最多。应复用当前media/job/preview工作流，不造第二套UI或微服务。用户管理、可共享的Comfy服务比由LVW强占或重启更贴近真实部署。

本次用户授权的工作流与插件源码审计进一步确定V0最小模型路线：图像`CLIPLoader(Qwen3.5-9B,minimax) → TextGenerateV2`；视频`LoadVideo → GetVideoComponents(images+actual fps) → ReaVideoBreakdown(CLIP)`。用户提供的GUI视频图存在FPS未连接、无效link及旧ShowText内容，需复用清洁API图语义而非旧显示结果。Qwen3.8-27B QwenTE图片提示词增强图不属于视频时序主链。

dirty worktree中已存在的`comfy-qwen35-9b-v1` profile及`legacy_qwen35`两份图进一步复用上述模型。其视频图使用`timestamped_images`，传入真实FPS和带逐帧依据/观察-解释分离的提示；`engine_preview.py`有对应输入能力探测和结果owner。现行profile常量仍把H3 32B置于默认，将9B置于legacy名下；因此V0-LU实施差距是受控变更默认profile/界面说明并确认历史H3收据不可复用，不是新造引擎。

## 差距
1. 当前文档仍将Q01/Q16语义质量及S3与V0出门绑在一起；必须引入用户批准的单次V0-LU overlay。
2. 三个历史32B H3模型不能用于当前文本生成route；无限制加预算或重试不会修复结构能力缺口。
3. 9B模型已被参考API图使用，但LVW当前候选在目标Comfy端点的真实执行和质量未实测；运行前仍要绑定节点对象、模型hash、输入处理与结果来源。
4. 页面有Comfy配置/结果处理代码，仍需V0候选真实入口、导出、失败和稿件保护证据。
5. SQLite和本地历史实现存在，但现行文档混合V0-V1承诺；V0-LU不得自带完整R1合同。
6. docs39历史文字含成人裸露的限制，本包提出版本化去掉类别硬拦截，保留证据来源、unknown与不过度推断。
7. 多份PRD、路线和release gate处于dirty/WIP；本次不直接重写这些未知变更。
8. 视频旧GUI图默认legacy读入且FPS未连接；正式时间显示只能用本次生产图实际返回的精度，稀疏采样限制要披露。

## 后续迁移矩阵
| 目标权威 | 更新方式 |
|---|---|
| README、FULL_SPEC、docs/00、01、03 | 版本化指向本包，删除重复冲突的现行表述；保留历史解释 |
| docs/04、05、06、13、24 | 将V0-LU及V0-S3子项重新映射；不直接改历史完成事实 |
| docs/39 | 用版本化事件移除成人类别性阻断，并写中性可见描述、unknown边界 |
| requirements/acceptance_cases/release_gates/tasks | 新建不可变overlay和新case ID；记录supersedes，不减少历史集合 |
| execution-control | 所有包通过校验后最后更新投影；仍可追溯旧20/59和旧坐标 |
| docs/INDEX、agent handoff模板 | 链接一套资产包和总览，不另造平行规范 |

## 审计限制
大量工作树WIP/暂存及未跟踪项没有冻结成同一候选；因此架构审计是设计输入审计，不是最终代码review。资料来源为2026-12-13只读快照。文档包若获确认，下一步先冻结独立实现候选文件边界，再运行独立review。

## 结论
架构方向可行。V0-LU的验收门槛需要由候选overlay、映射表、校验和一次独审具体化后才成为执行权威；当前不能宣布Gate0、Q01/Q16、S3或V0已PASS。
