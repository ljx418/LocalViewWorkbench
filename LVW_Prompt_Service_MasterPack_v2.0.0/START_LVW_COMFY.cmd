@echo off
setlocal EnableExtensions
rem Optional entry for the Comfy workflow preview on this machine.
rem It only sets the local Comfy configuration for this run and delegates to
rem the ordinary entry. It writes no permanent configuration, it never
rem restarts Comfy and it drives no browser of its own. The ordinary entry
rem still opens the workbench page; set LVW_NO_BROWSER=1 before calling this
rem script if that is not wanted.
set "LVW_COMFY_ROOT=C:\ComfyUI-aki-v2\ComfyUI"
set "LVW_COMFY_ENDPOINT=http://127.0.0.1:8188"
call "%~dp0START_LVW.cmd" %*
exit /b %ERRORLEVEL%
