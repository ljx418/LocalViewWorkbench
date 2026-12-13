# 架构与所有权

## 拓扑

浏览器中的LVW React页面 → 同源FastAPI → 固定Comfy适配器 → 用户管理的本机ComfyUI → 固定workflow和一个兼容模型profile → 该次prompt_id绑定的history/output → 页面模型建议区 → 用户人工稿 → 复制/TXT/JSON。

SQLite/本地工件用于当前代码已提供的工作台记录；不因此承诺V1级 revision、恢复或资产图谱。

## Owner表

| Owner | 现有入口 | 本期职责 |
|---|---|---|
| UI | lvw/frontend/src/App.tsx、api.ts、EnginePreview*.tsx | 上传、显示服务/profile状态、进度、结果、错误、人工编辑与导出 |
| API | lvw/backend/app/main.py、media.py、service.py | 输入限制/预处理、请求接入、状态查询、人工稿保护、错误传递 |
| Comfy适配器 | lvw/backend/app/engine_preview.py、workflows目录 | 固定workflow、输入到Comfy转换、prompt_id绑定与history解析 |
| Local store | storage.py、workbench.py、v0_import.py | 只维持实际已提供的本地历史/工件行为 |
| 用户Comfy服务 | 外部本机loopback | 运行工作流，可被多个任务共享；LVW不管理进程生命周期 |
| 模型profile | Comfy节点+工作流+权重文件hash | V0候选固定为Qwen3.5-9B + minimax；图片TextGenerateV2、视频ReaVideoBreakdown，按单profile运行 |

## 关键约束

- 前端不直连Comfy、模型文件或数据库。
- endpoint只允许获准loopback目标；不清队列、不全局interrupt/free、不停止或卸载用户服务、不删其他任务文件。
- 每个结果绑定输入hash、实际workflow/profile、Comfy prompt_id/history及输出；仅有HTTP 200/202不证明推理完成。
- 超时按原请求身份轮询；身份不明、解析失败、拒答、空输出、乱码不得冒充成功或触发盲目重发。
- 模型建议、原始结果和人工稿分开；晚到结果不得覆盖人工稿。
- Ollama旧代码保留作历史/兼容基础，但V0/V1界面不可选择、不可自动回退。

## 模型能力边界

三个32B H3权重在历史Comfy Qwen3VL_32B文本生成route上不适用于反推文本，不重放旧失败运行。用户授权工作流明确将Qwen3.5-9B加载为`type=minimax`：视频由原生VLM CLIP接口驱动ReaVideoBreakdown，图像由TextGenerateV2读取；这是当前最直接可复用候选，不代表真实LVW调用已验证。Qwen3.8-VL 27B GGUF+mmproj通过QwenTE/llama.cpp和skill提示执行图片/多图提示词增强，是不同推理栈，不加入V0主链。禁止静默模型fallback或同一候选混用不同模型输出。

视频API图必须把`GetVideoComponents`的实际FPS传入`ReaVideoBreakdown`；用户提供的GUI来源图缺此连线并含遗留显示节点/无效link，实施时复用清洁API图语义而不是保存的ShowText输出。节点源码采用有限帧抽样与OpenCV镜头/图像运动量测；报告须区分VLM描述、镜头边界和像素运动近似，不声称物理相机轨迹。详情见`12_COMFY_WORKFLOW_AND_WEIGHT_AUDIT.md`。

当前工作树已有`LEGACY_PROFILE_ID=comfy-qwen35-9b-v1`及`workflows/legacy_qwen35/{image,video}.json`，其节点图使用该9B模型；profile尚不是代码中的默认`PROFILE_ID`。legacy video图使用`timestamped_images`并传真实FPS，且带逐帧证据提示；启动前会探测当前Comfy节点的对应能力。新版本实现可优先核对并复用此已有profile，而不是从H3 profile整份复制。激活默认选择前必须绑定并核对当前候选文件和引用关系。

## 媒体与数据
- 图片/视频在页面/API有界传入；原媒体不被覆盖。
- 视频实际采样必须披露采样方式和覆盖区间；未观察到的内容标为未知。
- V0只声明实际测试的会话/历史行为；不引入新Schema来宣称V1持久化合同。
- 成人类别不作前置屏蔽，但不从图像推断年龄/身份/同意或不可见内容。
