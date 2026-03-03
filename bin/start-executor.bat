@echo off
chcp 65001 > nul

:: 设置基础路径
for %%i in ("%~dp0..") do set "APP_HOME=%%~fi"
set "PYTHON=%APP_HOME%\environments\windows\python\python.exe"

echo [DEBUG] ========================================
echo [DEBUG] start-executor.bat 调试信息
echo [DEBUG] ========================================
echo [DEBUG] 脚本路径: %~dp0
echo [DEBUG] APP_HOME: %APP_HOME%
echo [DEBUG] PYTHON: %PYTHON%
echo [DEBUG] 参数: %1 %2 %3 %4 %5 %6 %7 %8 %9
echo [DEBUG] ========================================

:: 检查Python是否存在
if not exist "%PYTHON%" (
    echo [ERROR] Python不存在: %PYTHON%
    echo [DEBUG] 检查environments目录:
    dir "%APP_HOME%\environments" 2>nul
    echo [DEBUG] 检查windows目录:
    dir "%APP_HOME%\environments\windows" 2>nul
    pause
    exit /b 1
)

:: 检查app目录是否存在
if not exist "%APP_HOME%\app" (
    echo [ERROR] app目录不存在: %APP_HOME%\app
    echo [DEBUG] 当前目录内容:
    dir "%APP_HOME%"
    pause
    exit /b 1
)

:: 切换到应用目录，并构造内联执行，明确注入 sys.path 并以 __main__ 运行目标脚本
cd /d "%APP_HOME%"
set "PYTHONPATH=%APP_HOME%;%PYTHONPATH%"
echo [DEBUG] 工作目录: %CD%
echo [DEBUG] PYTHONPATH: %PYTHONPATH%
echo [DEBUG] 使用內聯運行器執行腳本...

:: %1 为腳本名，其餘為參數；將其拼回 sys.argv 後透傳
"%PYTHON%" -u -c "import sys,runpy,os; sys.path.insert(0, r'%APP_HOME%'); argv=['%1','%2','%3','%4','%5','%6','%7','%8','%9']; argv=[a for a in argv if a]; sys.argv=argv; runpy.run_path(os.path.join(r'%APP_HOME%', '%1'), run_name='__main__')"

echo [DEBUG] Python脚本执行完成，退出码: %errorlevel%
