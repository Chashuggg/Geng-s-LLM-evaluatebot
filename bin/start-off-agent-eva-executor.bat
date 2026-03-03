@echo off
chcp 65001 > nul

:: 设置基础路径
for %%i in ("%~dp0..") do set "APP_HOME=%%~fi"
set "PYTHON=%APP_HOME%\environments\windows\python\python.exe"

:: 切换到应用目录并设置PYTHONPATH
cd /d "%APP_HOME%"
set "PYTHONPATH=%APP_HOME%;%PYTHONPATH%"

:: 执行Python脚本
"%PYTHON%" %1 %2 %3 %4 %5 %6 %7 %8 %9
