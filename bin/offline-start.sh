#!/bin/bash
# 获取脚本的--deps，--port参数

while [[ $# -gt 0 ]]; do
    case "$1" in
        --product)
            shift
            PRODUCT_PATH="$1"
            ;;
        --tmp-home)
            shift
            TMP_HOME="$1"
            ;;
        *)
            # Handle unknown options or arguments
            ;;
    esac
    shift
done

# 设置环境变量 - 核心修改部分
export APP_HOME=$(cd "$(dirname "$0")/.."; pwd)
export APP_NAME=grape-service
export LOG_HOME=$APP_HOME/log
export TIKTOKEN_CACHE_DIR=$APP_HOME/cache/encoding/./cl100k_base

# 检测系统架构
ARCH=$(uname -m)
OS=$(uname -s)

# 根据架构设置Python环境路径
if [[ "$OS" == "Linux" ]]; then
    if [[ "$ARCH" == "x86_64" ]]; then
        ENV_DIR="$APP_HOME/environments/linux-x64"
        ENV_PACKAGE="$APP_HOME/environments/linux-x64.tar.gz"
    elif [[ "$ARCH" == "aarch64" ]]; then
        ENV_DIR="$APP_HOME/environments/linux-arm64"
        ENV_PACKAGE="$APP_HOME/environments/linux-arm64.tar.gz"
    else
        echo "Unsupported architecture: $ARCH"
        exit 1
    fi
else
    echo "Unsupported OS: $OS"
    exit 1
fi

# 检查并解压环境包（如果目录不存在）
if [ ! -d "$ENV_DIR" ]; then
    if [ ! -f "$ENV_PACKAGE" ]; then
        echo "Error: Environment package not found: $ENV_PACKAGE"
        exit 1
    fi

    echo "Extracting environment package: $(basename "$ENV_PACKAGE")"

    # 创建目标目录
    mkdir -p "$(dirname "$ENV_DIR")"

    # 解压环境包
    tar -xzf "$ENV_PACKAGE" -C "$(dirname "$ENV_DIR")"

    # 检查解压是否成功
    if [ ! -d "$ENV_DIR" ]; then
        echo "Error: Failed to extract environment package"
        exit 1
    fi

    echo "Environment extraction complete"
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

# 如果没有指定，则使用默认根目录的tmp
if [ -z "$TMP_HOME" ]; then
    TMP_HOME="$APP_HOME/tmp"
fi
echo "TMP_HOME: $TMP_HOME"

# 如果 TMP_HOME 目录不存在，则创建它
if [ ! -d "$TMP_HOME" ]; then
    mkdir -p "$TMP_HOME"
fi

# 如果 LOG_HOME 目录不存在，则创建它
if [ ! -d "$LOG_HOME" ]; then
    mkdir -p "$LOG_HOME"
fi

# 启动服务
$PYTHON_EXE $APP_HOME/route.py -m release -n $APP_NAME 1>$LOG_HOME/start.log 2>&1 &