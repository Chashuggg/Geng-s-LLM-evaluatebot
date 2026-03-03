# coding=utf-8
import argparse
import os
import traceback
from loguru import logger
from app import config
from app.processor.off_agent_eva_task_processor import OffAgentEvaTaskProcessor
from lib.mysql import pymysql_comm

class OffAgentEvaTaskExecutor(object):
    def __init__(self, task_id, endpoint):
        self.task_id = task_id
        self.endpoint = endpoint
        self.processor = None

    def start(self):
        app_config = config.get_config()
        base_path = config.get_env('APP_HOME', '')
        off_agent_eva_dataset_dir = app_config['off_agent_eva_dataset']['dir']
        self.processor = OffAgentEvaTaskProcessor(base_path)
        # 这里假设 OffAgentEvaTaskProcessor 有 start(task_id, endpoint) 方法
        # 如没有请根据实际方法名调整
        if hasattr(self.processor, 'start'):
            self.processor.start(self.task_id, self.endpoint)
        else:
            logger.error('OffAgentEvaTaskProcessor 缺少 start 方法，请补充实现')

    def stop(self):
        if self.processor is not None and hasattr(self.processor, 'stop'):
            self.processor.stop()

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('-m', type=str, default='debug', help='input run mode')
    parser.add_argument('-t', type=str, help='input task id')
    parser.add_argument('-p', type=str, help='input endpoint')
    args = parser.parse_args()

    app_mode = args.m
    task_id = args.t
    endpoint = args.p

    logger.info(f"[EXECUTOR] 启动参数: app_mode={app_mode}, task_id={task_id}, endpoint={endpoint}")

    app_home = config.get_env("APP_HOME", os.path.dirname(__file__))
    config.load_task_log_config(app_home, app_mode, task_id)
    config.load(app_home, app_mode)
    app_config = config.get_config()
    storage_config = app_config['storage']
    pymysql_comm.initialize(app_home + os.sep + storage_config['database'])

    try:
        logger.info(f"[EXECUTOR] 创建 OffAgentEvaTaskExecutor 实例 task_id={task_id}, endpoint={endpoint}")
        executor = OffAgentEvaTaskExecutor(task_id, endpoint)
        logger.info(f"[EXECUTOR] 调用 executor.start() ...")
        executor.start()
        logger.info(f"[EXECUTOR] executor.start() 执行完毕")
    except Exception as e:
        logger.error("off_agent_eva task start error: {}", traceback.format_exc()) 