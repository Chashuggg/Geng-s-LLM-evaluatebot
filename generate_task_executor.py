# coding=utf-8
import argparse
import glob
import json
import os
import threading
import traceback
from loguru import logger
from app import config
from app.processor.generate_task_processor import GenerateTaskProcessor
from db.generate_task import GenerateTaskDao
from lib.mysql import pymysql_comm

class GenerateTaskExecutor(object):
    def __init__(self, task_id, endpoint):
        self.task_id = task_id
        self.processor = None
        self.endpoint = endpoint

    def start(self):
        json_file_path = None
        json_files = None
        prompt_json_files = None
        algorithm_executor= None
        alg_config = None
        prompt_name = None
        prompt_content = None
        algorithm_executor = None
        generate_task = GenerateTaskDao.find_by_task_id(self.task_id)
        logger.info("generate job starting {} {}", self.task_id, generate_task)

        # #服务设置
        app_executor_config = config.get_config()
        base_path = config.get_env('APP_HOME', '')

        dataset_conf = app_executor_config['generate_dataset']
        prompt_conf = app_executor_config['generate_prompt']
        dirs = base_path + dataset_conf['dir'] + os.sep + self.task_id
        prompt_dirs = base_path + prompt_conf['dir'] + os.sep + self.task_id

        algorithm_dirs = base_path + app_config['generate_algorithm']['dir'] + os.sep + task_id

        if os.path.exists(dirs):
            json_files = glob.glob(os.path.join(dirs, '*.json'))
        if os.path.exists(prompt_dirs):
            prompt_json_files = glob.glob(os.path.join(prompt_dirs, '*.json'))
        if os.path.exists(algorithm_dirs):
            algorithm_config = glob.glob(os.path.join(algorithm_dirs, '*.json'))
            with open(algorithm_config[0], 'r', encoding='utf-8') as json_file:
                alg_config = json.load(json_file)
            logger.info(f"generate_algorithm_dirs:{alg_config}")
            main_file_name = alg_config.get('main_name', {})
            logger.info(f"main_name:{main_file_name}")
            params = alg_config.get('hyper_params', {})
            logger.info(f"params:{params}")
            params_list = []
            for value in params.values():
                params_list.append(value)
            logger.info(f"params_list:{params_list}")
            algorithm_executor = {
                "name": task_id,
                "enabled": True,
                "type": "python",
                "python": {
                    "name": task_id,
                    "home": algorithm_dirs,
                    "path": main_file_name,
                    "clazz": "Attack",
                    "method": "get_transform_prompt",
                    "args": params_list
                }
            }

        if json_files:
            json_file_path = json_files[0]
        if prompt_json_files:  # 大模型
            llm_config_file_path = prompt_json_files[0]
            # 获取模型配置
            with open(llm_config_file_path, 'r', encoding='utf-8') as json_file:
                llm_config = json.load(json_file)
            logger.info(f"generate prompt:{llm_config}")
            prompt_name = llm_config.get('prompt_name', {})
            prompt_content = llm_config.get('prompt_content', {})

        executor_setting = {
            "endpoint": endpoint,
            "dataset_file_name": json_file_path,
            "prompt_name": prompt_name,
            "prompt_content": prompt_content,
            "algorithm_executor": algorithm_executor,
            "algorithm_name": alg_config.get('algorithm_name', {}) if alg_config else None
        }
        self.processor = GenerateTaskProcessor(self.task_id, executor_setting)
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
    logger.info("generate executor startup with {} mode", app_mode)
    config.load(app_home, app_mode)
    app_config = config.get_config()
    logger.info("generate executor config is {}", app_config)

    # 初始化DB连接信息
    storage_config = app_config['storage']
    pymysql_comm.initialize(app_home + os.sep + storage_config['database'])

    try:
        executor = GenerateTaskExecutor(task_id, endpoint)
        executor.start()

    except Exception as e:
        logger.error("generate task start error: {}", traceback.format_exc())
