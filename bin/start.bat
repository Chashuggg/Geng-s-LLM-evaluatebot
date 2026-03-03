rem 指向本shell的父目录，即本服务的根目录
set APP_HOME=%~dp0/..

rem 固定
set APP_NAME=grape-service

rem 指向本服务根目录下的log目录
set LOG_HOME=%APP_HOME%/log

rem python运行环境
set PYTHON_EXE=%APP_HOME%/venv/Scripts/python.exe

rem 启动服务
start %PYTHON_EXE% %APP_HOME%/route.py -m release -n %APP_NAME% 1>%LOG_HOME%/start.log 2>&1

