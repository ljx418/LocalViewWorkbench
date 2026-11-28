# WF preview 60s｜实现收据

基准：`8b39413f01e1e08c15be48db15a3ec9136843b5f`（UX2 collapse-01 候选）。
依据：根控的架构决定 ADR-24（主包），用户明确把 Comfy 预览的源码上限扩到 60 秒。
同一 R1 overlay，旧主线保持暂停；**产品扩展已获批准，但没有宣称真实 60 秒验收已经通过**；
旧预算、旧失败与旧账本全部保留。

本包**只做源码 + CPU**：没有启动任何服务/浏览器/端点，没有推理、没有 GPU、没有下载或安装，
没有写主树，没有大范围重构，`.claude` 与其它 WIP 原样保留。

## 改了什么

`lvw/backend/app/engine_preview.py`（仅边界常量与其相关文案）：

| 项 | 之前 | 现在 |
| --- | --- | --- |
| 预览源时长上限 | 10 秒 | **60 秒** |
| 分析副本帧数上限 | 80 | **480** |
| 上传字节上限 | 256 MiB | 256 MiB（**不变**） |
| 分析副本长边 | 640 | 640（**不变**） |
| 分析副本帧率 | 8 fps | 8 fps（**不变**，没有降低帧率） |
| 轮询/超时 | 900 秒 | 900 秒（**不变**） |

- **没有静默截短**：超过上限的源仍然被**拒绝**（`MEDIA_LIMIT_EXCEEDED`），
  分析副本覆盖源视频的**整段时间**，没有按帧数截掉尾部，也没有降低帧率。
- 运行时的**状态、profile 与 warnings 都说明了新边界**：
  status 的 `preview_bounds_note` 写明「短视频不超过 60 秒、256 MiB，分析副本 8fps、最长边 640、最多 480 帧」，
  每次视频运行的 warning 写明实际副本的 fps/长边/帧数、源上限 60 秒与「副本覆盖整段时长，没有截短」。
  两处前端提示（`App.tsx` 的引擎提示与素材提示、`EnginePreview.tsx` 的准入说明）同步改为 60 秒 / 480 帧。
- **没有**新增引擎、模型、节点或工作流；取消、归属、人工稿与折叠的统一面板**全部保持原样**；
  Ollama 的既有路径**完全未改**。
- 允许范围内没有改 schema/API 形状、迁移、后端状态机或连接助手；只动了边界常量与相关文案。

## 测试（驱动生产的准备/准入所有者，不是常量存在性）

`lvw/tests/test_engine_preview.py`：

- `test_a_source_of_sixty_seconds_keeps_its_whole_span`：
  用**本机 FFmpeg 生成的非私有 60 秒 CPU 夹具**走真实的公开入口（上传 → 预览 → 生产准备），
  在生产所有者 `_require_proven_copy` 处取到它**自己核验过**的分析副本事实：
  fps ≤ 8、长边 ≤ 640、帧数 = 480（上限之内）、**时长覆盖整段 60 秒**（没有 t/帧截短）；
  源文件的 sha256 **前后不变**；本轮的临时文件在终态后被清理干净（input/output 目录为空）。
- `test_a_source_one_over_sixty_seconds_is_refused_without_a_copy_or_a_submit`：
  最小的可表示的超过 60 秒的源（60.04 秒）被**拒绝**，**没有写出分析副本、没有向引擎提交**。
  （上传与预览现在共用同一个 60 秒边界，因此拒绝发生在进来的路上；测试对两种归属都成立，
  断言的是「无副本、无提交」。）
- `test_the_analysis_frame_bound_is_four_hundred_and_eighty`：
  生产所有者接受 480 帧、拒绝 481 帧（在提交之前）。
- 既有的 `test_the_analysis_copy_bound_is_not_widened` 随新上限更新为 481 帧；
  既有 `test_video_longer_than_the_bound_is_refused_without_truncation` 断言的仍是「超限被拒、不截短」。

**这个 CPU 夹具只证明预处理，不证明模型的动作理解，也不证明真实 60 秒路径的性能。**

## CPU 自检（原始输出见同目录）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py -k 'sixty or frame_bound or longer_than'` | 0 | 4 passed（定向新负例） |
| `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py tests/test_api.py tests/test_contract.py tests/test_unified_video.py` | 0 | 102 passed |
| `npm test` | 0 | 58 pass / 0 fail |
| `npm run typecheck` | 0 | 无错误 |
| `npm run build` | 0 | built，dist 随源码提交 |

每命令 ≤240s，累计自检 < 60s；隔离 tmp 根；前端 `node_modules` 为只读符号链接，构建后已移除，未进入提交。
没有重跑无关矩阵、GPU 矩阵或浏览器。

## 变更文件与候选

- `lvw/backend/app/engine_preview.py`（边界常量 + 两处文案）
- `lvw/tests/test_engine_preview.py`（新负例 + 既有上限用例随新边界更新）
- `lvw/frontend/src/App.tsx`、`lvw/frontend/src/EnginePreview.tsx`（**仅提示文字**）
- `lvw/frontend/dist/*`（构建产物）
- 本收据与两份原始日志

候选提交：本包的单次提交（SHA 见提交记录）。

## 继承的模型/时间/资源边界

- 模型：仍是固定的完整 9B 文件与既有固定图；**没有**换模型、换图或换工作流。
- 时间：轮询/执行超时仍是 900 秒；新的 60 秒是**源视频上限**，不是执行超时。
- 资源：显存驻留仍是「未知／按需加载」的诚实表述；共享 Comfy 仍不由本项目拥有；
  取消、准入锁、清理与作用域清理的既有保护全部未改。

## 剩余的真实核对（归 root）

1. 在父授权下封存本候选后，做**一次**有界的真实 60 秒路径（真实模型动作理解、真实 prompt_id、
   真实 DOM 与真实共享路径的清理）；**本包没有也不会宣称**真实 60 秒已经验收。
2. 随后做**一次**集中的隔离复核。
3. Comfy 队列的外部占用与真实模型槽位仍由 root 的母授权与有限 child 约束；
   本包未触碰外部任务、未打断任何任务。

## 实际工具时钟

- 派发：上一个 worker_done 收据 `2026-11-28T07:31:16Z` 之后；本包首个工具时钟读数 `2026-11-28T08:19:31Z`，
  收尾读数 `2026-11-28T08:23:52Z` 之后 → 实测活跃窗口约 **11 分钟**（含 60 秒夹具的 CPU 编码与自检）。

状态：**READY_FOR_REVIEW**（实现者不自签 Stage PASS；真实 60 秒路径与最终门禁由 root 处置）。
