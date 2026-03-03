APP_HOME=$(cd `dirname $0`/..; pwd)
APP_NAME=grape-service

pid=`ps aux | grep "$APP_HOME" | grep -v "grep" | awk '{print $2}'`
if [ "$pid" != "" ]; then
    kill -9 $pid
    echo "$APP_NAME($pid) stopped."
fi
