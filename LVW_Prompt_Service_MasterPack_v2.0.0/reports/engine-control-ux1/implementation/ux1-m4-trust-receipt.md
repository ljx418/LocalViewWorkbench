# UX1-M4｜就绪、预检与实际准备共用同一个所有者信任判据（收据）

基准：`5e6efab3fc52e9c06f0a919c5346b56003c786a1`（UX1-M3 收尾候选）。
依据：主树 `reports/engine-control-ux1/independent-review-02/{review.md,review.json}`（Fatal 0 / Major 1 / Minor 0，NO-GO；
M1、M2、M3、m1 已 CLOSED，**只有原 M4 仍 OPEN**）。已关闭的前端语义**未改动、未重测**。
本包**只改后端**：`lvw/backend/app/engine_preview.py` 与其直接测试；**没有前端编辑或重建**
（`live-04` 的前端证据按字节同一性复用，不重新绑定到新提交）。
**没有服务、浏览器、真实端点、GPU、模型、下载或安装**；没有跑完整 GPU 或浏览器矩阵。

## 根因（三条生产路径用了不同的信任判据）

| 路径 | 原判据 | 问题 |
| --- | --- | --- |
| `status()` 的就绪快照 | 只看 `base.is_dir()` 与 `input.is_dir()`（自身） | 祖先是链接时仍判 `path_state=configured`、`effective_readiness.image=true` |
| `_preflight()`（公开入口） | `roots()` + `input.is_symlink()` | 同样的弱点，而且在拒绝之前**已经**发过一次 Comfy 传输 |
| `_prepare_input()`（实际写所有者） | `trusted_roots()`（配置 base + 现存祖先 + 两个根都不得是链接） | 唯一正确的判据，但只有这一条路径在用 |

结果：登记在**链接祖先**下的根被宣称为就绪、Run 可用、创建返回 202，却只在提交前才失败
（`COMFY_ROOT_UNAVAILABLE`）——这正是冻结的「真实就绪」义务，不是新功能。

## 修正：一个所有者信任契约，三处共用

- 新增两个薄助手，**不做第二份弱化清单**：
  - `_trusted_input()` → 复用 `trusted_roots()`（所有者判据：配置的 base、其现存祖先、input/output 根
    都必须是真实目录且**不得是链接**），并要求 input 目录确实是目录；
  - `_input_root_problem()` → 稳定的错误分类：**未选择根** → `COMFY_ROOT_NOT_CONFIGURED`；
    **已选择但不可信/不可用** → `COMFY_ROOT_UNAVAILABLE`。
- 三条生产路径现在共用它：
  1. `status()` 的就绪快照：`path_ready` 改为 `_trusted_input() is not None`；
  2. `_preflight()`：在**任何 Comfy 传输之前**用 `_input_root_problem()` 拒绝；
  3. `_prepare_input()`：本来就是所有者判据，未改。
- 保留：稳定的 absent-root 与 untrusted/unavailable 错误区分、旧的状态竞态快照（连接/根/client 一次快照）、
  无预留泄漏、执行期复核；**不先 resolve 再判断**，链接身份不被抹掉；
  所有者自己稍后创建的目录（本轮 token 目录）仍按原样创建，不要求任何新的安装布局。

源码调用点核对（同一所有者规则）：`_trusted_input`(879)、`_input_root_problem`(888)、status 快照(1019)、
公开预检(1175)、实际准备(1419)、清理路径(1560/1677/1694/1716) 全部经由 `trusted_roots()`。

## 回归（公开入口 + 传输 double）

- `test_a_registered_root_under_a_linked_ancestor_is_refused_before_any_request`：
  复现 review-02 的路径（配置根位于**链接祖先**下，input/output 是普通目录）。
  status → `path_state=missing`、`available=false`、`effective_readiness.image=false`、
  reason `COMFY_ROOT_UNAVAILABLE`；随后换成**任何调用都抛错**的传输 double，
  `POST /api/v1/engine-previews` → **503 COMFY_ROOT_UNAVAILABLE**、**零次传输**、无预留、无准入占用。
- `test_a_linked_input_or_output_directory_is_refused_before_any_request`：
  input 或 output 自身是链接时同样是 missing/不可用/503/零传输/无准入占用。
- `test_an_ordinary_trusted_root_stays_available`：普通可信根仍 `path_state=configured`、`available=true`、
  `effective_readiness.image=true`，公开创建 202 且正常到达终态。
- 既有的 `test_a_linked_output_root_is_never_deleted_through` 改为断言**更早**的拒绝（503），
  且外部目录仍然一个文件都没有。

## CPU 自检（原始输出见同目录）

| 命令 | 退出码 | 结果 |
| --- | --- | --- |
| `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py -k 'linked or trusted_root or selected_root'` | 0 | 定向用例通过 |
| `PYTHONPATH=backend python3 -B -m pytest -q tests/test_engine_preview.py tests/test_api.py` | 0 | 84 passed |

每命令 ≤240s，累计自检 < 60s；隔离 tmp 根；本包无失败，旧记录保留。

## 残余风险

1. **没有真实服务证据**：就绪与拒绝的判定由公开入口与传输 double 覆盖；真实本机布局（普通安装目录）
   仍需 root 的一次受影响验证，且前端 `live-04` 证据按字节同一性复用，不重新绑定。
2. **所有者会创建目录**：`input` 目录本身必须已存在（既有所有者行为，未改）；本轮 token 目录仍由所有者创建。
3. 本包**没有**新增平台、目录、门槛或前端改动；已关闭的 M1/M2/M3/m1 未触碰。

## 实际工具时钟

- 派发：上一个 worker_done 收据 `2026-11-27T15:03:35Z` 之后；本包首个工具时钟读数 `2026-11-27T15:15:14Z`，
  收尾读数 `2026-11-27T15:21:45Z` → 实测活跃窗口约 **6 分 31 秒**。

状态：**READY_FOR_REVIEW**（实现者不自签体验 PASS；root 用确切改动的后端测试与同一审查者一次性关闭全部原始 finding）。
