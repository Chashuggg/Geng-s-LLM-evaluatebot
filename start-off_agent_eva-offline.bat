@echo off
chcp 65001
setlocal

REM 设置Python 3.11安装相关路径
set "SCRIPT_DIR=%~dp0"
cd /d "%SCRIPT_DIR%"
set "PY311_DIR=%SCRIPT_DIR%py311"
set "PY311_EXE=%PY311_DIR%\python3.11.exe"
set "PY311_INSTALL_DIR=%PY311_DIR%\python311"
set "PY311_PYTHON=%PY311_INSTALL_DIR%\python.exe"
set "VENV_DIR=%SCRIPT_DIR%venv311"
set "PYTHON_EXE=%VENV_DIR%\Scripts\python.exe"
set "PIP_EXE=%VENV_DIR%\Scripts\pip.exe"
set "REQUIREMENTS=%SCRIPT_DIR%requirements.txt"
set "OFFLINE_PKGS=%SCRIPT_DIR%offline_pkgs"

echo [调试] 当前工作目录: %CD%
echo [调试] 脚本目录: %SCRIPT_DIR%
echo [调试] Python安装包路径: %PY311_EXE%
echo [调试] Python安装目录: %PY311_INSTALL_DIR%
echo [调试] Python可执行文件: %PY311_PYTHON%
echo [调试] 虚拟环境目录: %VENV_DIR%
echo [调试] 虚拟环境Python: %PYTHON_EXE%

REM 检查 Python 3.11 是否已安装
set "PYTHON_CMD="

REM 首先检查系统Python
python --version >nul 2>&1
if %errorlevel% equ 0 (
    echo [日志] 检测到系统Python，检查版本...
    for /f "tokens=2" %%i in ('python --version 2^>^&1') do set "PYTHON_VERSION=%%i"
    echo [日志] 系统Python版本: %PYTHON_VERSION%
    if "%PYTHON_VERSION:~0,3%"=="3.1" (
        echo [日志] 使用系统Python 3.11
        set "PYTHON_CMD=python"
        goto :CHECK_VENV
    )
)

REM 检查py启动器
py -3.11 --version >nul 2>&1
if %errorlevel% equ 0 (
    echo [日志] 检测到Python 3.11 (py启动器)
    set "PYTHON_CMD=py -3.11"
    goto :CHECK_VENV
)

REM 检查本地安装的Python
if exist "%PY311_PYTHON%" (
    echo [日志] 检测到本地Python 3.11: %PY311_PYTHON%
    set "PYTHON_CMD=%PY311_PYTHON%"
    goto :CHECK_VENV
)

REM 尝试安装本地Python
if not exist "%PY311_PYTHON%" (
    echo 未检测到 Python 3.11，准备静默安装...
    echo [日志] 安装包路径: %PY311_EXE%
    echo [日志] 目标安装目录: %PY311_INSTALL_DIR%
    if not exist "%PY311_EXE%" (
        echo 错误: 请将 python3.11 安装包（如 python-3.11.x-amd64.exe）放入 py311 目录下，并重试！
        echo [调试] 检查路径: %PY311_EXE%
        dir "%PY311_DIR%"
        goto END
    )
    echo [日志] 执行安装命令: "%PY311_EXE%" /quiet InstallAllUsers=0 TargetDir="%PY311_INSTALL_DIR%" PrependPath=0 Include_test=0
    "%PY311_EXE%" /quiet InstallAllUsers=0 TargetDir="%PY311_INSTALL_DIR%" PrependPath=0 Include_test=0
    if exist "%PY311_PYTHON%" (
        echo [日志] Python 3.11 安装成功，路径: %PY311_PYTHON%
        set "PYTHON_CMD=%PY311_PYTHON%"
        goto :CHECK_VENV
    ) else (
        echo [日志] Python 3.11 安装失败，未找到: %PY311_PYTHON%
        echo [调试] 检查安装目录内容:
        dir "%PY311_INSTALL_DIR%" 2>nul || echo 安装目录不存在
    )
)

echo [错误] 未找到可用的Python 3.11环境
goto END

:CHECK_VENV

REM 检查虚拟环境
echo [调试] 开始检查虚拟环境: %VENV_DIR%
if not exist "%PYTHON_EXE%" (
    echo 未检测到3.11虚拟环境，正在创建...
    
    REM 先检查PYTHON_CMD是否有效
    if defined PYTHON_CMD (
        echo [调试] 验证Python命令是否可执行: %PYTHON_CMD%
        %PYTHON_CMD% --version >nul 2>&1
        if %errorlevel% equ 0 (
            echo [调试] Python命令有效，版本信息:
            %PYTHON_CMD% --version 2>&1
            echo [调试] 开始创建虚拟环境: %PYTHON_CMD% -m venv "%VENV_DIR%"
            
            REM 执行创建命令并捕获错误
            %PYTHON_CMD% -m venv "%VENV_DIR%"
            set "VENV_ERROR=%errorlevel%"
            echo [调试] 虚拟环境创建命令返回码: %VENV_ERROR%
            
            if %VENV_ERROR% equ 0 (
                echo [调试] 虚拟环境创建成功，检查目录:
                dir "%VENV_DIR%\Scripts" 2>nul
            ) else (
                echo [错误] 虚拟环境创建失败，返回码: %VENV_ERROR%
                echo [调试] 尝试手动执行命令排查:
                echo %PYTHON_CMD% -m venv "%VENV_DIR%"
            )
        ) else (
            echo [错误] Python命令无效，无法执行: %PYTHON_CMD%
        )
    ) else (
        echo [错误] 无法找到Python 3.11，无法创建虚拟环境
    )
)

REM 再次检查虚拟环境是否创建成功
if not exist "%PYTHON_EXE%" (
    echo [错误] 虚拟环境创建失败，请检查以下几点:
    echo 1. Python可执行文件是否存在: %PYTHON_CMD%
    echo 2. 是否有目录写入权限: %VENV_DIR%
    echo 3. 磁盘空间是否充足
    echo [调试] 检查虚拟环境目录是否存在:
    if exist "%VENV_DIR%" (
        dir "%VENV_DIR%" 2>nul
    ) else (
        echo 虚拟环境目录不存在: %VENV_DIR%
    )
    goto END
) else (
    echo [日志] 虚拟环境已就绪，路径: %PYTHON_EXE%
)
echo ========================================
echo [2] 离线安装依赖
if not exist "%REQUIREMENTS%" (
    echo 未找到 requirements.txt，无法安装依赖！
    goto END
)
if not exist "%OFFLINE_PKGS%" (
    echo 未找到 offline_pkgs 文件夹，无法离线安装依赖！
    goto END
)

echo 正在离线安装依赖...
"%PIP_EXE%" install --no-index --find-links="%OFFLINE_PKGS%" -r "%REQUIREMENTS%"
if errorlevel 1 (
    echo 依赖安装失败，请检查 offline_pkgs 内容和 requirements.txt！
    goto END
)

echo ========================================
echo [3] 启动服务
"%PYTHON_EXE%" route.py

:END
echo.
echo 按任意键退出...
pause 