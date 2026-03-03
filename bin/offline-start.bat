@echo off
chcp 65001 > nul

:: 设置基础路径
for %%i in ("%~dp0..") do set "APP_HOME=%%~fi"
set "APP_NAME=grape-service"
set "LOG_HOME=%APP_HOME%\log"
set "ENV_DIR=%APP_HOME%\environments"

:: 检查并解压Windows环境
set "ENV_TYPE=windows"
set "ZIP_FILE=%ENV_DIR%\%ENV_TYPE%.zip"
set "TARGET_DIR=%ENV_DIR%\%ENV_TYPE%"

if not exist "%TARGET_DIR%" (
    if exist "%ZIP_FILE%" (
        powershell -Command "Expand-Archive -Path '%ZIP_FILE%' -DestinationPath '%ENV_DIR%' -Force"
        echo [INFO] 已解压 %ENV_TYPE% 环境
    ) else (
        echo [ERROR] 环境包不存在: %ZIP_FILE%
        exit /b 1
    )
)

:: 设置Python路径并启动服务
set "PYTHON_EXE=%TARGET_DIR%\python\python.exe"
if not exist "%LOG_HOME%" mkdir "%LOG_HOME%"

:: 校验 Python 可执行文件是否存在，避免闪退
if not exist "%PYTHON_EXE%" (
    echo [ERROR] 未找到 Python 可执行文件: %PYTHON_EXE%
    echo [HINT ] 请检查環境包是否完整，或重新生成 windows.zip
    echo [LOG  ] 若已生成，請查看啟動日志: %LOG_HOME%\start.log
    echo 按任意鍵退出...
    pause >nul
    exit /b 2
)

echo [INFO] 使用 Python: %PYTHON_EXE%
echo [INFO] 工作目錄: %APP_HOME%
echo [INFO] 日志目錄: %LOG_HOME%

:: 前台啟動，直接輸出到控制台，同時分流到日志文件
cd /d "%APP_HOME%"
echo [INFO] Python 版本檢查:
"%PYTHON_EXE%" -V
echo [INFO] 開始啟動服務...

:: 將應用根目錄加入 PYTHONPATH，確保可導入 api/app 等本地包
set "PYTHONPATH=%APP_HOME%;%PYTHONPATH%"
echo [INFO] PYTHONPATH=%PYTHONPATH%

:: 使用內聯啟動器：顯式將 APP_HOME 放入 sys.path，再以 __main__ 執行 route.py
:: 前台直顯日誌，僅在報錯時暫停並提示
"%PYTHON_EXE%" -u -c "import sys,runpy,os; sys.path.insert(0, r'%APP_HOME%'); sys.argv=['route.py','-m','release','-n','%APP_NAME%']; runpy.run_path(os.path.join(r'%APP_HOME%','route.py'), run_name='__main__')"

if %errorlevel% neq 0 (
    echo.
    echo [ERROR] 啟動失敗，錯誤碼: %errorlevel%
    echo [HINT ] 如需保存錯誤，將上方輸出複製或手動重定向到: %LOG_HOME%\start.err
    echo 按任意鍵關閉...
    pause >nul
)