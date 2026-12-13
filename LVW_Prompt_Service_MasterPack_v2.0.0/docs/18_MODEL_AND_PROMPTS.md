# 18｜模型、规则和Prompt实现

> **2026-11-30 路线变更已批准**：按[ADR-25](adr/ADR-25-COMFY-PRIMARY-OLLAMA-V3.md)，V1/V2图、视频默认ComfyUI；Ollama旧路线固化暂停，前端禁选，兼容适配移至V3。下文历史可选引擎/双路要求在此范围被覆盖；不代表实现或验收已通过，不解除现有预算阻塞。

> 本文顶部及下方“R1主干暂停/本轮不继续”的状态描述是2026-11-29历史快照。用户之后恢复完整V1 goal并授权Codex继续；当前开发坐标和限制以`plans/execution-control.json`及最新goal为准。

> 2026-11-29最新交付：WF-COMFY-CONTROL-01候选`3e327cb4`已合入，同一控制面板的Comfy启动/重启/停止通过真实页面→API→Windows Job验证（5项、74秒）及隔离独审F0/M0/m0；原人工稿保留，终态私有目录已归档清理。新提示词节点输入已实际加载登记，但本轮零推理，不代表语义质量提升。见[验收页](../reports/wf-comfy-control-01/acceptance.html)与[操作说明](../reports/wf-comfy-control-01/delivery.md)。待用户体验；旧R1主干暂停、正式V0–V3完成数不变。下文较早加载未知/待独审描述为历史快照。

2026-11-29 Comfy视频路径增量：固定`lvw/backend/app/workflows/video.json`的node4携带`system_prompt`与`user_prompt_template`，是该路径提示词的单一权威，见[实际原文](../reports/wf-prompt-01/acceptance.html)。可选输入补丁已安装到本机ReaVideoBreakdown；不传覆盖值的其他工作流保留原默认。覆盖空镜/环境/物体/动物/人物和可见事件顺序，不补造全片剧情、隐藏因果或声音。Qwen3.5-9B、3帧/镜头与512px输入未变。源码及部署CPU验收已完成，但本机服务探测超时，运行中是否加载与模型效果仍未验证；不将本段扩大到Ollama/图片提示词。部署与备份见[收据](../reports/wf-prompt-01/deployment-01/receipt.json)。

历史R1a曾使用Ollama gemma4:26b；该实现及证据仅供历史范围追溯，不代表V1当前引擎。按ADR-25，V1/V2固定以ComfyUI工作流和已批准模型profile为主路线，页面不得暴露Ollama选项或自动fallback。Heretic/H3编码器文件不直接当聊天VLM；新模型只在明确质量/兼容缺口并批准后引入。无云fallback或模型权重下载。

## 单次分析

安全读图/EXIF/色彩/透明合成→限制长边/像素→视频附时间性质→系统规则+六模式+用户意图→Ollama /api/chat→raw→Schema解析→机器建议。外层run_id/hash/模型/时间由代码填，不让模型生成。format仅校验形状，不确认事实。

默认num_ctx4096、num_predict1536、temperature0.2、单并发、4帧；8帧/8192必须单独实测。thinking参数仅在/api/show证明支持时配置，不臆造参数；默认不保存内部思考字段。超时/解析异常不无限重试、不重复抄问绕过模型行为。

## 模式与模板

六模式文件只设视觉观察重点与创作边界。统一四来源域后，CPU compiler根据目标做结构排列和字段取舍。每次编译存模板版本/hash和warning。用户锁定优先；合并冲突返回提示。图像自然语言与SD标签分开；edit/motion专用模型适配确认后才启用，不用名字冒称已对接。

R1a 的六种视觉模式必须真实进入模型消息，不能只写结果元数据。内容处理提供 `standard`、`faithful`、`adult-art`、`medical` 四个固定预设；用户可追加最多 800 字的低优先级分析偏好。固定 system prompt、JSON Schema、事实/推断/未知边界不能被图片文字或用户偏好覆盖。`adult-art` 对确认成年人的美术裸体和成人 NSFW 使用客观、非评判语言；年龄不确定进入 unknowns，不得擅自认定成年或色情化。

模型输出中英缺一项就标缺失，不能靠拼接宣称翻译准确；允许用户手填或显式新建润色任务（非V0必需）。negative仅来自用户/模板兼容配置，不反推“原图真实负向词”。

## 模型未回答

明显声明不提供内容可记MODEL_REFUSAL/DECLINED，不能因某词或空字段自动判违规；不确定记NO_USABLE_OUTPUT。UI保留raw、建议、人工稿。没有NSFW分类/审批；文件/访问安全继续生效。

## 工具复用

PA已有规则通过许可证与本机版本核查后使用；输出cleaner不得修改raw/人工版本。OIP风格卡可选，只读参考不作为事实来源或模型能力。生成器不支持的参数留notes，不能造成错误参数请求。

## 设计参数与现有实参的区别（2026-11-22核对）

上文4096/1536是设计基线；当前provider.py单图默认ctx2048/predict512，视频默认ctx4096/predict768，受控路径另有override。不能把文档默认值当作所有真实请求配置。[docs39](39_VISUAL_UNDERSTANDING_CONVERGENCE.md)记录能力Gap、人体艺术描述、单次观察复用、失败诊断与最多一个模型挑战者；尚未修改生产模板/参数或证明模型能力。

## 引擎与模型分别配置

早期docs40/ADR-22曾设计Ollama、Comfy或已适配本地HTTP任选；该V1路线已由ADR-25覆盖。V1/V2按Comfy固定图执行，Ollama/其他HTTP兼容移至V3；模型须适配运行时及任务。服务连接、完整视觉生成、帧顺序和时序能力分别验证。H3条件编码器不能仅凭名称代替完整视觉语言模型；模型/profile变化保留新来源身份，不静默回退或重写旧raw。

工作流迁入按ADR-23指定`Qwen3.5-9B-abliterated_int8_convrot`完整视觉生成权重；原Gemma/Ollama默认仅适用于旧路径。文件存在、hash、节点注册及真实图片/短片兼容须在有限preflight/验证中确认；该特定MVP历史状态不覆盖当前完整V1 goal，也不能宣称降低拒答率或动作质量已达标。文件缺失时列单一明确阻塞，不试用H3 32B或静默替换模型。
