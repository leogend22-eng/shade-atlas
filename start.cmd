@echo off
setlocal
chcp 65001 >nul
title Shade Atlas
cd /d "%~dp0" || goto :failed
set "OPENBLAS_NUM_THREADS=2"
set "PYTHONHOME="
set "PYTHONPATH="
echo [1/3] 色迹 Windows 免安装版。请保持此窗口打开。
if not exist "run.py" goto :missing
if not exist "期末项目\视觉优化\resnet18_stage3.npz" goto :missing
if exist "runtime-win\ready-v1" if exist "runtime-win\python.exe" goto :ready
if not exist "windows-x64.zip" goto :missing
echo [2/3] 正在展开内置运行环境，首次启动请稍候。无需联网。
if not exist "runtime-win" mkdir "runtime-win"
if not exist "runtime-win" goto :failed
if not exist "%SystemRoot%\System32\tar.exe" goto :tar
"%SystemRoot%\System32\tar.exe" -xf "windows-x64.zip" -C "runtime-win"
if errorlevel 1 goto :failed
"runtime-win\python.exe" -I -B -X utf8 -c "import numpy,PIL.Image,uvicorn,fastapi,python_multipart"
if errorlevel 1 goto :failed
echo ok> "runtime-win\ready-v1"
goto :serve
:ready
echo [2/3] 已找到内置运行环境和定位模型。
:serve
echo [3/3] 正在启动。浏览器没有打开时，请复制下方的本机网址。按 Ctrl+C 退出。
if /i "%~1"=="--check" goto :test
"runtime-win\python.exe" -I -B -X utf8 run.py --auto-port --open
if errorlevel 1 goto :failed
exit /b 0
:test
"runtime-win\python.exe" -I -B -X utf8 verify.py
exit /b %errorlevel%
:missing
echo 缺少文件。请先将整个项目压缩包全部解压，保留目录结构和内部的 windows-x64.zip。
goto :failed
:tar
echo 缺少 Windows 自带的 tar.exe。请手动把 windows-x64.zip 解压到 runtime-win 文件夹中。
echo 请按 README 的故障排查说明运行。
:failed
echo 启动失败。建议将完整项目解压到可写入的短路径，例如 D:\ShadeAtlas。
if /i "%~1"=="--check" exit /b 1
pause
exit /b 1
