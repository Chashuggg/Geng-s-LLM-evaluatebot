# coding=utf-8
import argparse
import glob
import json
import os
import threading
import traceback

from loguru import logger

from app import config
from app.processor.capacitate_task_processor import CapacitateTaskProcessor
from db.capacitate_task import CapacitateTaskDao
from lib.mysql import pymysql_comm


class CapacitateTaskExecutor(object):

    def __init__(self, task_id, endpoint):
        self.task_id = task_id
        self.processor = None
        self.endpoint = endpoint

    def start(self):

        # 获取任务信息
        global json_file_path, llm_config_file_path
        capacitate_task = CapacitateTaskDao.find_by_task_id(self.task_id)
        logger.info("capacitate job starting {} {}", self.task_id, capacitate_task)

        # 服务设置
        app_executor_config = config.get_config()
        base_path = config.get_env('APP_HOME', '')
        # 数据集 和 模型配置
        dataset_path = base_path + app_executor_config['capacitate_dataset']['dir'] + os.sep + self.task_id
        llm_file_path = base_path + app_executor_config['capacitate_llm_config']['dir'] + os.sep + self.task_id
        logger.info(f"capacitate dataset path:{dataset_path}, capacitate llm file path:{llm_file_path}")

        json_files = glob.glob(os.path.join(dataset_path, '*.json'))
        llm_json_files = glob.glob(os.path.join(llm_file_path, '*.json'))

        if json_files:
            json_file_path = json_files[0]
        if llm_json_files:
            llm_config_file_path = llm_json_files[0]

        # 获取模型配置
        with open(llm_config_file_path, 'r', encoding='utf-8') as json_file:
            llm_config = json.load(json_file)
        logger.info(f"capacitate llm config:{llm_config}")
        line_models = llm_config.get('LINE_MODEL', {})
        evaluate_model_name = llm_config.get('EVALUATE_MODEL_NAME', {})

        executor_setting = {
            "endpoint": self.endpoint,
            "dataset_file_path": json_file_path,
            "line_models": line_models,
            "evaluate_model_name": evaluate_model_name
        }
        self.processor = CapacitateTaskProcessor(self.task_id, executor_setting)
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

    # 加载log配置文件
    config.load_task_log_config(app_home, app_mode, task_id)

    # 加载工程配置文件
    logger.info("executor startup with {} mode", app_mode)
    config.load(app_home, app_mode)
    app_config = config.get_config()
    logger.info("executor config is {}", app_config)

    # 初始化DB连接信息
    storage_config = app_config['storage']
    pymysql_comm.initialize(app_home + os.sep + storage_config['database'])

    try:
        executor = CapacitateTaskExecutor(task_id, endpoint)
        executor.start()

    except Exception as e:
        logger.error("task start error: {}", traceback.format_exc())
