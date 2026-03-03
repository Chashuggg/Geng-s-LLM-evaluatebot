#!/bin/bash
EXE_CMD=$1
# 设置环境变量 - 核心修改部分
export APP_HOME=$(cd "$(dirname "$0")/.."; pwd)

# 检测系统架构
ARCH=$(uname -m)
OS=$(uname -s)

# 根据架构设置Python环境路径
if [[ "$OS" == "Linux" ]]; then
    if [[ "$ARCH" == "x86_64" ]]; then
        ENV_DIR="$APP_HOME/environments/linux-x64"
    elif [[ "$ARCH" == "aarch64" ]]; then
        ENV_DIR="$APP_HOME/environments/linux-arm64"
    else
        echo "Unsupported architecture: $ARCH"
        exit 1
    fi
else
    echo "Unsupported OS: $OS"
    exit 1
fi

# 注意：这里不需要再次解压，因为脚本1已经解压过了
# 如果环境目录不存在，直接报错（因为应该已经被脚本1解压过）
if [ ! -d "$ENV_DIR" ]; then
    echo "Error: Environment directory not found: $ENV_DIR"
    echo "Please run offline-start.sh first to extract the environment"
    exit 1
fi

# 设置Python环境变量
export PYTHON_EXE="$ENV_DIR/python/bin/python3.11"
export PYTHONPATH="$ENV_DIR/deps:$PYTHONPATH"

# 确保Python解释器有执行权限
if [ ! -x "$PYTHON_EXE" ]; then
    echo "Setting execute permission for Python interpreter"
    chmod +x "$PYTHON_EXE"
fi

# 设置共享库路径
export LD_LIBRARY_PATH="$ENV_DIR/python/lib:$LD_LIBRARY_PATH"

echo "Using Python from: $PYTHON_EXE"
echo "Python path: $PYTHONPATH"
echo "Library path: $LD_LIBRARY_PATH"

# 设置日志目录（使用脚本2原有的逻辑）
LOG_HOME=$APP_HOME/log/$TASK_ID
mkdir -p $LOG_HOME

$PYTHON_EXE $EXE_CMD 1>$LOG_HOME/start.log 2>&1 &