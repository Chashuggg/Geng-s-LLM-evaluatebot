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

# 如果有指定，则使用指定的路径作为产品安装目录
if [ -z "$PRODUCT_PATH" ]; then
    if [ -z "$PRODUCT_STANDALONE_HOME" ]; then
        PATH_CMD=`syscmd --path`
        if [ "${PATH_CMD:0:15}" == "install path : " ];then
            PRODUCT_PATH=${PATH_CMD:15}
            echo "product path is $PRODUCT_PATH"
        else
            echo "product is not found."
            exit 2
        fi
    else
        PRODUCT_PATH="$PRODUCT_STANDALONE_HOME"
    fi
fi
echo "product path: $PRODUCT_PATH"

# 在产品安装目录下
# 拼接/ai-llm/python作为Python的运行环境目录
# 拼接/ai-llm/deps作为Python依赖库
PYTHON_ENV_PATH="$PRODUCT_PATH/ai-llm/python"
PYTHON_DEPS_PATH="$PRODUCT_PATH/ai-llm/deps"

echo "PYTHON_ENV_PATH: $PYTHON_ENV_PATH"
echo "PYTHON_DEPS_PATH: $PYTHON_DEPS_PATH"

# 设置环境变量
export APP_HOME=$(cd "$(dirname "$0")/.."; pwd)
export APP_NAME=grape-service
export LOG_HOME=$APP_HOME/log
export PYTHON_EXE=$PYTHON_ENV_PATH/bin/python3.11
export PYTHONPATH=$PYTHON_DEPS_PATH:$PYTHONPATH
LOG_FILE="$LOG_HOME/start.log"

export TIKTOKEN_CACHE_DIR=$APP_HOME/cache/encoding/./cl100k_base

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
