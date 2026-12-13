# CPU纠偏05：仅修真实Windows复用命令解析

用户已批准不用GPU的后续纠偏；原scope/8累计Agent小时不变。原Claude/原树，基准467b7ad2e6d024f485f70218c54eb457c0f00cbc。硬限10活跃Agent分钟，不新建平台或重跑后端/前端全套。

根控已把候选接入C主目录，保留文档/WIP与历史证据。真实Windows测试native-start-01：首次从START_LVW.cmd启动本机API成功，capabilities配置与build正确；第二次同配置复用失败，原始same.stdout.log显示 PowerShell 收到了字面 `^|`，在ConvertFrom-Json前报UnexpectedToken。所有自有API/端口/临时根已清理，0模型/GPU/浏览器。根控报告目录为主树 reports/workflow-mvp-01/native-start-01。

只改START_LVW.cmd的:probe_config取值命令，绕开cmd嵌套for/f/引号/管道转义：优先不用管道，PowerShell中令 `$r=Invoke-WebRequest ...; $j=ConvertFrom-Json -InputObject $r.Content; $j.data.comfy_config`。保持try/catch、请求超时、data层级、完整值比较、ASCII/CRLF、不同配置跳过而不杀旧实例。不得更改服务或全局配置。

本包允许纯CPU静态检查，以及本机cmd/PowerShell仅用内联非私有固定JSON验证取值语法；不允许HTTP端点/服务/浏览器/模型/GPU/下载。可用绝对路径 `/mnt/c/Windows/System32/cmd.exe` 和 `/mnt/c/Windows/System32/WindowsPowerShell/v1.0/powershell.exe`；“PATH找不到”不代表本机不存在。取值命令为独立CPU解析验证，禁止用它访问Comfy/Ollama或启动LVW。

只交付该脚本差异及implementation/correction-05-receipt.md，记录实际工具时钟/语法检查/未验证部分，原日志不重写。root再次绑定候选后，用原native_launcher_case.py派生新有限child复跑实际启动/同配置复用/不同配置拒绝/清理，不重放旧child；最终同一独审上下文复核确切证据。

Placement: this machine (local), the user named it.
