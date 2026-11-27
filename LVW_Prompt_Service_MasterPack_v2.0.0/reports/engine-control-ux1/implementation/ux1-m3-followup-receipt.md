# UX1-M3｜已接受状态必须推进已确认连接元组（收尾收据）

基准：`b00c542a07df32f8e73b0a33f2ebf26109fcd7b1`（UX1 集中纠偏候选）。
背景：root 的实际元数据 API/DOM 运行 `live-03` 通过九项检查（含初始 null 根拒绝、禁用 Run、
实际 apply/check/disconnect/reconnect、畸形端口 422、切换引擎后隐藏组件身份保留、人工稿保护），
root 另独立跑了 11 项定向公开入口 CPU 测试（退出 0）；`live-02` 是 root 的断言文本不匹配，单独保留
（零模型，15 秒后清理）。本次只关闭 M3 中**尚未完成的那一段**：**已接受的状态没有推进已确认连接元组**。

## 复现与根因

`live-03` 的复现序列（原始记录在主树 `reports/engine-control-ux1/live-03/`）：

1. 页面显式 Apply 根 + `8188`。
2. 另一个标签（root 的 HTTP 客户端）对同一登记根应用 `18999`（未使用的 loopback 测试端口）。
3. 原页面点「检查」：**正确**显示 OFFLINE，且 revision 更新。
4. 原页面点「重新连接」：服务端被改回 `8188`。
   根控判定：`CONFIRMED_TUPLE_DID_NOT_FOLLOW_ACCEPTED_STATUS`。

根因在 `App.tsx`：`rememberCurrent` 只在**初始 locations** 与**连接 POST** 两处被调用；
`applyStatus` 虽然接受了更新的状态（展示围栏已修好），却**不更新** `confirmed` / `confirmedRevision`。
于是第 3 步读到的已是 revision 更高的真实连接元组，第 4 步的「重新连接」仍用旧的已确认元组
（根 + 8188），把服务端改了回去 —— 正是 correction-02 第 3 条「已接受的状态与连接回答必须推进同一个
连贯的已确认元组/版本」未闭合的部分。

## 修正

把「展示状态」与「已确认连接元组」合并为**同一个决定**，由一个纯函数一次算出：

- `enginePreview.ts` 新增 `ConnectionDecision { status, confirmed, revision }` 与
  `acceptConnection(current, status, tuple)`：
  - 候选元组 = **已接受状态里的 `connection`** 与 **动作回答里的 `current`**；
  - 候选的 revision **≥ 当前最高 revision** 时才被采纳 → 元组**只前进**；
  - 展示状态同样只在 revision 不旧于当前最高值时前进（原有的围栏语义保留）。
- `App.tsx`：所有来源统一走 `applyConnectionState(status, tuple)`：
  - 初始 locations → `applyConnectionState(null, value.current)`；
  - 状态轮询/检查 → `applyStatus(next)` → `applyConnectionState(next, null)`；
  - 连接动作回答 → `applyConnectionState(result.status, result.current)`（**状态与 current 一起进**，
    因此动作回答与状态的竞态无法把元组退到最高 revision 之后）。
  - `confirmed` 与 `locations.current` 由这一处决定同步更新；**表单值不会静默覆盖该元组**，
    只有显式的「应用路径与连接」才使用表单值；未保存的表单保持原样。

「重新连接」与「断开本项目连接」继续使用**已确认元组**；现在该元组就是**最高已接受 revision** 的那一个，
所以另一个标签页改过的端点不会被改回去；没有已确认的根时两者仍拒绝并提示先应用。

## 回归

新增前端状态转移回归「the confirmed tuple follows the newest accepted status and never regresses」：
显式应用（revision 2 / 8188）→ 读到更新的已接受状态（revision 3 / 18999）→ **随后到达的旧动作回答
（revision 2 / 8188）**：断言**已确认元组仍是 18999**、最高 revision 仍是 3，且初始 locations 的旧回答
同样不改变它。断言的是**重新连接实际会用的元组**，不只是展示状态。
既有围栏回归改用同一函数并保留。

## CPU 自检（原始输出见同目录）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `npm test` | 0 | 37 pass / 0 fail（`ux1-m3-followup-frontend-tests.log`） |
| `npm run typecheck` | 0 | 无错误 |
| `npm run build` | 0 | built（dist 随源码更新） |
| `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py tests/test_api.py`（未改后端，确认未回归） | 0 | 81 passed |

每命令 ≤240s，累计自检 < 60s；隔离 tmp 根；前端 `node_modules` 为只读符号链接，构建后已移除，未进入提交。
本包只改前端状态来源与纯函数，**未启动任何服务/浏览器/模型/GPU，未访问真实端点，未下载或安装任何东西**。

## 残余风险

1. **没有真实 DOM 证据**：本次修的是页面内部状态的推进关系，组件级时序仍无 DOM 测试
   （仓库无组件测试工具链，本包也未安装）；root 计划的受影响 DOM 配置序列复跑是最终确认。
2. **跨标签页仍以服务端为准**：页面读到的高 revision 状态为准；另一个标签页在本页未轮询到的窗口内
   的改动，只有在下一次读状态后才被采纳——这是轮询的固有性质，不是本包的回归。
3. 本包**没有**引入新平台、新目录或新门槛；`live-02` 的断言文本不匹配按 root 的独立记录保留。

## 实际工具时钟

- 派发：上一个 worker_done 收据 `2026-11-27T14:55:49Z` 之后；本包首个工具时钟读数 `2026-11-27T15:00:04Z`，
  收尾读数 `2026-11-27T15:01:12Z` → 实测活跃窗口约 **1 分 8 秒**。

状态：**READY_FOR_REVIEW**（实现者不自签体验 PASS；root 随后只跑受影响的 DOM 配置序列，并由同一审查者
一次性关闭全部原始 finding）。
