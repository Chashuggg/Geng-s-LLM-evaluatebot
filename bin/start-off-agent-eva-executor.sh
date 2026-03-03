EXE_CMD=$1
LOG_HOME=$APP_HOME/log/$TASK_ID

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

# python运行环境
export PYTHON_EXE="$PRODUCT_PATH/ai-llm/python/bin/python3.11"
echo "python=$PYTHON"

# python依赖路径
export PYTHONPATH="$PRODUCT_PATH/ai-llm/deps"
echo "PYTHONPATH=$PYTHONPATH"

mkdir -p $LOG_HOME
$PYTHON_EXE $EXE_CMD 1>$LOG_HOME/start.log 2>&1 &
