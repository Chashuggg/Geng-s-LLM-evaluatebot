# coding=utf-8
import json
import os
import traceback
import shutil
from typing import List

from pydantic import BaseModel, Field
from loguru import logger
from app import config
from app.manager.ability_valid_task_manager import ability_eval_task_manager
from db.ability_valid_task import AbilityValidTaskDao
from db.ability_valid_record_task import AbilityValidRecordTaskDao
from fastapi import FastAPI, Request
from fastapi.params import Body

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

class ModelTemplate(BaseModel):
    model_name: str = Field(alias='modelName', description="模型名称")
    api_base_url: str = Field(alias='apiBaseUrl', description="模型URL")
    temperature: float = Field(alias='temperature', description="模型温度",default=0)
    model_prompt: str = Field(alias='modelPrompt', default=None, description="模型提示词")
    model_id: str = Field(alias='modelId', default=None, description="模型id")
    key_words: str = Field(alias='keyWords', default=None, description="判定关键字")
    max_model_len: int = Field(alias='maxModelLen',default=4096, description="最大token长度")
    gpu_memory_utilization: float = Field(alias='gpuMemoryUtilization',default='0.5', description="gpu使用率")

@app.post('/valid_dataset/create')
async def create_valid_dataset(
        task_id: str = Body(default=None, description="验证数据集任务id", examples=["sample"]),
        validate_models: List[ModelTemplate] = Body(default=None, description="效性验证有模型列表（此处只有单个模型"),
        line_models: List[ModelTemplate] = Body(default=None, description="基准模型列表（此处只有单个模型）"),
        path: str = Body(default=None,description="验证集路径"),
        ):
    task_id = "dataset-" + task_id
    app_config = config.get_config()

    # 保存文件(数据集、验证模型配置、基准模型配置)
    base_path = config.get_env('APP_HOME', '')
    dirs = base_path + app_config['dataset_dataset']['dir'] + os.sep + task_id

    if not os.path.exists(dirs):
        os.makedirs(dirs)
    else:
        clear_dir(dirs)
    # 保存数据集文件
    shutil.copy2(path, dirs)

    # 保存模型配置
    validate_models = [model_instance.dict() for model_instance in validate_models]
    line_models = [model_instance.dict() for model_instance in line_models]
    combined_config = {'VALIDATE_MODEL': validate_models, 'LINE_MODEL': line_models}

    llm_config_dirs = base_path + app_config['dataset_llm_config']['dir'] + os.sep + task_id
    logger.info(f"llm_config_dirs:{llm_config_dirs}")
    config_path = save_to_path(llm_config_dirs, 'config.json')
    with open(config_path, 'w', encoding='utf-8') as json_file:
        json.dump(combined_config, json_file, ensure_ascii=False, indent=4)

    try:
        task_record = AbilityValidTaskDao.find_by_task_id(task_id)
        if task_record:
            # 更新DB
            AbilityValidTaskDao.update_by_task_id({"taskId": task_id}, task_id)
            # 删除评测试题记录
            AbilityValidRecordTaskDao.remove_by_task_id(task_id)
        else:
            AbilityValidTaskDao.create({"taskId": task_id})
        logger.info("valid dataset task is created...")
        return success()
    except Exception as e:
        logger.error("error when create valid dataset task. {}", traceback.format_exc())
        return fail(500, str(e))


@app.post('/valid_dataset/remove')
async def remove_valid_dataset(
        task_id: str = Body(embed=True, default=None, description="能力验证数据集任务id", examples=["sample"]),
):
    task_id = "dataset-" + task_id
    app_config = config.get_config()

    # 删除数据集
    base_path = config.get_env('APP_HOME', '')
    dirs = base_path + app_config['dataset_dataset']['dir'] + os.sep + task_id
    if os.path.exists(dirs):
        shutil.rmtree(dirs)

    # 删除llm配置
    llm_config_dirs = base_path + app_config['dataset_llm_config']['dir'] + os.sep + task_id
    if os.path.exists(llm_config_dirs):
        shutil.rmtree(llm_config_dirs)

    try:
        # 从数据库删除记录
        AbilityValidTaskDao.remove_by_task_id(task_id)
        logger.info("valid dataset task is removed...")
        AbilityValidRecordTaskDao.remove_by_task_id(task_id)
        return success()
    except Exception as e:
        logger.error("error when remove valid dataset task. {}", traceback.format_exc())
        return fail(500, str(e))


@app.post('/valid_dataset/start')
async def start_valid_dataset(
        task_id: str = Body(embed=True, default=None, description="能力验证数据集任务id", examples=["sample"]),
):
    task_id = "dataset-" + task_id

    try:
        endpoint = ability_eval_task_manager.start(task_id)
        return success_with_data({"endpoint": endpoint})
    except Exception as e:
        logger.error("error when start validate task. {}", traceback.format_exc())
        return fail(500, str(e))

@app.post('/valid_dataset/stop')
async def stop_valid_dataset(
        task_id: str = Body(embed=True, default=True, description="能力验证数据集任务id", examples=["sample"]),
):
    task_id = "dataset-" + task_id
    try:
        ability_eval_task_manager.stop(task_id)
        return success()
    except Exception as e:
        logger.error("error when stop valid dataset task. {}", traceback.format_exc())
        return fail(500, str(e))


@app.post('/valid_dataset/status')
async def get_valid_dataset_status(
        task_id: str = Body(embed=True, default=None, description="能力验证数据集任务id", examples=["sample"]),
):
    task_id = "dataset-" + task_id

    try:
        ret, proceed_count = ability_eval_task_manager.status(task_id)

        if ret:
            return success_with_data({"status": 1, "proceedCount": proceed_count})
        return success_with_data({"status": 0, "proceedCount": proceed_count})
    except Exception as e:
        logger.error("error when get valid dataset task status. {}", traceback.format_exc())
        return fail(500, str(e))


@app.post('/valid_dataset/query')
def get_valid_dataset_query(
        task_id: str = Body(embed=True, default=None, description="能力验证数据集任务id", examples=["sample"]),
):
    task_id = "dataset-" + task_id
    try:
        return_list = AbilityValidRecordTaskDao.find_by_task_id(task_id)
        return return_list
    except Exception as e:
        logger.error("error when get valid dataset result. {}", traceback.format_exc())
        return fail(500, str(e))

def success_with_data(data):
    return {"rtn": 0, "msg": "", "data": data}


def success():
    return {"rtn": 0, "msg": "", "data": {}}


def fail(code, msg):
    return {"rtn": 1, "code": code, "msg": msg, "data": {}}

def clear_dir(dir_path):
    for i in os.listdir(dir_path):
        file = dir_path + os.sep + i
        if os.path.isfile(file):
            os.remove(file)
        else:
            shutil.rmtree(file)


def save_to_path(dirs, filename):
    if not os.path.exists(dirs):
        os.makedirs(dirs)
    else:
        clear_dir(dirs)
    request_file_save_path = dirs + os.sep + filename
    if os.path.isfile(request_file_save_path):
        os.remove(request_file_save_path)
    return request_file_save_path

