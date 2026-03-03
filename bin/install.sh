#!/bin/bash

# 指向本shell的父目录，即本服务的根目录
export APP_HOME=$(cd `dirname $0`/..; pwd)

chmod +x $APP_HOME/bin/*.sh
