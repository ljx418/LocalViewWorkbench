# WF-MVP-01｜实现收据（source + bounded CPU selfcheck）

状态：**READY_FOR_REVIEW**（实现者自检，不自签 Stage/M1 PASS；真实模型运行与样本绑定由 root 派生）

> 集中纠偏01（在 `786356cf` 之上）：八组 finding 与相关 Minor 的逐条映射见同目录
> `correction-01-receipt.md`，该轮 CPU 自检原始输出见 `correction-01-backend-tests.log` 与
> `correction-01-frontend-tests.log`。下文描述的是首轮交付口径，纠偏后的行为以该收据为准。
>
> 集中纠偏02（在 `6a87c9a1` 之上）：五组未关闭问题的逐条映射见同目录 `correction-02-receipt.md`，
> 该轮 CPU 自检原始输出见 `correction-02-backend-tests.log` 与 `correction-02-frontend-tests.log`。
> **最新口径以 `correction-02-receipt.md` 为准**（跟踪态与展示态分离、取消不发布任何结果、
> 整条路径链校验、图片字段类型校验、启动器整串配置比较）。
>
> CPU 纠偏03（在 `fb0389b1` 之上）：按主树 `cpu-dom-01` 的四条真实 DOM 失败闭环，
> 逐条调用路径映射见同目录 `correction-03-receipt.md`，该轮原始输出见
> `correction-03-backend-tests.log` 与 `correction-03-frontend-tests.log`。
> **最新口径以 `correction-03-receipt.md` 为准**（本地阶段显式失败即释放、取消不触发 POST、
> 轮询只在清理 released/明确 unknown 时停读、配置信任边界含 base 与祖先、启动器读 `data.comfy_config`）。
>
> CPU 纠偏04（在 `21616584` 之上）：只改两条已复现路径——创建 POST 已发出而 ID 未返回时的取消
> （ID 返回即独立启动 GET，取消命令并行且自带截止时间，回包只作确认；创建回包丢失记为结果未知而非已取消）、
> 以及视频无 SaveImage 回执时 output/token 悬空链接（核验到 token 本身，链接/不可读/不可证明一律 unconfirmed，
> 终态 unknown，链接保持不动）。逐条映射与工具时钟时长见同目录 `correction-04-receipt.md`。
>
> CPU 纠偏05（在 `467b7ad2` 之上）：只改 `START_LVW.cmd` 的 `:probe_config` 取值命令一行——
> 去掉管道（`$r=Invoke-WebRequest …; $j=ConvertFrom-Json -InputObject $r.Content; $j.data.comfy_config`），
> 绕开 cmd/for/f/引号/管道的多层转义；真实 cmd+PowerShell 的语法验证与差异见同目录 `correction-05-receipt.md`。
>
> CPU 纠偏06（在 `df15ca12` 之上）：只改图片解析的 observations 兼容——非空文本列表或
> 「键值均为有效文本的非空分类映射」，映射按稳定顺序渲染为「类别：观察」且只用原文；
> 嵌套结构、数字、bool、null、空键值、`_raw`/`_error` 与重复标点仍拒绝，既有负例继续有效。
> 逐条说明与真实 raw fixture 的来源见同目录 `correction-06-receipt.md`。
>
> CPU 纠偏07（在 `8b73842e` 之上）：只补映射**键**的结构空检查（与值、数组项同一组条件），
> 纯标点键如 `？！` 被拒；说明见同目录 `correction-07-receipt.md`。

- 日期：2026-11-27
- 实施包：`plans/packets/wf-mvp-01/implementation.md`（冻结范围）
- 基准提交：`b40ef07d5160d9a8d82b4aa303d2a5de0d41028b`
- 工作区：Orca 子工作区 `lvw-wf-mvp-01`（分支 `ljx418/lvw-wf-mvp-01`），基于 `b40ef07d`
- 未触碰：root 工作区、原 `lvw-v1-d0-implement`、既有 WIP、旧持久化 goal、contracts、SQL、旧 Stage 包、治理文件、其它报告
- 交付形式：本地提交（单次合并提交，见「变更清单」）；未推送远端

## 1. 交付内容

### 后端桥接（新增 `lvw/backend/app/engine_preview.py`）

固定 profile `comfy-qwen35-9b-v1`，固定模型 `Qwen3.5-9B-abliterated_int8_convrot.safetensors`
（登记名 `Qwen3.5-9B-abliterated_int8_convrot`，模型 SHA256 `e7ba909fd9d9e2557eb566e00ffb34226706f3e7425dc3f187246382edc282f6`，按 root 提供的值记录，本包未下载、未验证该权重）。

| 入口 | 行为 |
| --- | --- |
| `GET /api/v1/engine-previews/status` | 只读 `object_info` + `queue`；不加载模型、不提交工作流。返回 `available/available_by_kind/reason/message/model/expected_model_sha256/actual_model_sha256/required_nodes/workflows/workflow_sha256/queue_busy/comfy_root_configured/comfy_root_resolved/admission_blocked/admission_note/capability_note`。明确写明「服务可达 ≠ 视觉质量」。 |
| `POST /api/v1/engine-previews` | 只接受 `media_id` + 固定 `profile_id`（`extra="forbid"`）。202 返回统一 envelope 内的预览对象。 |
| `GET /api/v1/engine-previews/{id}` | 读取同一预览实例。 |
| `POST /api/v1/engine-previews/{id}/cancel` | 撤销发布与后续工作；需要 `X-LVW-Control: local-ui`（与既有 runtime 控制一致）。 |

预览对象字段：`id / media_id / media_sha256 / input_copy_sha256 / profile_id / model / workflow /
phase(queued|running|succeeded|failed|cancelled) / execution_state(not_started|running|terminal|unknown) /
prompt_id / shots / raw / warnings / error / cleanup_state(not_started|pending|released|unknown) /
keyframes / created_at / updated_at`。

### 固定工作流资产（新增 `lvw/backend/app/workflows/{image,video}.json`）

从只读源 `/home/administrator/.codex/skills/comfy-media-prompt-reverse/assets/{image_api,video_api}.json`
复制并固定模型与文件占位符；**运行时不依赖该个人技能绝对路径**（已核对：无 import、无路径引用）。
节点图与 root 提供的只读实际注册表 `reports/workflow-mvp-01/preflight/selected-node-schemas.json` 逐项核对：

- 图片：`LoadImage → TextGenerateV2(+CLIPLoader) → ShowText|pysssss(5)`，答案取节点 5。
- 视频：`LoadVideo → GetVideoComponents → ReaVideoBreakdown(+CLIPLoader) → ShowText 5/6/7/8 + SaveImage(9)`；
  `fps` 接 `["2",2]`（GetVideoComponents 的 fps 输出，实际注册表 output_name = images/audio/fps/bit_depth/color_space）；
  答案取节点 6（`breakdown_json`），关键帧取节点 9（`keyframes`）。
- `CLIPLoader.clip_name` 选项中确有固定 9B 文件；`type=minimax` 在注册选项内。
- 原 CLI 已知缺口已按 packet 纠正：`trust_env=False`、禁止 redirect、仅 literal loopback（127.0.0.1/::1）、
  端点与模型为服务端配置、**未调用**原 CLI 的 `api/jobs/{id}/cancel`，未使用全局 interrupt/free。

### 输入、并发、清理

- 图片：复用既有 MediaStore 受控 PNG；视频：CPU FFmpeg 生成分析副本（≤640 长边 / 8fps / ≤80 帧），
  先 probe 源片时长，>10s 拒绝且**不静默截短**；probe 副本实际帧数与 fps，超限拒绝。
  分析副本指纹 `input_copy_sha256` 与上传原件 `media_sha256` 分开记录。
- 每次运行使用独立不可猜 UUID 子目录（Comfy `input/<token>/` 与 `output/<token>/`）；
  只删除本轮 token 目录，删除前校验目录名、父目录白名单、非符号链接；共享根、原片、模型、他人产物不动。
- 单预览串行：预览准入在**第一个 await 之前**同步预留；旧 `/jobs/analyze` 在 readiness 之后再次检查预览准入；
  预览在 preflight 之后再次检查旧分析占用。runtime 控制与资源清理在预览执行期间被后端拒绝（409 RESOURCE_BUSY）。
- 提交前读 Comfy queue，忙则明确 `RESOURCE_BUSY`，不干预外部任务。
- 未知终态不删可能仍在使用的输入：`cleanup_state="unknown"`，保留本轮路径待协调，且**不放行**新的重负载
  （`admission_blocked=true`）。

### 回答校验（垃圾/回退保护）

`garbage_reason` 拒绝空回答、乱码替换字符、控制字符、重复标点、退化重复、拒答标记；
`parse_image_answer` 要求 observations/camera/positive_prompt/negative_prompt/uncertainties 齐全；
`parse_video_answer` 只白名单读取 index/start/end/description/video_prompt，拒绝 `_raw`/`_error` 占位、
缺 `video_prompt`、空 shots、顶层 errors；超出分析副本时长的镜头时间被丢弃并记录 warning；
index 与时间由本方程序检查与赋予，模型字段不决定身份。失败时原回答作为 `raw` 诊断保留。

### 同页 React UI（新增 `EnginePreview.tsx` + `enginePreview.ts`，改 `App.tsx`/`api.ts`/`types.ts`/`styles.css`）

- 原页面新增引擎选择（Ollama 现有路径 / Comfy 工作流预览）；选 Comfy 时不读取、不加载、不启动 Ollama，
  也不再自动轮询 Ollama 状态。
- 预览组件：状态/错误、镜头卡、可编辑描述与提示词、复制、TXT/JSON 下载、采纳到人工稿。
- 上传/运行/轮询绑定 epoch：换素材、取消、晚到响应都不会覆盖用户已改文字；新结果与已改文字并存时要求显式采纳；
  采纳到人工稿需在人工稿已有内容时二次确认。
- 预览执行期间既有资源按钮（启动/重置/关闭/资源清理）在 UI 禁用，后端同时拒绝并发。
- 明确标注会话级结果：刷新不恢复，请及时导出。

## 2. CPU 自检（实际命令与退出码）

工作目录 `<pack>/lvw` 与 `<pack>/lvw/frontend`；临时根 `reports/workflow-mvp-01/implementation/scratch`
（pytest 使用其默认 tmp 根，未写入共享依赖）。未调用模型、服务、浏览器、GPU、网络，未安装依赖。

| 命令 | 退出码 | 结果 | 日志 |
| --- | --- | --- | --- |
| `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py tests/test_api.py tests/test_contract.py tests/test_unified_video.py` | 0 | 58 passed in 10.91s | `backend-tests.log` |
| `npm test` | 0 | 22 pass / 0 fail | `frontend-tests.log` |
| `npm run typecheck` | 0 | 无错误 | `frontend-tests.log` |
| `npm run build` | 0 | built in 397ms（dist 已同步提交） | `frontend-tests.log` |

前端构建期间 `lvw/frontend/node_modules` 是指向主工作区已装依赖的**只读符号链接**，构建后已移除，未进入提交。

新增后端测试（`lvw/tests/test_engine_preview.py`，29 例）覆盖：status 的缺根目录/缺节点/缺模型/服务不可达；
请求只收 media_id+固定 profile；Comfy 队列忙拒绝；旧分析占用拒绝；旧分析与预览互斥（确定性并发，无 sleep）；
重叠提交只放行一个；未知提交/未知终态保留文件且不放行任何重负载路径；部分图校验（node_errors）跟踪到终态但拒绝结果；
history 无终态不算终态；成功回包缺 prompt_id 属未知；图片单镜头卡与图身份；垃圾/回退/缺字段拒绝并保留 raw；
取消撤销发布且不调用任何全局停止；视频有界副本与超长拒绝；清理只删本轮目录。

新增前端测试（`lvw/frontend/src/enginePreview.test.ts`，10 例）覆盖：固定 profile、终态判定、epoch 迟到判定、
状态文案不夸大质量、失败保留错误码与终态、晚到不覆盖已改文字、显式采纳、镜头时间与提示词回退、采纳草稿映射、
TXT/JSON 导出带来源。

## 3. 变更清单（相对 b40ef07d）

新增：
- `lvw/backend/app/engine_preview.py`
- `lvw/backend/app/workflows/image.json`、`lvw/backend/app/workflows/video.json`
- `lvw/tests/test_engine_preview.py`
- `lvw/frontend/src/EnginePreview.tsx`、`lvw/frontend/src/enginePreview.ts`、`lvw/frontend/src/enginePreview.test.ts`
- `reports/workflow-mvp-01/implementation/{README.md,backend-tests.log,frontend-tests.log,scratch/}`

修改：
- `lvw/backend/app/config.py`：仅新增可选本机 Comfy 配置（`comfy_endpoint`/`comfy_root`/`comfy_timeout_seconds`，env `LVW_COMFY_ENDPOINT`/`LVW_COMFY_ROOT`）。模型固定在代码中，不可配置。
- `lvw/backend/app/main.py`：注册 4 个预览入口 + 薄互斥接线（未重构旧 runtime/service/provider）。
- `lvw/frontend/src/{App.tsx,api.ts,types.ts,styles.css}`
- `lvw/frontend/dist/*`（重新构建产物，随源码提交）

## 4. 未决风险与留给 root 的事项

1. **未做真实运行**：本包只做源码与 CPU 自检。Qwen3.5-9B 在该工作流上的真实视觉质量、真实 prompt_id 回包、
   真实 keyframe 产出均未验证；CPU 传输模拟只证明负例与接线，不作为真实 VLM 通过证据。
2. **运行前需配置本机 Comfy 根目录**：未配置时 status 明确返回 `COMFY_ROOT_NOT_CONFIGURED`。
   Comfy 在 Windows、LVW 在 WSL 时，`C:\ComfyUI-aki-v2\ComfyUI` 与 `/mnt/c/ComfyUI-aki-v2/ComfyUI` 会解析到同一目录；
   反向在 Windows 上同样成立。
3. **Comfy 队列**：preflight 时队列有一个外部运行任务，本包不提交、不打断、不停外部任务；真实运行需在队列空闲时进行。
   `status.available` 只反映节点/模型/根目录等硬前提，队列忙单独由 `queue_busy` 表达；队列忙时提交会得到 409 RESOURCE_BUSY。
4. **未知终态会保持封锁**：这是设计选择（不谎称 GPU 已释放、不抢跑新重负载）。若真实运行出现未知终态，
   需要重启 LVW 或由人工确认后清理；UI 与 status 都会显示该原因。
5. **关键帧未进 UI**：SaveImage 的产物被记录为文件名并按本轮目录清理，页面未展示图片（避免新增文件服务面）。
6. **前端无 DOM 级测试**：仓库没有组件测试工具链，前端测试只覆盖纯逻辑模块；组件装配由类型检查与构建覆盖。
7. **图片路径会再次上传**：预览路径自行上传当前文件以取得 media_id，媒体库中会多一条媒体记录（两路指纹分开记录）。
8. **模型权重未验证**：固定模型 SHA256 为 root 提供值，本包未下载、未核对文件；`MODEL_NOT_INSTALLED` 由实际注册表判定。
9. **未提交/未推送**：仅本地提交，未推送远端；原 `lvw-v1-d0-implement` 的 WIP 未动。
