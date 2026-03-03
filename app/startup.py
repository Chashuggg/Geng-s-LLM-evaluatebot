# coding=utf-8
import os

from app import config
from app.task_broker import task_broker
from lib.mysql import pymysql_comm


def startup():

    # APP目录
    app_home = config.get_app_home()

    # 获取服务设置
    app_config = config.get_config()
    broker_config = app_config['broker']
    # broker_url = broker_config['url']
    min_port = broker_config['minPort']
    max_port = broker_config['maxPort']
    max_retries = broker_config['maxRetries']
    task_broker.initialize(min_port, max_port, max_retries)

    # 初始化DB连接信息
    storage_config = app_config['storage']

    pymysql_comm.initialize(app_home + os.sep + storage_config['database'])

    # 推理服务启动时不再启动所有任务，由管理服务统一启动
    # # 启动所有任务
    # task_manager.start_all()
