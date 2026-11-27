# WF-MVP-01｜CPU 纠偏05 收据（仅修真实 Windows 复用命令解析）

基准：`467b7ad2e6d024f485f70218c54eb457c0f00cbc`；依据：根控 `reports/workflow-mvp-01/native-start-01` 的真实 Windows 结果
（首次从 `START_LVW.cmd` 启动本机 API 成功；**同配置复用失败**，`same.stdout.log` 显示 PowerShell 收到字面 `^|`，
在 `ConvertFrom-Json` 前报 `UnexpectedToken`）。
本包只改 `START_LVW.cmd` 的 `:probe_config` 取值命令，**没有**改服务、页面、后端、公共 API 或任何全局配置。
GPU/模型/HTTP 端点/服务/浏览器/下载全部 0：未访问 Comfy 或 Ollama，未启动 LVW，未做任何网络请求。

## 差异（唯一一行）

```diff
-for /f "usebackq delims=" %%I in (`powershell.exe -NoProfile -NonInteractive -Command "try { ((Invoke-WebRequest -UseBasicParsing -TimeoutSec 3 'http://127.0.0.1:%~1/api/v1/capabilities').Content ^| ConvertFrom-Json).data.comfy_config } catch { '' }"`) do set "RUNNING_COMFY_CONFIG=%%I"
+for /f "usebackq delims=" %%I in (`powershell.exe -NoProfile -NonInteractive -Command "try { $r=Invoke-WebRequest -UseBasicParsing -TimeoutSec 3 'http://127.0.0.1:%~1/api/v1/capabilities'; $j=ConvertFrom-Json -InputObject $r.Content; $j.data.comfy_config } catch { '' }"`) do set "RUNNING_COMFY_CONFIG=%%I"
```

要点：**不再使用任何管道**（因此不再有 `^|` 需要跨 cmd/for/f/引号三层转义）；`$r=…` 取回响应，`$j=ConvertFrom-Json -InputObject $r.Content`
解析文本，`$j.data.comfy_config` 取 data 层的整串值。`try/catch`、请求超时（`-TimeoutSec 3`）、data 层级、后续的完整值比较
（`if "%RUNNING_COMFY_CONFIG%"=="%EXPECTED_COMFY_CONFIG%"`）与「不同配置跳过该端口且不终止旧实例」的逻辑**全部保持不变**。

## 本机静态与语法检查（实际执行）

### 1. 真实 cmd.exe + 真实 PowerShell 的 for/f 解析（内联固定 JSON，无 HTTP）

临时 `.cmd`（ASCII+CRLF，Windows 可见目录，执行后已删除）用**同一套 for/f + 反引号 + try/catch 结构**，
把 HTTP 取值替换为内联固定对象（PowerShell `[pscustomobject]`，不含引号转义风险）：

```text
NEW=[http://127.0.0.1:8188;/mnt/c/ComfyUI-aki-v2/ComfyUI]
NEW_MATCH=1
OLD=[]
```

同一文件里用**旧写法**（`^|`）复现了根控报告的错误类别：

```text
位置行: ... ($j ^| ConvertFrom-Json).data.comfy_config
         ~~~~~~~~~
表达式或语句中包含意外的标记“^”。
...
FullyQualifiedErrorId : UnexpectedToken
```

即：新写法在真实 cmd 的 for/f 中取到整串值并通过完整值比较；旧写法的字面 `^|` 触发 `UnexpectedToken`
（解析错误不是运行时异常，因此 `catch` 也接不住，与根控的原始日志一致）。**这同时确认了根控的诊断与本次修正。**

### 2. 真实 PowerShell 的 JSON 文本 → data 层取值（内联固定 JSON，无 HTTP）

```text
$ r='{"data":{"comfy_config":"http://127.0.0.1:8188;/mnt/c/ComfyUI-aki-v2/ComfyUI"}}'
$ j=ConvertFrom-Json -InputObject $r ; $ j.data.comfy_config
→ http://127.0.0.1:8188;/mnt/c/ComfyUI-aki-v2/ComfyUI   (退出 0)
```

### 3. 交付行的静态性质检查（全部 OK）

| 检查 | 结果 |
| --- | --- |
| 行内无 `^|`、无任何管道 | OK |
| 读取响应内容（`$r=Invoke-WebRequest` … `$r.Content`） | OK |
| `ConvertFrom-Json -InputObject $r.Content` | OK |
| data 层级（`$j.data.comfy_config`） | OK |
| 请求超时 `-TimeoutSec 3` 保留 | OK |
| `try { … } catch { '' }` 保留 | OK |
| 完整值比较保留 | OK |
| 脚本内无 `taskkill` / `Stop-Process`（不终止旧实例） | OK |

### 4. 编码与行尾

`file START_LVW.cmd` → `DOS batch file, ASCII text, with CRLF line terminators`；
`git ls-files --eol` → `i/lf w/crlf attr/text eol=crlf`（与 `START_LVW_COMFY.cmd` 一致）。

## 实际工具时钟

- 派发：上一个 worker_done 收据 `2026-11-27T09:19:47Z` 之后。
- 本包首个工具时钟读数：`2026-11-27T09:26:53Z`；收尾读数：`2026-11-27T09:27:47Z`。
- 实测活跃窗口 = **54 秒**（首个读数 → 收尾读数）；派发到收尾的墙钟 **≤ 约 8 分钟**（09:19:47Z → 09:27:47Z），
  在 10 分钟硬限内。

## 未验证部分（交 root）

1. **实际启动与复用未在本包运行**：本包禁止 HTTP 端点与服务启动，因此 `Invoke-WebRequest` 的真实取回、
   真实同配置复用、真实不同配置拒绝、真实端口选择与清理**均未验证**；根控需用新有限 child 复跑
   `native_launcher_case.py` 派生的场景（不重放旧 child）。
2. **cmd 的 `for /f` 对多行输出的行为**：本包只验证单行值；真实 `data.comfy_config` 是单行字符串。
3. 本包未触碰后端与前端，**没有**重跑后端/前端测试套件（按要求不重跑全套；本次差异只在 cmd 脚本一行）。
4. 根控的原始日志（`same.stdout.log` 等）**未重写、未删除**。

状态：**READY_FOR_REVIEW**（实现者不自签 PASS）。建议根控绑定本候选后，在 0 模型成本下复跑实际启动、同配置复用、
不同配置拒绝与清理，再在同一独审上下文复核这一行。
