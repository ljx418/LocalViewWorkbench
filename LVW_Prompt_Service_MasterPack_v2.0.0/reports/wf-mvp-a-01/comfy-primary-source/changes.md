# CHANGE-COMFY-PRIMARY-01 · 前端路线最小实现（变更清单）

基线 `82f262e69c69284fc2f0ad2de60f0b498be9f200`，实现 owner：原 Claude 工作区（lvw-wf-mvp-01）。
只做 CPU 源码与自检：没有启动 API/浏览器/Comfy/Ollama/GPU，没有下载，没有模型调用。

## 行为合同 → 实现

| 合同 | 实现 | 文件 |
|---|---|---|
| 初始、元数据失败、服务推荐Ollama、旧选择恢复都选Comfy | `resolveEngine` 对任何输入都返回 `PRIMARY_ENGINE`；读取失败的兜底改为 `selectEngine(PRIMARY_ENGINE)`；迟到的推荐走 `releaseDeferredEngine`，也选 Comfy | `enginePreview.ts`, `App.tsx` |
| 不静默降级到Ollama，不触发Ollama探测/启动 | 只有 `engine === "ollama"` 时才渲染旧面板与触发旧探测；页面不再把 engine 设为 ollama；未解析的等待状态也算 Comfy（`engineUsesOllama = engine === DEFERRED_ENGINE`） | `App.tsx` |
| 同一控制面板保留、Ollama选项disabled并写明 | 同一个 `environment-select` 保留两个选项；Ollama 选项 `disabled` 且文案 `Ollama（V3兼容规划，当前暂停）` | `App.tsx` |
| 禁选要有可见反馈 | `chooseEngine("ollama")` 被拒绝并显示 `Ollama V3兼容规划，当前暂停；本页当前使用 ComfyUI。`，不是静默无反应 | `App.tsx` |
| 切换锁/清理不确定的现有保护仍成立 | `engineSwitchLockReason`/`configLockReason` 与 select 的 disabled 逻辑未改，其既有测试保留 | `enginePreview.ts`, `enginePreview.test.ts` |
| 不删除旧Ollama功能代码或历史测试 | 旧 provider 代码与旧测试全部保留；旧 provider 行为测试改由**测试驱动里的 seam** 驱动，seam 只在测试文件内 | `App.tsx`, `appOrdering.test.ts` |
| 人工稿不被修改 | 新增页面测试证明：被拒绝的切换与切回都不动人工稿 | `appOrdering.test.ts` |

## 改动文件

- `lvw/frontend/src/enginePreview.ts`：新增 `PRIMARY_ENGINE`、`DEFERRED_ENGINE`、`DEFERRED_ENGINE_NOTE`；`resolveEngine` 改为只返回主路线。
- `lvw/frontend/src/App.tsx`：四处解析路径、禁选拒绝、选项 disabled 与文案、等待态按主路线呈现。
- `lvw/frontend/src/enginePreview.test.ts`：当前页面默认政策的预期（首屏/推荐/旧选择 → Comfy）。
- `lvw/frontend/src/appOrdering.test.ts`：测试 seam（保留旧 provider 行为覆盖）+ 5 个新页面测试。
- `lvw/frontend/dist/index.html`、`dist/assets/index-djYxi-b4.js`：重新构建的产物（旧 `index-7dE76Sjo.js` 删除）；项目既有前端提交惯例是把构建产物与源码一起提交（见 `8b39413f`）。
- `reports/wf-mvp-a-01/comfy-primary-source/`：本收据、变更清单、三份原始 CPU 检查日志。

## 真实 CPU 检查（退出码原样）

| 命令 | 退出码 | 结果 |
|---|---|---|
| `npm test` | 0 | 82 tests / 82 pass / 0 fail（`cpu-check-test.log`） |
| `npm run typecheck` | 0 | 无诊断（`cpu-check-typecheck.log`） |
| `npm run build` | 0 | 21 modules，`index-djYxi-b4.js`（`cpu-check-build.log`） |

## 未做与未决

- 未改后端 provider/API/Schema/固定图/提示词/资源 owner/旧门禁与失败历史；后端仍会推荐引擎，本包只在页面侧忽略该推荐。若后端也要去掉推荐，属后端改动，报告而不实施。
- 未激活旧 R1 持久化，未执行 WF-MVP-A-01，未涉及视频提示词质量与模型验收。
- ADR-25 要求的"provider 专属义务逐项保留/等价替代/V3 延期"映射尚未冻结；本包未改任何固定 manifest 或用例分母。

状态：**READY_FOR_REVIEW**（实现者不签 Stage PASS，人工体验与发布签署仍由用户完成）。
