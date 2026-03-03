#!/bin/bash  # 明确使用Bash解释器

EXE_CMD=$1
LOG_HOME=$APP_HOME/log/$TASK_ID

if [ -z "$PRODUCT_PATH" ]; then
    if [ -z "$PRODUCT_STANDALONE_HOME" ]; then
        PATH_CMD=$(syscmd --path)
        # 使用cut命令替代字符串截取
        if [ "$(echo "$PATH_CMD" | cut -c 1-15)" = "install path : " ]; then
            PRODUCT_PATH=$(echo "$PATH_CMD" | cut -c 16-)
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

# python运行环境
export PYTHON_EXE="$PRODUCT_PATH/ai-llm/python/bin/python3.11"
echo "python=$PYTHON_EXE"  # 修正变量名错误

# python依赖路径
export PYTHONPATH="$PRODUCT_PATH/ai-llm/deps"
echo "PYTHONPATH=$PYTHONPATH"

mkdir -p "$LOG_HOME"
$PYTHON_EXE $EXE_CMD 1>"$LOG_HOME/start.log" 2>&1 &