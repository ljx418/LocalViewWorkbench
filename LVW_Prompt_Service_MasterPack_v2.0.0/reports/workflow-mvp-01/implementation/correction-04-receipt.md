# WF-MVP-01｜CPU 纠偏04 收据（仅剩两条已复现路径）

基准：`21616584d79b6a10f68550efa914d4e6464d8a42`；依据：主树 `reports/workflow-mvp-01/independent-review/correction03-source-review.md`
（组 1/7/8 与成功 warnings 已关闭，本轮**不重构**这些已关闭功能）。
本包 **GPU/模型/端点/网络/服务/浏览器/下载全部 0**：未运行根控 headless 脚本，未访问 Comfy/Ollama 端点，未读队列，未启动任何服务或浏览器，未下载。

## 实际时长（工具时钟）

- 派发：上一个 worker_done 收据时刻 `2026-11-27T09:10:31Z` 之后。
- 本包首个工具时钟读数：`2026-11-27T09:15:45Z`（读 review 与确认基准）。
- 本包收尾工具时钟读数：`2026-11-27T09:17:08Z`（前端自检与构建之后）。
- 因此实测活跃窗口 = **83 秒**（首个读数 → 末个读数），派发到收尾的墙钟 **≤ 约 6.6 分钟**（09:10:31Z → 09:17:08Z）。
  目标 15 分钟、硬限 25 分钟均未接近。

> 同时更正：纠偏03 收据中写的「约 45–50 分钟」是**没有工具时钟支撑的估计**，与本包实测到的同一时钟不一致（同一台机器上该窗口远小于一分钟量级的工具调用合计）。
> 该错误已在 `correction-03-receipt.md` 中就地更正为工具时钟口径。后续时长一律以 `date -u` 读数为准。

## 两处修正

### 1. 创建 POST 已发出、ID 未返回时取消（独审组 2）

| 问题 | 本次修正 |
| --- | --- |
| `run()` 先 `await cancelEnginePreview(started.id)`，之后才触发第一次 GET；取消回执迟迟未到时，即使该 ID 的实际执行已结束，组件停在 `accepted`，Run 与引擎选择继续锁定，无法从状态轮询恢复 | **拿到 ID 后立即独立启动 GET 跟踪**（`setResumeTick` 先执行），**取消命令并行另发**（`void sendCancelCommand(...)`，fire-and-track，不阻塞读循环）；取消命令回包**只更新提示文字**，绝不写入物理状态（tracked/displayed 均不动），因此不会倒退物理状态 |
| 取消请求没有单独的浏览器截止时间，回执挂起会拖住流程 | 取消命令自带 **15 秒独立截止时间**（`AbortController` + `CANCEL_COMMAND_TIMEOUT_MS`），超限只影响该命令，不影响 GET 跟踪 |
| 创建回包丢失且用户已取消时，catch 直接归 idle 并显示「本次请求已取消」 | 新增 `classifyCreateOutcome(stage, explicitAnswer)`：**上传阶段**未离开 → idle；**服务明确回包** → idle 并展示错误；**回包丢失** → `submitting_unknown`，文案为「创建回包未收到，远端可能仍在处理；结果未知，请等待服务状态确认后再重跑」，沿服务准入核对，**不归 idle、不谎称已取消** |
| 异步分支归属 | 所有异步分支捕获发起时的 epoch（`const current = ++epoch.current` / `const current = epoch.current`），命令回调再次校验 `isStaleResponse(current, epoch.current)`；**不做全局 interrupt，不假装终止** |

### 2. 视频无 SaveImage 回执时 output/token 悬空链接（独审组 3）

独审复现命令（旧源码）：`token_link=True output=absent cleanup=released` —— 只校验了 `output_root`，随后用 `owned.is_dir()` 为 false 推断「已核实不存在」，于是标记 `absent`、跳过该 token 并写 `released`。

本次修正：无回执分支现在**核验到 token 本身**——`link_free_chain(owned, output_root)` 逐段检查 token 与其父目录（链接、junction 等替身一律拒绝），
再区分「确实不存在（`exists()` 为假且不是链接）」与「链接 / 不可读 / 无法证明」：后者一律 `unconfirmed`，不再是 `absent`。
清理阶段只在 `output_state == "verified"` 时处理输出目录，因此 `unconfirmed` 的 token **保持原样不动**，终态为 `cleanup_state="unknown"`（fail closed），无递归删除。

同一复现命令（**新源码**，本包内执行）：

```text
token_link=True output=unconfirmed cleanup=unknown
```

## CPU 自检（原始输出见同目录日志）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py -k 'dangling_token_link'` | 0 | 新增负例通过 |
| `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py tests/test_api.py`（受影响套件） | 0 | 63 passed |
| `npm test` | 0 | 31 pass / 0 fail |
| `npm run typecheck` | 0 | 无错误 |
| `npm run build` | 0 | built（dist 已随源码更新） |

按本包要求只跑新增负例与必要受影响套件，未重跑完整无关回归。首次失败均已保留在前几轮日志中，本包无失败。
每命令 ≤240s，累计自检 < 60s；隔离 tmp 根；前端 `node_modules` 为只读符号链接，构建后已移除，未进入提交。

## 未关闭与残余风险

1. **浏览器行为仍待根控验证**：本包未运行 headless 场景（需一次性子收据）。新增的时序（「创建取消回执挂起但 GET 可推进」）与既有四项 DOM 负例请由根控在 0 模型成本下复跑确认；本包只提供源码与纯函数断言。
2. **前端仍无 DOM 级组件测试**：仓库无组件测试工具链，本包也未安装 DOM 依赖。
3. **Windows 启动器未执行**：本机无 cmd.exe；`:probe_config` 逻辑本轮未改动。
4. **未知终局或归属无法证明时保持封锁**：不谎称释放；本轮的悬空链接正属于此类，终态为 `unknown`。
5. **Comfy 外部任务不得打断**：本包未触碰；真实模型尝试槽位仍未使用。

状态：**READY_FOR_REVIEW**（实现者不自签 PASS）。建议根控在 0 模型成本下复跑既有四项 DOM 与新增时序后，再在同一独审上下文复核这两处。
