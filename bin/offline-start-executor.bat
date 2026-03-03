@echo off

:: 设置基础路径
set "APP_HOME=%~dp0.."
set "ENV_DIR=%APP_HOME%\environments"

:: 检查并解压Windows环境
set "ENV_TYPE=windows"
set "ZIP_FILE=%ENV_DIR%\%ENV_TYPE%.zip"
set "TARGET_DIR=%ENV_DIR%\%ENV_TYPE%"

if not exist "%TARGET_DIR%" (
    if exist "%ZIP_FILE%" (
        powershell -Command "Expand-Archive -Path '%ZIP_FILE%' -DestinationPath '%ENV_DIR%' -Force"
    )
)

:: 调用Python
set "PYTHON=%TARGET_DIR%\python\python.exe"
%PYTHON% %1 %2 %3 %4 %5 %6 %7 %8 %9