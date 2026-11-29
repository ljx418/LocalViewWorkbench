# WF-PROMPT-01｜可见主体、空镜与事件 · 最小提示词优化包（实现收据）

基准：`14a9c06496e4e0102345e4a22df5b217dc1895cb`；本包候选提交 `e25d7b9fcc791505468bc530d9c312125e03cd8a`
（分支 `ljx418/lvw-wf-mvp-01`，工作区 `lvw-wf-mvp-01`）。
用户 2026-11-29 批准的是**提示词**追加要求；本包**没有**重置旧失败、**没有**动模型预算、
**没有**开工完整 V1，**没有**声明任何优化效果已被验证。

本包只做三件事：**把新版提示词放进固定视频图**、**让插件能接住这两个提示词（离线补丁）**、
**在插件还不支持时于提交前拒绝**。**没有**启动服务/浏览器/模型/GPU/网络/下载/安装，
**没有**写已安装的插件，**没有**改 UI/App/runtime/provider/图片图/其它模型提示词/SQL/治理文件，
**没有**改写旧失败、旧报告或人工稿。

## 1. 交付内容

### 1.1 固定视频图（`lvw/backend/app/workflows/video.json`，node 4 = ReaVideoBreakdown）

新增两个输入，**其余参数一个没动**（`reports/wf-prompt-01/implementation/graph-hash.log`）：

| 输入 | 内容 |
| --- | --- |
| `system_prompt` | 1520 字符，7 条可见主体 / 空镜 / 可见事件 / 剧情边界 / 运镜与声音 / video_prompt / JSON 合同政策 |
| `user_prompt_template` | 203 字符，只有 `{duration:.2f}` `{camera}` `{pan:.0f}` `{zoom:+.1f}` 四个占位符 |

- 图 sha256：`a58c2aade34feb28e94761ef48a9db18d2a6ff8043c6f65edcde8018a3cad727` → **`9b723717ab7e7b8b735399ebf0b4605d05a0dc2db89138b35d46775d8a4ea66e`**（图自身 hash 绑定新文本）。
- **单一权威**：系统提示词只存在于该图的 node 4 inputs，代码里没有第二份副本。
- `frames_per_shot=3`、`max_side=512`、`max_length=2048`、`temperature=0.2`、`seed=1001`、`language=zh`
  全部保持原值；模型文件、8fps 分析副本、60s/256MiB 边界不变。
- 用户模板**不含** `Measured global camera` 字样，改为「确切来源未核实，不是物理相机测量」。

系统提示词要点（与包要求逐条对应）：主体可为空镜/动物/物体/建筑/环境/画面整体；空镜要写空间层次、
前中后景、光线、色彩、构图且**不补人物**；人物只在可见时写外观/服装/姿态/朝向/位置/遮挡，
身体暴露**客观非露骨**、不猜身份年龄心理；可见事件按**起始状态→观察到的变化→结束状态**写，
没有可确认动作就说明没有，不能由两张静帧编出连续过程；「情节」只指画面直接支持的事件与顺序，
单镜头不声称全片剧情或跨镜头连续性；主体运动与视角变化分开，
global image motion 是**未经独立核实**的估计、不能单独证明推拉摇移；无音频不推断声音/对白/歌曲，
画面文字只当内容；video_prompt 单段、不加新事实、无标题时间戳；**严格 JSON**，无 markdown/思考文字，
`made_of` 保留原类别、证据不足写 `unknown`、不因「梦幻/平滑」直接判 AI，
`shot_size` 用原枚举、视角不是唯一互斥事实，缺信息就写未知而不是编满；输出用中文、键名与枚举值不变。

### 1.2 上游插件补丁（`integrations/comfy/rea-video-prompt-v1/`，**仓库内**，不碰已安装插件）

| 文件 | 作用 |
| --- | --- |
| `rea-video-prompt-v1.patch` | unified diff，**由工具重算**（不是手写），135 行 |
| `apply_prompt_patch.py` | 离线应用工具：默认干跑、显式 `--apply` 才写、先备份、打印新旧 hash、幂等、拒绝未知版本/符号链接 |
| `README.md` | 绑定版本、用法、边界、部署与生效限制 |

绑定的上游版本（只读核对，未修改）：

| 文件 | 原始 sha256 | 打补丁后 sha256 |
| --- | --- | --- |
| `nodes.py` | `f63240a920237bcb6a6642a9b2c6a6f65e096717340aa9edb6303a9f09060630` | `1d30e6cb880c4fade7d3599d37690c344f273b71e790b07167e5cd7cca94f4e8` |
| `rea_clip/vlm.py` | `5d8c08b8e6852b805a2677be4d823ab4a411b8ef190ab44596374885bdabe72c` | `488dd07c0d0bc254704336b14b8d387533e5335c1bc82b1ba500e4935bdc865b` |

补丁做的事：`ReaVideoBreakdown` 增加两个**可选 STRING** 输入（默认空 = 原行为），
`analyze` 透传给 `read_shot`；`read_shot` **只在非空合法字符串时**覆盖原 system/user 模板，
空值时原模板**逐字节不变**。模板渲染只认四个占位符，**没有** `eval`/`exec`/导入/路径；
不认识或畸形的占位符被**拒绝**，退回内置模板并在记录里写 `_prompt_note`，不静默变形。
`nodes_v3.py`/`shots.py`/`report.py`/`__init__.py` **不改**。

**工具不安装、不启动、不重启服务。** 上游文件是 CRLF，diff 以换行归一后的内容为准，
写回时保留 CRLF；`--verify-patch` 逐字节比较存储的补丁与重算结果。

### 1.3 能力检测（`lvw/backend/app/engine_preview.py`，**最小改动**）

- 新增 `prompt_input_support(info)`：从**实际** `object_info` 里读 `ReaVideoBreakdown` 的
  `input.optional`，确认 `system_prompt` / `user_prompt_template` 的类型是 `STRING`。
- `_preflight(VIDEO)`：能力不足 → 提交前抛 `PROMPT_INPUT_UNSUPPORTED`（503），
  消息说明「插件没有提示词输入，需要先安装补丁并重载 ComfyUI；本轮不提交，以免静默使用旧提示词」。
- `status()` 增加 `prompt_input_state` / `prompt_input_missing`（服务不可达时为 `unknown`）。
- **只影响视频路径**；图片图不用这个节点，图片路径完全不变。
- 未新增输出合同、未改 `strictJob`、未改旧 batch、未改既有错误/状态 DTO 形状（只加了两个键）。

## 2. 最小行为验收 P01–P05

| 编号 | 验收点 | 落在哪个用例 | 结果 |
| --- | --- | --- | --- |
| P01 | 生产视频图确实含新版提示词；能力不足在 submit 前拒绝；图片不受影响 | `test_video_prompt_inputs.py::test_the_production_video_graph_carries_the_two_prompts`、`::test_the_submitted_video_graph_carries_the_prompts`（**检查真正提交出去的图**，不是常量）、`::test_a_plugin_without_the_prompt_inputs_is_refused_before_the_submission`（断言 `submit` 从未发生）、`::test_the_image_path_is_not_affected_by_the_missing_prompt_inputs` | 通过 |
| P02 | 对精确上游副本应用补丁；生产 `read_shot` → `FakeClip.tokenize` **真实捕获**新版 system/user；原视频帧/图像回退/生成参数/顺序/默认无 override 保持；不加载模型 | `test_prompt_patch_tool.py::test_the_production_read_shot_sends_the_new_prompts_to_tokenize`、`::test_the_default_behaviour_without_an_override_is_unchanged`（与**未打补丁**的原模块逐字节比对）、`::test_the_still_image_fallback_is_kept`、`::test_the_node_passes_the_prompts_into_the_production_read_shot`（node→read_shot→tokenize 全链） | 通过 |
| P03 | 空镜/物体/人物/可见事件/未知/稀疏覆盖/非露骨/非物理运镜都在**送入 tokenize 的实际提示词**里 | `::test_the_policy_of_the_production_graph_reaches_the_text_encoder`（在 tokenize 捕获到的字符串上断言）+ `::test_the_prompts_of_the_production_graph_carry_the_policy` | 通过（**输入政策核对，不是模型语义准确率测试**） |
| P04 | 补丁干跑不写；正确 apply/备份/hash/幂等/拒绝未知源或链接；只在临时副本 | `::test_the_dry_run_writes_nothing`、`::test_the_apply_writes_the_two_files_and_keeps_a_backup`、`::test_the_apply_is_idempotent`、`::test_an_unknown_version_is_refused`、`::test_a_symbolic_link_is_refused`、`::test_the_stored_patch_is_the_recomputed_one`、`::test_the_installed_plugin_is_not_touched_by_this_package` | 通过 |
| P05 | 适用 engine-preview 定向回归、图 hash/参数对照；保真/原报告/人工稿/旧图片及 Ollama 不退化 | 定向 110 passed；全量 634 passed / 1 failed（该 1 条为**基准既有**失败）；`graph-hash.log` 逐参数对照 | 通过 |

## 3. CPU 自检（原始输出在同目录）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=lvw/backend:lvw python3 -B -m pytest lvw/tests/test_engine_preview.py lvw/tests/test_video_prompt_inputs.py lvw/tests/test_prompt_patch_tool.py --tb=line` | **0** | 110 passed（`targeted-tests.log`） |
| `PYTHONPATH=lvw/backend:lvw python3 -B -m pytest lvw/tests/ --tb=line` | **1** | 634 passed / 1 failed / 1 warning（`full-backend-tests.log`） |
| `python3 integrations/comfy/rea-video-prompt-v1/apply_prompt_patch.py --plugin-dir <已安装插件>` | **0** | 干跑，只打印清单，**未写任何文件**（`patch-dry-run.log`） |
| `python3 integrations/comfy/rea-video-prompt-v1/apply_prompt_patch.py --plugin-dir <已安装插件> --verify-patch integrations/comfy/rea-video-prompt-v1/rea-video-prompt-v1.patch` | **0** | 存储的补丁 == 重算的补丁（`patch-verify.log`） |
| `sha256sum <已安装插件>/nodes.py <已安装插件>/rea_clip/vlm.py` | 0 | 仍是**原始** sha256，插件目录下**没有**备份目录 → 已安装插件未被改动 |

全量套件里唯一的失败是 `lvw/tests/test_acceptance_recipe.py::test_actual_owned_recipe_load_from_project_root_case_aliases`：
它需要仓库外的运行期夹具目录 `/home/administrator/orca/workspaces/LocalViewWorkbench/.lvw-runtime/...`，
本工作区没有，**在基准 HEAD 上同样失败**（已把三个改动文件临时还原到 HEAD 原地复跑确认）。
本包**没有**改写这条失败。

**关于候选绑定的一个真实观察（需要 root 处理）**：改动 `lvw/backend/app/engine_preview.py` 之后、
提交之前，`lvw/tests/test_cleanup_review07.py` 有 29 条用例报
`CANDIDATE_WORKTREE_MISMATCH:lvw/backend/app/engine_preview.py`——那是候选成员校验发现工作区字节
与**上一个已封存候选**不一致，正是「改了这个文件就必须重新封存候选」的信号，**不是产品退化**。
提交本包候选（`e25d7b9f`）后这 29 条全部恢复通过。root 需要按绑定范围封存新候选。

未做：前端未改一个字节，因此没有跑前端构建/测试（不声称前端已回归验证，只声明「未触碰」）。

## 4. 已知限制与未关闭

1. **不主张优化效果已验证。** 本包**没有**新推理、**没有** A/B、**没有**准确率对比，
   **没有**任何模型语义准确率结论。P03 只是**输入政策核对**：证明送进模型的提示词里有那些要求。
2. **新能力在 ComfyUI 重载前不可用。** 补丁应用后，已经运行的 ComfyUI 进程不会自动获得新输入
   （节点输入表是加载时登记的）。本包**不安装、不启动、不重启**；在重载之前，
   工作台会在提交前拒绝视频预览并说明原因，**不会**静默忽略新提示词后宣称生效。
3. **视频路径现在依赖打过补丁的插件。** 未打补丁的插件下视频预览被显式拒绝（503）；
   图片路径不受影响。旧图片、旧报告、人工稿、Ollama 路径不受影响（全量回归已覆盖）。
4. **键数的口径差异（如实记录）**：包要求写「维持原 10 键」并列出
   `description, made_of, made_of_reason, shot_size, camera_move, subject_motion, lighting, style, video_prompt`，
   而**上游原合同就是这 9 个键**（逐字核对 `SYSTEM_ZH`/`SYSTEM_EN`）。本包按**列出的名字**实现，
   与上游逐键一致，**没有**增删任何键，也没有在提示词里写「10 键」这种与事实不符的说法。
5. **补丁绑死上游版本。** 上游再变则工具拒绝而不是硬套；补丁只改这两个文件。
6. **`.patch` 是换行归一后的 diff。** 上游是 CRLF，工具写回时保留 CRLF；用 `patch`/`git apply`
   直接套用这份 diff 前需要同样归一，**权威路径是工具**（`--apply`）。
7. 本包**没有**新增剧情引擎、时间轴、数据库或输出合同；description/video_prompt 与五个视觉字段的
   既有解析、保护与人工稿路径**未改**。

## 5. 变更清单

- 生产图：`lvw/backend/app/workflows/video.json`（+2 个输入）
- 能力检测：`lvw/backend/app/engine_preview.py`（+`VIDEO_PROMPT_INPUTS`/`PROMPT_INPUT_UNSUPPORTED`/
  `prompt_input_support()`、`_preflight` 的视频分支、`status()` 两个键）
- 上游补丁包（新增）：`integrations/comfy/rea-video-prompt-v1/{apply_prompt_patch.py,rea-video-prompt-v1.patch,README.md}`
- 测试（新增）：`lvw/tests/test_video_prompt_inputs.py`、`lvw/tests/test_prompt_patch_tool.py`
- 测试（改）：`lvw/tests/test_engine_preview.py`（`object_info()` 夹具改为**已打补丁**的插件形态，
  并新增一条「没有这两个输入」的夹具；原有断言未删）
- 收据与日志（本目录）：`receipt.md`、`targeted-tests.log`、`full-backend-tests.log`、
  `patch-dry-run.log`、`patch-verify.log`、`graph-hash.log`

## 6. 实际工具时钟

- 派发后首个工具读数约 `2026-11-29 08:47`（UTC+8），候选提交 `09:24`，收尾约 `09:38`
  → 实测活跃窗口约 **50 分钟**（实现 + 自检 + 收据）。
  包的调度目标是「优先 30 活跃分钟」，本次超出，属调度估计偏差，不是预算变更；
  母授权累计额度未被动用，也没有新增模型运行。

状态：**READY_FOR_REVIEW**。实现者**不签** Stage PASS、**不签**人工验收、
**不签**「提示词优化已生效」；部署与封存候选由 root 按绑定范围决定。
