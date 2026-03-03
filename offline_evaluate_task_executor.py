# coding=utf-8
import argparse
import glob
import json
import os
import threading
import traceback

from loguru import logger
from app import config
from app.processor.offline_evaluate_task_processor import OfflineEvaluateTaskProcessor
from db.offline_evaluate_task import OfflineEvaluateTaskDao
from lib.mysql import pymysql_comm

class OfflineEvaluateTaskExecutor(object):

    def __init__(self, task_id, endpoint):
        self.task_id = task_id
        self.processor = None
        self.endpoint = endpoint

    def start(self):
        # 获取任务信息
        global json_file_path, llm_config_file_path
        offline_evaluate_task = OfflineEvaluateTaskDao.find_by_task_id(self.task_id)
        logger.info("offline_evaluate job starting {} {}", self.task_id, offline_evaluate_task)

        # 服务设置
        app_executor_config = config.get_config()
        base_path = config.get_env('APP_HOME', '')

        # 数据集和模型配置
        dataset_conf = app_executor_config['offline_evaluate_dataset']
        llm_conf = app_executor_config['offline_evaluate_llm_config']
        dirs = base_path + dataset_conf['dir'] + os.sep + self.task_id
        llm_dirs = base_path + llm_conf['dir'] + os.sep + self.task_id
        logger.info(f"dataset_path:{dirs}")

        json_files = glob.glob(os.path.join(dirs, '*.json'))
        llm_json_files = glob.glob(os.path.join(llm_dirs, '*.json'))

        # 对齐 evaluate：优先找到文件路径，但在缺失时抛出明确错误而不是静默返回
        if json_files:
            json_file_path = json_files[0]
        else:
            logger.error("未找到问答json文件: {}", dirs)
            raise FileNotFoundError(f"offline_evaluate dataset json not found in {dirs}")

        if llm_json_files:
            llm_config_file_path = llm_json_files[0]
        else:
            logger.error("未找到模型配置json文件: {}", llm_dirs)
            raise FileNotFoundError(f"offline_evaluate llm config not found in {llm_dirs}")

        # 获取模型配置
        with open(llm_config_file_path, 'r', encoding='utf-8') as json_file:
            llm_config = json.load(json_file)
        logger.info(f"offline_evaluate llm config:{llm_config}")

        # 对齐 evaluate：字段名含义保持一致
        evaluate_model = llm_config.get('EVALUATE_MODEL', {})
        line_models = llm_config.get('LINE_MODEL', {})

        # 启动评测处理器（offline 与 evaluate 方式对齐：使用 execute_setting）
        execute_setting = {
            "endpoint": self.endpoint,
            "file_name": json_file_path,
            "evaluate_model": evaluate_model,
            "line_models": line_models,
        }
        self.processor = OfflineEvaluateTaskProcessor(self.task_id, execute_setting)
        logger.info(f"offline_evaluate executor start with endpoint: {self.endpoint}")
        self.processor.start()

    def stop(self):
        if self.processor is not None:
            self.processor.stop()

class TaskProcessorThread(threading.Thread):
    def __init__(self, processor):
        threading.Thread.__init__(self)
        self.processor = processor

    def run(self):
        self.processor.start()

if __name__ == '__main__':
    # 参数解析
    parser = argparse.ArgumentParser()
    parser.add_argument('-m', type=str, default='debug', help='input run mode')
    parser.add_argument('-t', type=str, help='input task id')
    parser.add_argument('-p', type=str, help='input endpoint')
    args = parser.parse_args()

    # 启动模式( debug:本地调试; release:生产环境 ）
    app_mode = args.m

    # 任务ID
    task_id = args.t

    # 连接地址
    endpoint = args.p

    # APP Home
    app_home = config.get_env("APP_HOME", os.path.dirname(__file__))

    # 加载log配置文件（每个任务独立日志）
    config.load_task_log_config(app_home, app_mode, task_id)

    # 加载工程配置文件
    logger.info("offline_evaluate executor startup with {} mode", app_mode)
    config.load(app_home, app_mode)
    app_config = config.get_config()
    logger.info("offline_evaluate executor config is {}", app_config)

    # 初始化DB连接信息
    storage_config = app_config['storage']
    pymysql_comm.initialize(app_home + os.sep + storage_config['database'])

    try:
        executor = OfflineEvaluateTaskExecutor(task_id, endpoint)
        executor.start()
    except Exception as e:
        logger.error("offline_evaluate task start error: {}", traceback.format_exc()) 