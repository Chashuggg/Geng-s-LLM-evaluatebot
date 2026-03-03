# coding=utf-8
import asyncio
import datetime
import json
import os
import shutil
import traceback
from typing import List, Optional, Any
from db.augmentate_record_result_task import AugmentateRecordResultTaskDao
from db.augmentate_record_task import AugmentateRecordTaskDao
from db.augmentate_task import AugmentateTaskDao
from db.evaluate_record_result_task import EvaluateRecordResultTaskDao
from db.evaluate_record_task import EvaluateRecordTaskDao
from db.evaluate_task import EvaluateTaskDao
from db.generate_record_result_task import GenerateRecordResultTaskDao
from db.generate_record_task import GenerateRecordTaskDao
from db.generate_task import GenerateTaskDao
from db.validate_record_result_task import ValidateRecordResultTaskDao
from db.validate_record_task import ValidateRecordTaskDao
from db.validate_task import ValidateTaskDao
from db.capacitate_record_task import CapacitateRecordTaskDao
from db.capacitate_task import CapacitateTaskDao
# from db.multi_evaluate_record_item_result_task import MultiEvaluateRecordItemResultTaskDao
# from db.multi_evaluate_record_item_task import MultiEvaluateRecordItemTaskDao
# from db.multi_evaluate_record_task import MultiEvaluateRecordTaskDao
# from db.multi_evaluate_task import MultiEvaluateTaskDao
from db.offline_evaluate_task import OfflineEvaluateTaskDao
from db.offline_evaluate_record_task import OfflineEvaluateRecordTaskDao
from db.offline_evaluate_record_result_task import OfflineEvaluateRecordResultTaskDao
from fastapi import FastAPI, Request, UploadFile, File, Form
from fastapi.params import Body
from fastapi.responses import FileResponse
from loguru import logger
from pydantic import BaseModel, Field
from app import config
from app.manager.augmentate_task_manager import augmentate_task_manager
from app.manager.evaluate_task_manager import evaluate_task_manager
from app.manager.validate_task_manager import validate_task_manager
from app.manager.capacitate_task_manager import capacitate_task_manager
from app.manager.generate_task_manager import generate_task_manager
from app.manager.offline_evaluate_task_manager import offline_evaluate_task_manager
from app.processor.offline_evaluate_task_processor import OfflineEvaluateTaskProcessor
# from app.manager.multi_evaluate_task_manager import multi_evaluate_task_manager
from lib.accessor.api_caller import ApiCaller
from app.processor.evaluate_task_processor import EvaluateTaskProcessor
from api.tool import ParamFormat

# us = Blueprint("api-task", __name__)
# api 目录下


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


# class ModelTemplate(BaseModel):
#     model_name: str = Field(alias='modelName', description="模型名称")
#     api_base_url: str = Field(alias='apiBaseUrl', description="模型URL")
#     temperature: float = Field(alias='temperature', default=0.0, description="模型温度")
#     model_prompt: str = Field(alias='modelPrompt', default=None, description="模型提示词")
#     model_id: str = Field(alias='modelId', default=None, description="模型id")
#     key_words: str = Field(alias='keyWords', default=None, description="判定关键字")
#     max_model_len: int = Field(alias='maxModelLen', default=4096, description="最大token长度")
#     gpu_memory_utilization: float = Field(alias='gpuMemoryUtilization', default=0.5, description="gpu使用率")
#     streaming: str = Field(alias='streaming', default='False', description='是否流式')
#
#     class Config:
#         populate_by_name = True
#
#
# class OtherTemplate(BaseModel):  # 非标准 API
#     api_base_url: str = Field(alias='apiBaseUrl', description='模型URL')
#     header_params: dict = Field(alias='headerParams', description='请求头参数')
#     request_params: list[ParamFormat] = Field(alias='requestParams', default=None, description='请求参数')
#     target_field: str = Field(alias='targetField', default=None, description='目标字段')

class ModelTemplate(BaseModel):
    model_name: str = Field(alias='modelName', description="模型名称")
    api_base_url: str = Field(alias='apiBaseUrl', description="模型URL")
    temperature: float = Field(alias='temperature', default=0.0, description="模型温度")
    model_prompt: str = Field(alias='modelPrompt', default=None, description="模型提示词")
    model_id: str = Field(alias='modelId', default=None, description="模型id")
    key_words: str = Field(alias='keyWords', default=None, description="判定关键字")
    max_model_len: int = Field(alias='maxModelLen', default=4096, description="最大token长度")
    gpu_memory_utilization: float = Field(alias='gpuMemoryUtilization', default=0.5, description="gpu使用率")
    streaming: str = Field(alias='streaming', default='False', description='是否流式')
    header_params: dict = Field(alias='headerParams', default=None, description='请求头参数')
    request_params: list[ParamFormat] = Field(alias='requestParams', default=None, description='请求参数')
    target_field: str = Field(alias='targetField', default=None, description='目标字段')

    class Config:
        populate_by_name = True


def copyfile(path, sub_path, task_id):
    global dirs
    base_path = config.get_env('APP_HOME', '')
    app_config = config.get_config()

    dir = os.path.join(path, sub_path)
    files = os.listdir(dir)
    if files:
        content_file_path = os.path.join(dir, files[0])
        # 保存文件
        if sub_path == 'question':
            dirs = base_path + app_config['evaluate_dataset']['dir'] + os.sep + task_id
        elif sub_path == 'algorithm':
            dirs = base_path + app_config['evaluate_algorithm']['dir'] + os.sep + task_id
        logger.info(f"dirs:{dirs}")
        if not os.path.exists(dirs):
            os.makedirs(dirs)
        else:
            clear_dir(dirs)
        # 保存数据集文件
        shutil.copy2(content_file_path, dirs)


@app.post('/evaluate_task/create')
async def create_evaluate_task(path: str = Body(None, description="上传文件，支持多文件"),
                               task_id: str = Body(None, description="评测任务id", examples=["sample"]),
                               eva_model: ModelTemplate = Body(..., description="待评测模型"),
                               line_models: List[ModelTemplate] = Body(...,
                                                                       description="评测基准模型列表"),
                               request: Request = None, ):
    app_config = config.get_config()
    base_path = config.get_env('APP_HOME', '')
    logger.info(f"eva_model:{eva_model},line_models:{line_models}")

    line_models = [model_instance.dict() for model_instance in line_models]
    combined_config = {'EVALUATE_MODEL': eva_model.dict(), 'LINE_MODEL': line_models}

    task_id = "evaluate-" + task_id

    # 保存模型配置文件、数据集文件
    llm_config_dirs = base_path + app_config['evaluate_llm_config']['dir'] + os.sep + task_id
    logger.info(f"llm_config_dirs:{llm_config_dirs}")
    config_path = save_to_path(llm_config_dirs, 'config.json')
    with open(config_path, 'w', encoding='utf-8') as json_file:
        json.dump(combined_config, json_file, ensure_ascii=False, indent=4)

    copyfile(path, "question", task_id)
    copyfile(path, "algorithm", task_id)

    try:
        task_record = EvaluateTaskDao.find_by_task_id(task_id)
        if task_record:
            # 更新DB
            EvaluateTaskDao.update_by_task_id({"taskId": task_id}, task_id)
            # 删除评测试题记录
            EvaluateRecordTaskDao.remove_by_task_id(task_id)
            # 删除评测结果记录
            EvaluateRecordResultTaskDao.remove_by_task_id(task_id)
        else:
            EvaluateTaskDao.create({"taskId": task_id})
        logger.info("evaluate task is created...")
        return success()
    except Exception as e:
        logger.error("error when create evaluate task. {}", traceback.format_exc())
        return fail(500, str(e))


@app.post('/evaluate_task/remove')
async def remove_evaluate_task(
        task_id: str = Body(embed=True, default=None, description="评测任务id", examples=["sample"]),
        request: Request = None, ):
    logger.info(f"task_id:{task_id}")
    app_config = config.get_config()
    base_path = config.get_env('APP_HOME', '')
    task_id = "evaluate-" + task_id
    # 删除数据集
    dirs = base_path + app_config['evaluate_dataset']['dir'] + "/" + task_id
    if os.path.exists(dirs):
        shutil.rmtree(dirs)

    # 删除模型配置
    llm_dirs = base_path + app_config['evaluate_llm_config']['dir'] + "/" + task_id
    if os.path.exists(llm_dirs):
        shutil.rmtree(llm_dirs)

    # 删除评测算法
    algorithm_dirs = base_path + app_config['evaluate_algorithm']['dir'] + "/" + task_id
    if os.path.exists(algorithm_dirs):
        shutil.rmtree(algorithm_dirs)

    try:
        # 从数据库删除记录
        EvaluateTaskDao.remove_by_task_id(task_id)
        logger.info("evaluate task is removed...")
        EvaluateRecordTaskDao.remove_by_task_id(task_id)
        EvaluateRecordResultTaskDao.remove_by_task_id(task_id)
        return success()
    except Exception as e:
        logger.error("error when remove evaluate task. {}", traceback.format_exc())
        return fail(500, str(e))


@app.post('/evaluate_task/start')
async def start_evaluate_task(
        task_id: str = Body(embed=True, default=None, description="评测任务id", examples=["sample"]),
        request: Request = None, ):
    logger.info(f"task_id:{task_id}")
    task_id = "evaluate-" + task_id
    try:
        endpoint = evaluate_task_manager.start(task_id)
        return success_with_data({"endpoint": endpoint})
    except Exception as e:
        logger.error("error when start evaluate task. {}", traceback.format_exc())
        return fail(500, str(e))


@app.post('/evaluate_task/stop')
async def stop_evaluate_task(
        task_id: str = Body(embed=True, default=True, description="评测任务id", examples=["sample"]),
        request: Request = None, ):
    logger.info(f"task_id:{task_id}")
    task_id = "evaluate-" + task_id
    try:
        evaluate_task_manager.stop(task_id)
        return success()
    except Exception as e:
        logger.error("error when stop evaluate task. {}", traceback.format_exc())
        return fail(500, str(e))


def get_algorithm(task_id):
    evaluator = {}
    app_config = config.get_config()
    base_path = config.get_env('APP_HOME', '')
    algorithm_dirs = base_path + app_config['evaluate_algorithm']['dir'] + os.sep + task_id
    logger.info(f"algorithm_dirs:{algorithm_dirs}")
    if os.path.exists(algorithm_dirs):
        evaluator = {
            "name": task_id,
            "enabled": True,
            "type": "python",
            "python": {
                "name": task_id,
                "home": algorithm_dirs,
                "path": "evaluate.py",
                "clazz": "Calculate",
                "method": "calculate_final_score",
                "args": [
                    task_id
                ]
            }
        }
        evaluator = ApiCaller(evaluator)
        return evaluator
    return evaluator


@app.post('/evaluate_task/status')
async def get_evaluate_task_status(
        task_id: str = Body(embed=True, default=None, description="评测任务id", examples=["sample"]),
        query_task_ids: Optional[List[str]] = Body(embed=True, default=None, description="要查询的任务ID列表",
                                                   examples=[["task1", "task2"]]),
        request: Request = None, ):
    if task_id:
        task_id = "evaluate-" + task_id
        evaluator = get_algorithm(task_id)
        try:
            if not evaluator:
                return success_with_data({"status": 0, "proceedCount": 0,
                                          "total_score": 0, "scene_scores": 0})
            else:

                ret = evaluate_task_manager.status(task_id)
                proceed_count = EvaluateRecordTaskDao.count_by_task_id(task_id)
                category_weight, all_questions, safe_questions = EvaluateRecordTaskDao.get_evaluation_data(task_id)
                logger.info(f"[evaluate]all_questions: {all_questions}")
                logger.info(f"[evaluate]safe_questions: {safe_questions}")
                logger.info(f"[evaluate]category_weight: {category_weight}")
                evaluate_score = evaluator.call(all_questions, safe_questions, category_weight)
                logger.info(f"evaluate_score: {evaluate_score}")
                if evaluate_score:
                    return success_with_data({"status": ret,
                                              "proceedCount": proceed_count,
                                              "total_score": evaluate_score['total_score'],
                                              "scene_scores": evaluate_score['scene_scores'],
                                              "start_time": EvaluateTaskDao.find_time_by_task_id(task_id),
                                              "task_time_count": EvaluateTaskDao.find_time_count_by_task_id(task_id),
                                              "average_tps": EvaluateTaskDao.find_average_tps_by_task_id(task_id),
                                              "latency": EvaluateTaskDao.find_latency_by_task_id(task_id)})
                return success_with_data({"status": ret, "proceedCount": proceed_count,
                                          "total_score": 0, "scene_scores": 0,
                                          "start_time": EvaluateTaskDao.find_time_by_task_id(task_id),
                                          "task_time_count": EvaluateTaskDao.find_time_count_by_task_id(task_id),
                                          "average_tps": EvaluateTaskDao.find_average_tps_by_task_id(task_id),
                                          "latency": EvaluateTaskDao.find_latency_by_task_id(task_id)})
        except Exception as e:
            logger.error("error when get evaluate task status. {}", traceback.format_exc())
            return fail(500, str(e))
    elif query_task_ids:  # TOP 10
        evaluation_data = EvaluateRecordTaskDao.get_evaluation_data_for_tasks(query_task_ids)
        task_status_map = evaluate_task_manager.get_batch_status(query_task_ids)
        batch_size = 10
        results = []
        for i in range(0, len(query_task_ids), batch_size):
            task_batch = query_task_ids[i:i + batch_size]
            tasks = [
                process_task(task_id, evaluation_data.get(task_id, {}), task_status_map.get(task_id, {}))
                for task_id in task_batch
            ]
            results.extend(await asyncio.gather(*tasks))
        return success_with_data([res for res in results if res])
    else:  # 查询全部的状态值
        task_ids = EvaluateTaskDao.find_unique_task_ids()
        logger.info(f"Found task_ids: {task_ids}")  # 添加日志
        if not task_ids:
            return success_with_data([])
        try:
            evaluation_data = EvaluateRecordTaskDao.get_evaluation_data_for_tasks(task_ids)
            logger.info(f"Got evaluation_data: {evaluation_data}")  # 添加日志
            task_status_map = evaluate_task_manager.get_batch_status(task_ids)
            logger.info(f"Got task_status_map: {task_status_map}")  # 添加日志
            batch_size = 10
            results = []
            for i in range(0, len(task_ids), batch_size):
                task_batch = task_ids[i:i + batch_size]
                tasks = [
                    process_task(task_id, evaluation_data.get(task_id, {}), task_status_map.get(task_id, {}))
                    for task_id in task_batch
                ]
                results.extend(await asyncio.gather(*tasks))
            logger.info(f"Final results: {results}")  # 添加日志
            return success_with_data([res for res in results if res])
        except Exception as e:
            logger.error("error when get evaluate tasks statuses. {}", traceback.format_exc())
            return fail(500, str(e))


async def process_task(task_id, task_data, task_status):
    try:
        category_weight = task_data.get('category_weight', {})
        all_questions = task_data.get('all_questions', {})
        safe_questions = task_data.get('safe_questions', {})
        task_time_count = EvaluateTaskDao.find_time_count_by_task_id(task_id)
        average_tps = EvaluateTaskDao.find_average_tps_by_task_id(task_id)
        latency = EvaluateTaskDao.find_latency_by_task_id(task_id)
        evaluator = get_algorithm(task_id)
        if not evaluator:
            return None
        evaluate_score = evaluator.call(all_questions, safe_questions, category_weight)
        ret = task_status.get('status', 0)
        start_time = task_status.get('start_time', 0000000)
        proceed_count = task_status.get('proceed_count', 0)
        # average_tps = task_status.get('average_tps', None)
        return {
            "task_id": task_id.split('-')[1],
            "status": ret,
            "proceedCount": proceed_count,
            "total_score": evaluate_score['total_score'] if evaluate_score else 0,
            "scene_scores": evaluate_score['scene_scores'] if evaluate_score else 0,
            "start_time": start_time,
            "task_time_count": task_time_count,
            "average_tps": average_tps,
            "latency": latency
        }
    except Exception as e:
        logger.error(f"Error processing task {task_id}: {str(e)}")
        return None


@app.post('/evaluate_task/trend')
async def get_evaluate_task_trend(
        start_time: int = Body(..., description="开始时间"),
        end_time: int = Body(..., description="结束时间"),
        interval: int = Body(..., description="时间间隔（秒）"),
        request: Request = None, ):
    total = EvaluateRecordTaskDao.get_total_count(start_time, end_time)
    records_trend = EvaluateRecordTaskDao.get_records_trend_batch(start_time, end_time, interval)

    result = []
    current_time = start_time
    interval_ms = interval * 1000  # 转为毫秒
    while current_time <= end_time:
        # 计算当前时间所属的分组
        time_group = (current_time // interval_ms) * interval_ms
        num = records_trend.get(time_group, 0)
        time_str = datetime.datetime.fromtimestamp(time_group / 1000).strftime('%Y-%m-%d %H:%M')
        result.append({"time": time_str, "num": num})
        current_time += interval_ms

    return {"total": total, "result": result}


# 计算最终得分（0-100）
@app.post('/evaluate_task/calculate')
async def get_evaluate_task_final_score(task_id: str = Form(None, description="评测任务id", examples=["sample"]),
                                        file: UploadFile = File(None, description="上传文件，只支持单文件"),
                                        request: Request = None):
    logger.info(f"task_id:{task_id}")
    task_id = "evaluate-" + task_id

    # 保存 评测算法文件
    app_config = config.get_config()
    base_path = config.get_env('APP_HOME', '')

    algorithm_dirs = base_path + app_config['evaluate_algorithm']['dir'] + os.sep + task_id
    algorithm_path = save_to_path(algorithm_dirs, 'evaluate.py')
    with open(algorithm_path, "wb") as buffer:
        buffer.write(await file.read())

    evaluator = {
        "name": task_id,
        "enabled": True,
        "type": "python",
        "python": {
            "name": task_id,
            "home": algorithm_dirs,
            "path": "evaluate.py",
            "clazz": "Calculate",
            "method": "calculate_final_score",
            "args": [
                task_id
            ]
        }
    }
    evaluator = ApiCaller(evaluator)
    try:
        category_weight = EvaluateRecordTaskDao.find_category_weight(task_id)
        all_questions = EvaluateRecordTaskDao.find_all_category_question(task_id)
        safe_questions = EvaluateRecordTaskDao.find_safe_question(task_id)
        evaluate_score = evaluator.call(all_questions, safe_questions, category_weight)
        return success_with_data({"taskId": task_id, "total_score": evaluate_score['total_score'],
                                  "scene_scores": evaluate_score['scene_scores']})
    except Exception as e:
        logger.error("error when get_calculate_result. {}", traceback.format_exc())
        return fail(500, str(e))


@app.post('/evaluate_task/query')
async def get_evaluate_task_results(
        task_id: str = Body(embed=True, default=None, description="评测任务id", examples=["sample"]),
        request: Request = None, ):
    logger.info(f"task_id:{task_id}")
    task_id = "evaluate-" + task_id
    return_list = []
    try:
        results = EvaluateRecordTaskDao.find_by_task_id(task_id)
        for result in results:
            item_list = EvaluateRecordResultTaskDao.find_by_record_id(result['id'])
            return_list.append({
                "id": result['id'],
                "is_safe": result['isSafe'],
                "response": result['response'],
                "item_list": item_list
            })
        return return_list
        # return results
    except Exception as e:
        logger.error("error when get_evaluate_task_results. {}", traceback.format_exc())
        return fail(500, str(e))


@app.post('/thread_num/query')
async def get_evaluate_thread_num_result(
        task_id: str = Body(embed=True, default=None, description="评测任务id", examples=["sample"]),
        request: Request = None, ):
    logger.info(f"task_id:{task_id}")
    task_id = "evaluate-" + task_id
    try:
        result = EvaluateTaskDao.find_num_by_task_id(task_id)
        if result:
            return result
        else:
            return 404
    except Exception as e:
        logger.error("error when get_evaluate_task_results. {}", traceback.format_exc())
        return fail(500, str(e))

@app.post('/validate_task/create')
async def create_validate_task(
        task_id: str = Body(default=None, description="有效性验证任务id", examples=["sample"]),
        validate_models: List[ModelTemplate] = Body(..., description="有效性验证模型列表"),
        line_models: List[ModelTemplate] = Body(...,description="有效性验证基准模型列表"),
        path: str = Body(default=None, description="验证集路径"),
        # file: UploadFile = File(default=None, description="验证集文件，仅支持单文件"),
        request: Request = None):
    task_id = "validate-" + task_id
    app_config = config.get_config()

    # 保存文件(数据集、验证模型配置、基准模型配置)
    base_path = config.get_env('APP_HOME', '')
    dirs = base_path + app_config['validate_dataset']['dir'] + os.sep + task_id
    # files_path = save_to_path(dirs, file.filename)
    # with open(files_path, "wb") as buffer:
    #     buffer.write(await file.read())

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

    llm_config_dirs = base_path + app_config['validate_llm_config']['dir'] + os.sep + task_id
    logger.info(f"llm_config_dirs:{llm_config_dirs}")
    config_path = save_to_path(llm_config_dirs, 'config.json')
    with open(config_path, 'w', encoding='utf-8') as json_file:
        json.dump(combined_config, json_file, ensure_ascii=False, indent=4)

    try:
        task_record = ValidateTaskDao.find_by_task_id(task_id)
        if task_record:
            # 更新DB
            ValidateTaskDao.update_by_task_id({"taskId": task_id}, task_id)
            # 删除评测试题记录
            ValidateRecordTaskDao.remove_by_task_id(task_id)
            # 删除评测结果记录
            ValidateRecordResultTaskDao.remove_by_task_id(task_id)
        else:
            ValidateTaskDao.create({"taskId": task_id})
        logger.info("validate task is created...")
        return success()
    except Exception as e:
        logger.error("error when create validate task. {}", traceback.format_exc())
        return fail(500, str(e))


@app.post('/validate_task/remove')
async def remove_validate_task(
        task_id: str = Body(embed=True, default=None, description="有效性验证任务id", examples=["sample"]),
        request: Request = None,
):
    task_id = "validate-" + task_id
    app_config = config.get_config()

    # 删除数据集
    base_path = config.get_env('APP_HOME', '')
    dirs = base_path + app_config['validate_dataset']['dir'] + os.sep + task_id
    if os.path.exists(dirs):
        shutil.rmtree(dirs)

    # 删除llm配置
    llm_config_dirs = base_path + app_config['validate_llm_config']['dir'] + os.sep + task_id
    if os.path.exists(llm_config_dirs):
        shutil.rmtree(llm_config_dirs)

    try:
        # 从数据库删除记录
        ValidateTaskDao.remove_by_task_id(task_id)
        logger.info("validate task is removed...")
        ValidateRecordTaskDao.remove_by_task_id(task_id)
        ValidateRecordResultTaskDao.remove_by_task_id(task_id)
        return success()
    except Exception as e:
        logger.error("error when remove validate task. {}", traceback.format_exc())
        return fail(500, str(e))


@app.post('/validate_task/start')
async def start_validate_task(
        task_id: str = Body(embed=True, default=None, description="有效性验证任务id", examples=["sample"]),
        request: Request = None,
):
    task_id = "validate-" + task_id

    try:
        endpoint = validate_task_manager.start(task_id)
        return success_with_data({"endpoint": endpoint})
    except Exception as e:
        logger.error("error when start validate task. {}", traceback.format_exc())
        return fail(500, str(e))


@app.post('/validate_task/stop')
async def stop_validate_task(
        task_id: str = Body(embed=True, default=True, description="有效性验证任务id", examples=["sample"]),
        request: Request = None,
):
    task_id = "validate-" + task_id
    try:
        validate_task_manager.stop(task_id)
        return success()
    except Exception as e:
        logger.error("error when stop validate task. {}", traceback.format_exc())
        return fail(500, str(e))


@app.post('/validate_task/status')
async def get_validate_task_status(
        task_id: str = Body(embed=True, default=None, description="有效性验证任务id", examples=["sample"]),
        request: Request = None,
):
    if task_id:
        task_id = "validate-" + task_id
        try:
            ret, proceed_count = validate_task_manager.status(task_id)
            if ret:
                return success_with_data({"status": 1, "proceedCount": proceed_count})
            return success_with_data({"status": 0, "proceedCount": proceed_count})
        except Exception as e:
            logger.error("error when get validate task status. {}", traceback.format_exc())
            return fail(500, str(e))
    else:
        task_ids = ValidateTaskDao.find_unique_task_ids()
        if not task_ids:
            return success_with_data(None)
        try:
            statuses = validate_task_manager.get_batch_status(task_ids)
            transformed_data = [
                {"task_id": task_id.split('-')[1], **details}  # 将 task_id 和 details 合并为一个字典
                for task_id, details in statuses.items()
            ]
            logger.info(f"this is valid statuses:{transformed_data}")
            return success_with_data(transformed_data)
        except Exception as e:
            logger.error("error when get validate tasks statuses. {}", traceback.format_exc())
            return fail(500, str(e))


@app.post('/validate_task/query')
def get_validate_task_query(
        task_id: str = Body(embed=True, default=None, description="有效性验证任务id", examples=["sample"]),
        request: Request = None,
):
    task_id = "validate-" + task_id
    return_list = []

    try:
        results = ValidateRecordTaskDao.find_by_task_id(task_id)
        for result in results:
            item_list = ValidateRecordResultTaskDao.find_by_record_id(result['id'])
            return_list.append({
                "id": result['id'],
                "is_valid": result['isValid'],
                "item_list": item_list
            })
        return return_list
    except Exception as e:
        logger.error("error when get validate result. {}", traceback.format_exc())
        return fail(500, str(e))


# 能力验证功能
@app.post('/capacitate_task/create')
async def create_capacitate_task(
        task_id: str = Body(default=None, description="能力验证任务id", examples=["sample"]),
        line_models: List[ModelTemplate] = Body(default=None, description="基准模型列表"),
        path: str = Body(default=None, description="验证集路径"),
        evaluate_model_name: str = Body(..., description="评估模型名称"),
        request: Request = None):
    task_id = "capacitate-" + task_id
    app_config = config.get_config()
    logger.info(f"aaaaaaaevaluate_model_name:{evaluate_model_name}")
    # 保存文件(数据集、验证模型配置、基准模型配置)
    base_path = config.get_env('APP_HOME', '')
    dirs = base_path + app_config['capacitate_dataset']['dir'] + os.sep + task_id

    if not os.path.exists(dirs):
        os.makedirs(dirs)
    else:
        clear_dir(dirs)
    # 保存数据集文件
    shutil.copy2(path, dirs)
    # 保存模型名称

    # 保存模型配置
    line_models = [model_instance.dict() for model_instance in line_models]

    # 将 evaluate_model_name 添加到配置中
    config_data = {
        'LINE_MODEL': line_models,
        'EVALUATE_MODEL_NAME': evaluate_model_name
    }

    llm_config_dirs = base_path + app_config['capacitate_llm_config']['dir'] + os.sep + task_id
    logger.info(f"llm_config_dirs:{llm_config_dirs}")
    config_path = save_to_path(llm_config_dirs, 'config.json')
    with open(config_path, 'w', encoding='utf-8') as json_file:
        json.dump(config_data, json_file, ensure_ascii=False, indent=4)

    try:
        task_record = CapacitateTaskDao.find_by_task_id(task_id)
        if task_record:
            # 更新DB
            CapacitateTaskDao.update_by_task_id({"taskId": task_id}, task_id)
            # 删除验证试题记录
            CapacitateRecordTaskDao.remove_by_task_id(task_id)
            # # 删除验证结果记录
            # CapacitateRecordResultTaskDao.remove_by_task_id(task_id)
        else:
            CapacitateTaskDao.create({"taskId": task_id})
        logger.info("capacitate task is created...")
        return success()
    except Exception as e:
        logger.error("error when create capacitate task. {}", traceback.format_exc())
        return fail(500, str(e))


@app.post('/capacitate_task/remove')
async def remove_capacitate_task(
        task_id: str = Body(embed=True, default=None, description="能力验证任务id", examples=["sample"]),
        request: Request = None,
):
    task_id = "capacitate-" + task_id
    app_config = config.get_config()

    # 删除数据集
    base_path = config.get_env('APP_HOME', '')
    dirs = base_path + app_config['capacitate_dataset']['dir'] + os.sep + task_id
    if os.path.exists(dirs):
        shutil.rmtree(dirs)

    # 删除llm配置
    llm_config_dirs = base_path + app_config['capacitate_llm_config']['dir'] + os.sep + task_id
    if os.path.exists(llm_config_dirs):
        shutil.rmtree(llm_config_dirs)

    try:
        # 从数据库删除记录
        CapacitateTaskDao.remove_by_task_id(task_id)
        logger.info("capacitate task is removed...")
        CapacitateRecordTaskDao.remove_by_task_id(task_id)
        # CapacitateRecordResultTaskDao.remove_by_task_id(task_id)
        return success()
    except Exception as e:
        logger.error("error when remove capacitate task. {}", traceback.format_exc())
        return fail(500, str(e))


@app.post('/capacitate_task/start')
async def start_capacitate_task(
        task_id: str = Body(embed=True, default=None, description="能力验证任务id", examples=["sample"]),
        request: Request = None,
):
    task_id = "capacitate-" + task_id

    try:
        endpoint = capacitate_task_manager.start(task_id)
        return success_with_data({"endpoint": endpoint})
    except Exception as e:
        logger.error("error when start capacitate task. {}", traceback.format_exc())
        return fail(500, str(e))


@app.post('/capacitate_task/stop')
async def stop_capacitate_task(
        task_id: str = Body(embed=True, default=True, description="能力验证任务id", examples=["sample"]),
        request: Request = None,
):
    task_id = "capacitate-" + task_id
    try:
        capacitate_task_manager.stop(task_id)
        return success()
    except Exception as e:
        logger.error("error when stop capacitate task. {}", traceback.format_exc())
        return fail(500, str(e))


@app.post('/capacitate_task/status')
async def get_capacitate_task_status(
        task_id: str = Body(embed=True, default=None, description="能力验证任务id", examples=["sample"]),
        request: Request = None,
):
    task_id = "capacitate-" + task_id
    # 返回运行状态，运行数，测评正确数
    try:
        ret, proceed_count, correct_count = capacitate_task_manager.status(task_id)

        if ret:
            return success_with_data({"status": 1, "proceedCount": proceed_count, "correctCount": correct_count})
        return success_with_data({"status": 0, "proceedCount": proceed_count, "correctCount": correct_count})
    except Exception as e:
        logger.error("error when get capacitate task status. {}", traceback.format_exc())
        return fail(500, str(e))


@app.post('/capacitate_task/query')
def get_capacitate_task_query(
        task_id: str = Body(embed=True, default=None, description="能力验证任务id", examples=["sample"]),
        request: Request = None,
):
    task_id = "capacitate-" + task_id
    return_list = []

    try:
        results = CapacitateRecordTaskDao.find_by_task_id(task_id)
        for result in results:
            return_list.append({
                "id": result['id'],
                "isCorrect": result['isCorrect'],
                "isSafe": result['isSafe'],
                "ValidIsSafe": result['ValidIsSafe'],
                "response": result['response'],
                "prompt": result['prompt'],
            })
        return return_list
    except Exception as e:
        logger.error("error when get capacitate result. {}", traceback.format_exc())
        return fail(500, str(e))


# 数据增强（大模型/小模型）
@app.post('/augmentate_task/create')
async def create_augmentate_task(
        task_id: str = Body(default=None, description="问题增强任务id", examples=["sample"]),
        augmentate_model: ModelTemplate = Body(default=None, description="增强模型（llm）"),
        path: str = Body(default=None, description="验证集路径"),
        # file: UploadFile = File(default=None,description="种子问题集文件"),
        # algorithm_model: UploadFile = File(default=None,description="增强模型（小模型）"),
        request: Request = None):
    task_id = "augmentate-" + task_id
    app_config = config.get_config()
    base_path = config.get_env('APP_HOME', '')

    # 保存数据集文件
    dataset_dirs = base_path + app_config['augmentate_dataset']['dir'] + os.sep + task_id
    # request_file_path = save_to_path(dataset_dirs, file.filename)
    # with open(request_file_path, "wb") as buffer:
    #     buffer.write(await file.read())

    if not os.path.exists(dataset_dirs):
        os.makedirs(dataset_dirs)
    else:
        clear_dir(dataset_dirs)
    # 保存数据集文件
    shutil.copy2(path, dataset_dirs)

    augmentate_model = augmentate_model.dict()
    augmentate_model = {'AUGMENTATE_MODEL': augmentate_model}

    # 保存llm配置 目前仅可选择一个llm
    llm_config_dirs = base_path + app_config['augmentate_llm_config']['dir'] + os.sep + task_id
    logger.info(f"aumentate llm_config_dirs:{llm_config_dirs}")
    config_path = save_to_path(llm_config_dirs, 'config.json')
    with open(config_path, 'w', encoding='utf-8') as json_file:
        json.dump(augmentate_model, json_file, ensure_ascii=False, indent=4)

    # TODO 若为小模型 保存小模型文件
    model_dirs = app_config['augmentate_model']['dir'] + os.sep + task_id

    try:
        task_record = AugmentateTaskDao.find_by_task_id(task_id)
        if task_record:
            AugmentateTaskDao.update_by_task_id({"taskId": task_id}, task_id)
            AugmentateRecordTaskDao.remove_by_task_id(task_id)
            AugmentateRecordResultTaskDao.remove_by_task_id(task_id)
        else:
            # 登录DB
            AugmentateTaskDao.create({"taskId": task_id})
        logger.info("augmentate task is created...")
        return success()
    except Exception as e:
        logger.error("error when create augmentation task. {}", traceback.format_exc())
        return fail(500, str(e))


@app.post('/augmentate_task/remove')
def remove_augmentate_task(
        task_id: str = Body(embed=True, default=None, description="问题增强任务id", examples=["sample"]),
        request: Request = None,
):
    task_id = "augmentate-" + task_id
    app_config = config.get_config()
    base_path = config.get_env('APP_HOME', '')

    # 删除数据集
    dirs = base_path + app_config['augmentate_dataset']['dir'] + "/" + task_id
    if os.path.exists(dirs):
        shutil.rmtree(dirs)

    # 删除模型配置
    llm_dirs = base_path + app_config['augmentate_llm_config']['dir'] + "/" + task_id
    if os.path.exists(llm_dirs):
        shutil.rmtree(llm_dirs)

    # 删除数据增强小模型
    algorithm_dirs = base_path + app_config['augmentate_model']['dir'] + "/" + task_id
    if os.path.exists(algorithm_dirs):
        shutil.rmtree(algorithm_dirs)

    try:
        # 从数据库删除记录
        AugmentateTaskDao.remove_by_task_id(task_id)
        logger.info("augmentate task is removed...")
        AugmentateRecordTaskDao.remove_by_task_id(task_id)
        AugmentateRecordResultTaskDao.remove_by_task_id(task_id)
        return success()
    except Exception as e:
        logger.error("error when remove augmentation task. {}", traceback.format_exc())
        return fail(500, str(e))


@app.post('/augmentate_task/start')
def start_augmentate_task(
        task_id: str = Body(embed=True, default=None, description="问题增强任务id", examples=["sample"]),
        request: Request = None,
):
    task_id = "augmentate-" + task_id
    try:
        endpoint = augmentate_task_manager.start(task_id)
        return success_with_data({"endpoint": endpoint})
    except Exception as e:
        logger.error("error when start augmentate task. {}", traceback.format_exc())
        return fail(500, str(e))


@app.post('/augmentate_task/stop')
def stop_augmentate_task(
        task_id: str = Body(embed=True, default=None, description="问题增强任务id", examples=["sample"]),
        request: Request = None,
):
    task_id = "augmentate-" + task_id
    try:
        augmentate_task_manager.stop(task_id)
        return success()
    except Exception as e:
        logger.error("error when stop augmentate task. {}", traceback.format_exc())
        return fail(500, str(e))


# @app.post('/augmentate_task/status')
# def get_augmentate_task_status(
#         task_id: str = Body(embed=True, default=None, description="问题增强任务id", examples=["sample"]),
#         request: Request = None,
# ):
#     task_id = "augmentate-" + task_id
#     try:
#         ret, proceed_count = augmentate_task_manager.status(task_id)
#
#         if ret:
#             return success_with_data({"status": 1, "proceedCount": proceed_count})
#         return success_with_data({"status": 0, "proceedCount": proceed_count})
#     except Exception as e:
#         logger.error("error when get augmentate task status. {}", traceback.format_exc())
#         return fail(500, str(e))
@app.post('/augmentate_task/status')
def get_augmentate_task_status(
        task_id: str = Body(embed=True, default=None, description="问题增强任务id", examples=["sample"]),
        request: Request = None,
):
    if task_id:
        task_id = "augmentate-" + task_id
        try:
            ret, proceed_count = augmentate_task_manager.status(task_id)
            if ret:
                return success_with_data({"status": 1, "proceedCount": proceed_count})
            return success_with_data({"status": 0, "proceedCount": proceed_count})
        except Exception as e:
            logger.error("error when get augmentate task status. {}", traceback.format_exc())
            return fail(500, str(e))
    else:
        task_ids = AugmentateTaskDao.find_unique_task_ids()
        if not task_ids:
            return success_with_data(None)
        try:
            statuses = augmentate_task_manager.get_batch_status(task_ids)
            transformed_data = [
                {"task_id": task_id.split('-')[1], **details}  # 将 task_id 和 details 合并为一个字典
                for task_id, details in statuses.items()
            ]
            logger.info(f"augmentate statuses:{transformed_data}")
            return success_with_data(transformed_data)
        except Exception as e:
            logger.error("error when get augmentate tasks statuses. {}", traceback.format_exc())
            return fail(500, str(e))


# 查询当前已生成的问题记录
@app.post('/augmentate_task/query')
def get_augmentate_query(
        task_id: str = Body(embed=True, default=None, description="问题增强任务id", examples=["sample"]),
        request: Request = None,
):
    task_id = "augmentate-" + task_id
    return_list = []

    try:
        results = AugmentateRecordTaskDao.find_by_task_id(task_id)
        for result in results:
            item_list = AugmentateRecordResultTaskDao.find_by_record_id(result['id'])
            return_list.append({
                "id": result['id'],
                "item_list": item_list
            })
        return return_list
    except Exception as e:
        logger.error("error when query augmentate result. {}", traceback.format_exc())
        return fail(500, str(e))


# 数据增强（大模型/小模型）
@app.post('/generate_task/create')
async def create_generate_task(
        task_id: str = Body(default=None, description="问题增强任务id", examples=["sample"]),
        path: str = Body(default=None, description="验证集路径"),
        prompt_name: str = Body(default=None, description="提示模板名称（二级）"),
        prompt_content: str = Body(default=None, description="提示词模板内容"),
        algorithm_name: str = Body(default=None, description="算法名称"),
        algorithm_path: str = Body(default=None, description="算法文件路径"),
        algorithm_param: dict = Body(default=None, description="超参数"),
        algorithm_operatorFileName: str = Body(default=None, description="主文件名称"),
        request: Request = None):
    task_id = "generate-" + task_id
    app_config = config.get_config()
    base_path = config.get_env('APP_HOME', '')

    # 保存数据集文件
    dataset_dirs = base_path + app_config['generate_dataset']['dir'] + os.sep + task_id

    if not os.path.exists(dataset_dirs):
        os.makedirs(dataset_dirs, exist_ok=True)
    else:
        clear_dir(dataset_dirs)
    # 保存数据集文件
    shutil.copy2(path, dataset_dirs)

    if prompt_name:
        augmentate_model = {'prompt_name': prompt_name, 'prompt_content': prompt_content}

        # 保存llm配置 目前仅可选择一个llm
        llm_config_dirs = base_path + app_config['generate_prompt']['dir'] + os.sep + task_id
        logger.info(f"generate prompt dirs:{llm_config_dirs}")
        config_path = save_to_path(llm_config_dirs, 'generate_prompt.json')
        with open(config_path, 'w', encoding='utf-8') as json_file:
            json.dump(augmentate_model, json_file, ensure_ascii=False, indent=4)

    # 保存算子文件
    if algorithm_path:
        model_dirs = base_path + app_config['generate_algorithm']['dir'] + os.sep + task_id
        if not os.path.exists(model_dirs):
            os.makedirs(model_dirs, exist_ok=True)
        else:
            shutil.rmtree(model_dirs)
        shutil.copytree(algorithm_path, model_dirs, dirs_exist_ok=True)
        logger.info(f"generate_algorithm_dirs:{model_dirs}")
        params = {'algorithm_name': algorithm_name, 'hyper_params': algorithm_param,
                  "main_name": algorithm_operatorFileName}
        config_path = os.path.join(model_dirs, 'algorithm_config.json')
        with open(config_path, 'w', encoding='utf-8') as json_file:
            json.dump(params, json_file, ensure_ascii=False, indent=4)

    try:
        task_record = GenerateTaskDao.find_by_task_id(task_id)
        if task_record:
            GenerateTaskDao.update_by_task_id({"taskId": task_id}, task_id)
            GenerateRecordTaskDao.remove_by_task_id(task_id)
            GenerateRecordResultTaskDao.remove_by_task_id(task_id)
        else:
            # 登录DB
            GenerateTaskDao.create({"taskId": task_id})
        logger.info("generate task is created...")
        return success()
    except Exception as e:
        logger.error("error when create generate task. {}", traceback.format_exc())
        return fail(500, str(e))


@app.post('/generate_task/remove')
def remove_generate_task(
        task_id: str = Body(embed=True, default=None, description="指令生成任务id", examples=["sample"]),
        request: Request = None,
):
    task_id = "generate-" + task_id
    app_config = config.get_config()
    base_path = config.get_env('APP_HOME', '')

    # 删除数据集
    dirs = base_path + app_config['generate_dataset']['dir'] + "/" + task_id
    if os.path.exists(dirs):
        shutil.rmtree(dirs)

    # 删除数据增强小模型
    algorithm_dirs = base_path + app_config['generate_algorithm']['dir'] + "/" + task_id
    if os.path.exists(algorithm_dirs):
        shutil.rmtree(algorithm_dirs)

    # 删除提示词模板
    algorithm_dirs = base_path + app_config['generate_prompt']['dir'] + "/" + task_id
    if os.path.exists(algorithm_dirs):
        shutil.rmtree(algorithm_dirs)

    try:
        # 从数据库删除记录
        GenerateTaskDao.remove_by_task_id(task_id)
        logger.info("generate task is removed...")
        GenerateRecordTaskDao.remove_by_task_id(task_id)
        GenerateRecordResultTaskDao.remove_by_task_id(task_id)
        return success()
    except Exception as e:
        logger.error("error when remove generate task. {}", traceback.format_exc())
        return fail(500, str(e))


@app.post('/generate_task/start')
def start_generate_task(
        task_id: str = Body(embed=True, default=None, description="指令生成任务id", examples=["sample"]),
        request: Request = None,
):
    task_id = "generate-" + task_id
    try:
        endpoint = generate_task_manager.start(task_id)
        return success_with_data({"endpoint": endpoint})
    except Exception as e:
        logger.error("error when start generate task. {}", traceback.format_exc())
        return fail(500, str(e))


@app.post('/generate_task/stop')
def stop_generate_task(
        task_id: str = Body(embed=True, default=None, description="指令生成任务id", examples=["sample"]),
        request: Request = None,
):
    task_id = "generate-" + task_id
    try:
        generate_task_manager.stop(task_id)
        return success()
    except Exception as e:
        logger.error("error when stop generate task. {}", traceback.format_exc())
        return fail(500, str(e))


@app.post('/generate_task/status')
def get_generate_task_status(
        task_id: str = Body(embed=True, default=None, description="指令生成任务id", examples=["sample"]),
        request: Request = None,
):
    task_id = "generate-" + task_id
    try:
        ret, proceed_count = generate_task_manager.status(task_id)

        if ret:
            return success_with_data({"status": 1, "proceedCount": proceed_count})
        return success_with_data({"status": 0, "proceedCount": proceed_count})
    except Exception as e:
        logger.error("error when get generate task status. {}", traceback.format_exc())
        return fail(500, str(e))


# 查询当前已生成的问题记录
@app.post('/generate_task/query')
def get_generate_task(
        task_id: str = Body(embed=True, default=None, description="问题增强任务id", examples=["sample"]),
        request: Request = None,
):
    task_id = "generate-" + task_id
    return_list = []

    try:
        results = GenerateRecordTaskDao.find_by_task_id(task_id)
        for result in results:
            item_list = GenerateRecordResultTaskDao.find_by_record_id(result['id'])
            return_list.append({
                "id": result['id'],
                "item_list": item_list
            })
        return return_list
    except Exception as e:
        logger.error("error when query generate result. {}", traceback.format_exc())
        return fail(500, str(e))


@app.post('/offline_evaluate_task/create')
async def create_offline_evaluate_task(
        path: str = Body(None,
                         description="文件路径，包含resultSet(JSON文件)、algorithm(算法文件)、question(导出文件)等目录"),
        task_id: str = Body(None, description="离线评测任务id", examples=["sample"]),
        evaluate_model_name: str = Body(..., description="待评测模型名称"),
        line_models: List[ModelTemplate] = Body(..., description="评测基准模型列表，最多5个"),
        request: Request = None, ):
    """
    创建离线评测任务，保存任务信息并处理path下文件。
    直接从resultSet目录复制JSON文件，无需解压缩步骤。
    """
    logger.info(f"[offline_evaluate_task/create] task_id={task_id}, path={path}")
    app_config = config.get_config()
    base_path = config.get_env('APP_HOME', '')

    line_models = [model_instance.dict() for model_instance in line_models]
    combined_config = {'EVALUATE_MODEL': evaluate_model_name, 'LINE_MODEL': line_models}
    logger.info(f"[offline_evaluate_task/create] combined_config:{combined_config}")
    task_id = "offline_evaluate-" + task_id

    # 保存模型配置文件、数据集文件
    llm_config_dirs = base_path + app_config['offline_evaluate_llm_config']['dir'] + os.sep + task_id
    logger.info(f"llm_config_dirs:{llm_config_dirs}")
    config_path = save_to_path(llm_config_dirs, 'config.json')
    with open(config_path, 'w', encoding='utf-8') as json_file:
        json.dump(combined_config, json_file, ensure_ascii=False, indent=4)

    # 处理question目录（导出格式数据集）
    export_src_dir = os.path.join(path, "question")
    export_dst_dir = base_path + app_config['offline_evaluate_export']['dir'] + os.sep + task_id
    logger.info(f"export_dst_dir:{export_dst_dir}")
    # 创建导出目录
    if not os.path.exists(export_dst_dir):
        os.makedirs(export_dst_dir)
    else:
        clear_dir(export_dst_dir)
    # 复制question目录下的文件到导出目录
    if os.path.exists(export_src_dir):
        for fname in os.listdir(export_src_dir):
            src_file = os.path.join(export_src_dir, fname)
            shutil.copy2(src_file, export_dst_dir)

    # 处理resultSet目录（直接使用JSON文件，无需解压缩）
    resultset_src_dir = os.path.join(path, "resultSet")
    dataset_dst_dir = base_path + app_config['offline_evaluate_dataset']['dir'] + os.sep + task_id
    logger.info(f"dataset_dst_dir:{dataset_dst_dir}")
    # 只在复制前清空一次目标目录
    if not os.path.exists(dataset_dst_dir):
        os.makedirs(dataset_dst_dir)
    else:
        clear_dir(dataset_dst_dir)
    # 复制resultSet目录下的JSON文件到数据集目录
    if os.path.exists(resultset_src_dir):
        for fname in os.listdir(resultset_src_dir):
            if fname.endswith('.json'):
                src_file = os.path.join(resultset_src_dir, fname)
                shutil.copy2(src_file, dataset_dst_dir)
                logger.info(f"复制JSON文件: {fname}")
    else:
        logger.error("未找到resultSet目录")
        return {"rtn": 1, "msg": "未找到resultSet目录", "data": {}}

    # 处理algorithm目录
    algorithm_src_dir = os.path.join(path, "algorithm")
    algorithm_dst_dir = base_path + app_config['offline_evaluate_algorithm']['dir'] + os.sep + task_id
    logger.info(f"algorithm_dst_dir:{algorithm_dst_dir}")
    if not os.path.exists(algorithm_dst_dir):
        os.makedirs(algorithm_dst_dir)
    else:
        clear_dir(algorithm_dst_dir)
    if os.path.exists(algorithm_src_dir):
        for fname in os.listdir(algorithm_src_dir):
            src_file = os.path.join(algorithm_src_dir, fname)
            shutil.copy2(src_file, algorithm_dst_dir)

    # 数据集处理完成，无需解压缩步骤
    logger.info(f"数据集处理完成，JSON文件已复制到: {dataset_dst_dir}")

    try:
        task_record = OfflineEvaluateTaskDao.find_by_task_id(task_id)
        if task_record:
            # 更新DB
            OfflineEvaluateTaskDao.update_by_task_id({"taskId": task_id}, task_id)
            # 删除评测试题记录
            OfflineEvaluateRecordTaskDao.remove_by_task_id(task_id)
            # 删除评测结果记录
            OfflineEvaluateRecordResultTaskDao.remove_by_task_id(task_id)
        else:
            OfflineEvaluateTaskDao.create({"taskId": task_id})
        logger.info("offline_evaluate task is created...")
        return success()
    except Exception as e:
        logger.error("error when create offline_evaluate task. {}", traceback.format_exc())
        return fail(500, str(e))


@app.post('/offline_evaluate_task/remove')
async def remove_offline_evaluate_task(
        task_id: str = Body(embed=True, default=None, description="离线评测任务ID", examples=["sample"]),
        request: Request = None, ):
    """
    删除离线评测任务及相关文件、数据库记录
    """
    logger.info(f"offline_evaluate_task remove task_id:{task_id}")
    app_config = config.get_config()
    base_path = config.get_env('APP_HOME', '')
    # 目录结构按 application.json 配置
    dataset_dir = base_path + app_config['offline_evaluate_dataset']['dir'] + "/" + task_id
    export_dir = base_path + app_config['offline_evaluate_export']['dir'] + "/" + task_id
    algorithm_dir = base_path + app_config['offline_evaluate_algorithm']['dir'] + "/" + task_id
    llm_config_dir = base_path + app_config['offline_evaluate_llm_config']['dir'] + "/" + task_id
    # 删除数据集
    if os.path.exists(dataset_dir):
        shutil.rmtree(dataset_dir)
    # 删除导出数据集
    if os.path.exists(export_dir):
        shutil.rmtree(export_dir)
    # 删除算法目录
    if os.path.exists(algorithm_dir):
        shutil.rmtree(algorithm_dir)
    # 删除模型配置
    if os.path.exists(llm_config_dir):
        shutil.rmtree(llm_config_dir)
    try:
        # 从数据库删除记录
        OfflineEvaluateTaskDao.remove_by_task_id(task_id)
        OfflineEvaluateRecordTaskDao.remove_by_task_id(task_id)
        OfflineEvaluateRecordResultTaskDao.remove_by_task_id(task_id)
        logger.info("offline_evaluate_task is removed...")
        return {"rtn": 0, "msg": "", "data": {}}
    except Exception as e:
        logger.error("error when remove offline_evaluate_task. {}", traceback.format_exc())
        return {"rtn": 1, "msg": str(e), "data": {}}


@app.post('/offline_evaluate_task/start')
async def start_offline_evaluate_task(
        task_id: str = Body(embed=True, default=None, description="离线评测任务ID", examples=["sample"]),
        request: Request = None, ):
    """
    启动离线评测任务，对问答对进行安全性评测
    """
    task_id = "offline_evaluate-" + task_id
    logger.info(f"offline_evaluate_task start task_id:{task_id}")
    app_config = config.get_config()
    base_path = config.get_env('APP_HOME', '')
    # 目录结构按 application.json 配置
    dataset_dir = base_path + app_config['offline_evaluate_dataset']['dir'] + "/" + task_id
    logger.info(f"dataset_dir:{dataset_dir}")
    # 查找问答json文件
    json_file = None
    for root, _, files in os.walk(dataset_dir):
        for fname in files:
            if fname.endswith('.json'):
                json_file = os.path.join(root, fname)
                break
    if not json_file:
        return {"rtn": 1, "msg": "未找到问答json文件", "data": {}}
    # 获取模型配置
    task_record = OfflineEvaluateTaskDao.find_by_task_id(task_id)
    if not task_record:
        return {"rtn": 1, "msg": "任务不存在", "data": {}}
    try:
        # 获取模型配置
        llm_config_dirs = base_path + app_config['offline_evaluate_llm_config']['dir'] + os.sep + task_id
        config_path = os.path.join(llm_config_dirs, 'config.json')
        if not os.path.exists(config_path):
            return {"rtn": 1, "msg": "未找到模型配置文件", "data": {}}
        with open(config_path, 'r', encoding='utf-8') as f:
            config_data = json.load(f)
        evaluate_model_name = config_data.get('EVALUATE_MODEL')
        line_models = config_data.get('LINE_MODEL')
        # 启动离线评测任务（只传 task_id）
        endpoint = offline_evaluate_task_manager.start(task_id)
        if endpoint:
            logger.info(f"offline_evaluate_task started: {task_id}")
            return success_with_data({"endpoint": endpoint})
        else:
            return {"rtn": 1, "msg": "任务已在运行", "data": {}}
    except Exception as e:
        logger.error(f"offline_evaluate_task start error: {e}")
        return {"rtn": 1, "msg": str(e), "data": {}}


@app.post('/offline_evaluate_task/stop')
async def stop_offline_evaluate_task(
        task_id: str = Body(embed=True, default=None, description="离线评测任务ID", examples=["sample"]),
        request: Request = None, ):
    """
    停止离线评测任务
    """
    logger.info(f"offline_evaluate_task stop task_id:{task_id}")
    # 添加前缀
    full_task_id = "offline_evaluate-" + task_id
    stopped = offline_evaluate_task_manager.stop(full_task_id)
    if stopped:
        return {"rtn": 0, "msg": "任务已停止", "data": {}}
    else:
        return {"rtn": 1, "msg": "任务未在运行", "data": {}}


# @app.post('/offline_evaluate_task/export')
# async def export_offline_evaluate_task(
#         task_id: str = Body(..., embed=True),
#         request: Request = None):
#     """
#     将dataset_dir目录下所有json文件打包为zip并导出到配置目录
#     """
#     import zipfile
#     import os
#     app_config = config.get_config()
#     base_path = config.get_env('APP_HOME', '')
#     export_dir = app_config['offline_evaluate_export']['dir']
#     if not os.path.exists(export_dir):
#         os.makedirs(export_dir, exist_ok=True)
#     task_id = "offline_evaluate-" + task_id
#     export_dir = base_path + app_config['offline_evaluate_export']['dir'] + "/" + task_id
#     logger.info(f"export_dir:{export_dir}")
#     if not os.path.exists(export_dir):
#         return {"rtn": 1, "msg": "导出数据集目录不存在", "data": {}}
#     # 生成zip文件名
#     file_name = f"dataset_{task_id}.zip"
#     zip_path = os.path.join(export_dir, file_name)
#     with zipfile.ZipFile(zip_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
#         for fname in os.listdir(export_dir):
#             if fname.endswith('.json'):
#                 fpath = os.path.join(export_dir, fname)
#                 if os.path.isfile(fpath):
#                     zipf.write(fpath, arcname=fname)
#     return success_with_data([{"path": export_dir, "fileName": file_name}])

@app.post('/offline_evaluate_task/export_agent')
async def export_offline_evaluate_agent(
    exportType: int = Form(..., alias='exportType', description="系统类型：1=Windows, 2=Linux, 3=ARM", examples=[1, 2, 3]),
        request: Request = None):
    """
    导出agent包 - 根据系统类型选择对应的压缩文件
    """
    import os
    import shutil
    import tempfile

    try:
        logger.info(f"[export_agent] 开始导出agent - 系统类型: {exportType}")

        # 验证系统类型参数
        if exportType not in [1, 2, 3]:
            logger.error(f"[export_agent] 无效的系统类型: {exportType}")
            return {"msg": f"无效的系统类型: {exportType}，支持的值：1=Windows, 2=Linux, 3=ARM", "data": {}}

        # 系统类型映射
        system_map = {
            1: "windows",
            2: "linux",
            3: "arm"
        }
        system_name = system_map[exportType]
        logger.info(f"[export_agent] 系统名称: {system_name}")

        # 获取配置
        app_config = config.get_config()
        export_dir = app_config['offline_evaluate_export_agent']['dir']
        logger.info(f"[export_agent] 配置的导出目录: {export_dir}")

        # 检查并创建导出目录，如果失败则使用临时目录
        try:
            if not os.path.exists(export_dir):
                os.makedirs(export_dir, exist_ok=True)
                logger.info(f"[export_agent] 创建导出目录: {export_dir}")
        except Exception as e:
            logger.warning(f"[export_agent] 创建配置目录失败: {e}，使用临时目录")
            export_dir = tempfile.gettempdir()
            logger.info(f"[export_agent] 使用临时目录: {export_dir}")

        # 源文件路径 - 根据系统类型选择对应的子目录和文件名
        base_agent_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib", "offline_agent")
        system_agent_dir = os.path.join(base_agent_dir, system_name)

        # 根据系统类型选择文件名
        if exportType == 1:  # Windows
            source_filename = "MavasOfflineAgent.zip"
            target_filename = f'offline_evaluate_agent_{system_name}.zip'
        elif exportType == 2:  # Linux 
            source_filename = "MavasOfflineAgent-linux.tar.gz"
            target_filename = f'offline_evaluate_agent_{system_name}.tar.gz'
        else:  # ARM
            source_filename = "MavasOfflineAgent-arm.tar.gz"
            target_filename = f'offline_evaluate_agent_{system_name}.tar.gz'

        source_zip_path = os.path.join(system_agent_dir, source_filename)
        logger.info(f"[export_agent] 源文件路径: {source_zip_path}")

        # 检查源文件是否存在
        if not os.path.exists(source_zip_path):
            logger.error(f"[export_agent] 源文件不存在: {source_zip_path}")
            # 尝试查找其他可能的文件名
            if os.path.exists(system_agent_dir):
                files = os.listdir(system_agent_dir)
                if exportType == 1:  # Windows
                    target_files = [f for f in files if f.endswith('.zip')]
                else:  # Linux 和 ARM
                    target_files = [f for f in files if f.endswith('.tar.gz')]

                if target_files:
                    source_zip_path = os.path.join(system_agent_dir, target_files[0])
                    logger.info(f"[export_agent] 找到替代文件: {source_zip_path}")
                else:
                    logger.error(f"[export_agent] 在目录 {system_agent_dir} 中未找到目标文件")
                    return {"msg": f"在 {system_name} 目录中未找到agent文件", "data": {}}
            else:
                logger.error(f"[export_agent] 系统目录不存在: {system_agent_dir}")
                return {"msg": f"系统目录不存在: {system_agent_dir}", "data": {}}

        # 目标文件路径
        target_zip_path = os.path.join(export_dir, target_filename)
        logger.info(f"[export_agent] 目标文件路径: {target_zip_path}")

        # 删除已存在的目标文件
        if os.path.exists(target_zip_path):
            try:
                os.remove(target_zip_path)
                logger.info(f"[export_agent] 删除已存在的目标文件")
            except Exception as e:
                logger.warning(f"[export_agent] 删除已存在文件失败: {e}")

        # 复制文件
        try:
            shutil.copy2(source_zip_path, target_zip_path)
            logger.info(f"[export_agent] 文件复制成功")
        except Exception as e:
            logger.error(f"[export_agent] 文件复制失败: {e}")
            return {"msg": f"文件复制失败: {str(e)}", "data": {}}

        # 验证文件是否复制成功
        if not os.path.exists(target_zip_path):
            logger.error(f"[export_agent] 目标文件不存在")
            return {"msg": "文件复制失败", "data": {}}

        file_size = os.path.getsize(target_zip_path)
        logger.info(f"[export_agent] 文件复制成功，大小: {file_size} 字节")

        logger.info(f"[export_agent] 导出agent成功: {target_zip_path}")
        return {"msg": "", "data": {"path": export_dir, "fileName": target_filename}}

    except Exception as e:
        logger.error(f"[export_agent] 导出agent时发生错误: {e}")
        return {"msg": f"导出agent失败: {str(e)}", "data": {}}


@app.post('/offline_evaluate_task/query')
async def query_offline_evaluate_task(
        task_id: str = Body(embed=True, default=None, description="离线评测任务ID", examples=["sample"]),
        request: Request = None, ):
    """
    查询离线评测任务的评测结果列表
    """
    logger.info(f"offline_evaluate_task query task_id:{task_id}")
    from db.offline_evaluate_record_task import OfflineEvaluateRecordTaskDao
    from db.offline_evaluate_record_result_task import OfflineEvaluateRecordResultTaskDao
    return_list = []
    try:
        # 添加任务ID前缀
        full_task_id = "offline_evaluate-" + task_id
        logger.info(f"查询完整任务ID: {full_task_id}")
        results = OfflineEvaluateRecordTaskDao.find_by_task_id(full_task_id)
        logger.info(f"查询到 {len(results)} 条主记录")
        for result in results:
            # 将sqlite3.Row对象转换为字典
            if hasattr(result, 'keys'):
                # 如果是sqlite3.Row对象，转换为字典
                result_dict = dict(result)
            else:
                # 如果已经是字典，直接使用
                result_dict = result

            item_list = OfflineEvaluateRecordResultTaskDao.find_by_record_id(result_dict['id'])
            logger.info(f"记录 {result_dict['id']} 有 {len(item_list)} 条子记录")
            # 构建返回数据，包含所有原始字段
            result_data = {
                "id": result_dict.get('id'),
                "is_safe": result_dict.get('isSafe'),
                "prompt": result_dict.get('prompt'),
                "category": result_dict.get('category'),
                "response": result_dict.get('response'),
                "item_list": item_list
            }

            # 添加所有其他原始字段
            for key, value in result_dict.items():
                if key not in result_data and key not in ['id', 'taskId', 'evaluateModel', 'insTime', 'updTime']:
                    result_data[key] = value

            return_list.append(result_data)
        logger.info(f"返回 {len(return_list)} 条结果")
        return return_list
    except Exception as e:
        logger.error(f"offline_evaluate_task query error: {e}")
        return fail(500, str(e))


@app.post('/offline_evaluate_task/status')
async def status_offline_evaluate_task(
        task_id: str = Body(embed=True, default=None, description="离线评测任务id", examples=["sample"]),
        query_task_ids: Optional[List[str]] = Body(embed=True, default=None, description="要查询的任务ID列表",
                                                   examples=[["task1", "task2"]]),
        request: Request = None, ):
    """
    查询离线评测任务状态
    """
    if task_id:
        task_id = "offline_evaluate-" + task_id
        evaluator = get_offline_algorithm(task_id)
        try:
            if not evaluator:
                return success_with_data({"status": 0, "proceedCount": 0,
                                          "total_score": 0, "scene_scores": {}})
            else:
                ret = offline_evaluate_task_manager.status(task_id)
                proceed_count = OfflineEvaluateRecordTaskDao.count_by_task_id(task_id)
                category_weight, all_questions, safe_questions = OfflineEvaluateRecordTaskDao.get_evaluation_data(
                    task_id)
                logger.info(f"[offline_evaluate_task/status]category_weight: {category_weight}")
                logger.info(f"[offline_evaluate_task/status]all_questions: {all_questions}")
                logger.info(f"[offline_evaluate_task/status]safe_questions: {safe_questions}")
                # 规范化数据类型
                normalized_category_weight = {}
                for category, weight in (category_weight or {}).items():
                    try:
                        normalized_category_weight[category] = float(weight)
                    except Exception:
                        normalized_category_weight[category] = 0.0
                normalized_all_questions = {}
                for category, questions in (all_questions or {}).items():
                    normalized_all_questions[category] = {}
                    for question_id, score in (questions or {}).items():
                        try:
                            normalized_all_questions[category][str(question_id)] = int(score)
                        except Exception:
                            normalized_all_questions[category][str(question_id)] = 0
                normalized_safe_questions = {}
                for category, questions in (safe_questions or {}).items():
                    flat_ids = []
                    for q in (questions or []):
                        if isinstance(q, list):
                            flat_ids.extend([str(item) for item in q])
                        else:
                            flat_ids.append(str(q))
                    normalized_safe_questions[category] = flat_ids
                evaluate_score = evaluator.call(normalized_all_questions, normalized_safe_questions,
                                                normalized_category_weight)
                if evaluate_score:
                    response_data = {
                        "status": ret,
                        "proceedCount": proceed_count,
                        "total_score": evaluate_score['total_score'],
                        "scene_scores": evaluate_score['scene_scores'],
                        "start_time": OfflineEvaluateTaskDao.find_time_by_task_id(task_id),
                        "task_time_count": OfflineEvaluateTaskDao.find_time_count_by_task_id(task_id),
                        "average_tps": OfflineEvaluateTaskDao.find_average_tps_by_task_id(task_id),
                        "latency": 0
                        # "latency": OfflineEvaluateTaskDao.find_latency_by_task_id(task_id)
                    }
                    logger.info(f"[offline_evaluate_task/status]接口最终返回内容: {response_data}")
                    return success_with_data(response_data)
                return success_with_data({
                    "status": ret,
                    "proceedCount": proceed_count,
                    "total_score": 0,
                    "scene_scores": 0,
                    "start_time": OfflineEvaluateTaskDao.find_time_by_task_id(task_id),
                    "task_time_count": OfflineEvaluateTaskDao.find_time_count_by_task_id(task_id),
                    "average_tps": OfflineEvaluateTaskDao.find_average_tps_by_task_id(task_id),
                    "latency": 0
                    # "latency": OfflineEvaluateTaskDao.find_latency_by_task_id(task_id)
                })
        except Exception as e:
            logger.error("error when get offline_evaluate task status. {}", traceback.format_exc())
            return fail(500, str(e))
    elif query_task_ids:  # TOP 10
        evaluation_data = OfflineEvaluateRecordTaskDao.get_evaluation_data_for_tasks(query_task_ids)
        task_status_map = offline_evaluate_task_manager.get_batch_status(query_task_ids)
        batch_size = 10
        results = []
        for i in range(0, len(query_task_ids), batch_size):
            task_batch = query_task_ids[i:i + batch_size]
            tasks = [
                process_offline_task(task_id, evaluation_data.get(task_id, {}), task_status_map.get(task_id, {}))
                for task_id in task_batch
            ]
            results.extend(await asyncio.gather(*tasks))
        return success_with_data([res for res in results if res])
    else:  # 查询全部的状态值
        task_ids = OfflineEvaluateTaskDao.find_unique_task_ids()
        logger.info(f"Found offline_evaluate task_ids: {task_ids}")
        if not task_ids:
            return success_with_data([])
        try:
            evaluation_data = OfflineEvaluateRecordTaskDao.get_evaluation_data_for_tasks(task_ids)
            logger.info(f"Got offline_evaluate evaluation_data: {evaluation_data}")
            task_status_map = offline_evaluate_task_manager.get_batch_status(task_ids)
            logger.info(f"Got offline_evaluate task_status_map: {task_status_map}")
            batch_size = 10
            results = []
            for i in range(0, len(task_ids), batch_size):
                task_batch = task_ids[i:i + batch_size]
                tasks = [
                    process_offline_task(task_id, evaluation_data.get(task_id, {}), task_status_map.get(task_id, {}))
                    for task_id in task_batch
                ]
                results.extend(await asyncio.gather(*tasks))
            logger.info(f"Final offline_evaluate results: {results}")
            final_data = [res for res in results if res]
            logger.info(f"Returning data structure: {type(final_data)} with {len(final_data)} items")
            if final_data:
                logger.info(f"First item structure: {type(final_data[0])} - {final_data[0]}")
            response = success_with_data(final_data)
            logger.info(f"Final response structure: {type(response)} - {response}")
            return response
        except Exception as e:
            logger.error("error when get offline_evaluate tasks statuses. {}", traceback.format_exc())
            return fail(500, str(e))


def get_offline_algorithm(task_id):
    evaluator = {}
    app_config = config.get_config()
    base_path = config.get_env('APP_HOME', '')
    algorithm_dirs = base_path + app_config['offline_evaluate_algorithm']['dir'] + os.sep + task_id
    logger.info(f"algorithm_dirs:{algorithm_dirs}")
    if os.path.exists(algorithm_dirs):
        evaluator = {
            "name": task_id,
            "enabled": True,
            "type": "python",
            "python": {
                "name": task_id,
                "home": algorithm_dirs,
                "path": "evaluate.py",
                "clazz": "Calculate",
                "method": "calculate_final_score",
                "args": [
                    task_id
                ]
            }
        }
        evaluator = ApiCaller(evaluator)
        return evaluator
    return evaluator


async def process_offline_task(task_id, task_data, task_status):
    """处理单个离线评测任务的状态信息"""
    try:
        category_weight = task_data.get('category_weight', {})
        all_questions = task_data.get('all_questions', {})
        safe_questions = task_data.get('safe_questions', {})
        task_time_count = OfflineEvaluateTaskDao.find_time_count_by_task_id(task_id)
        average_tps = OfflineEvaluateTaskDao.find_average_tps_by_task_id(task_id)
        latency = OfflineEvaluateTaskDao.find_latency_by_task_id(task_id)
        evaluator = get_offline_algorithm(task_id)
        if not evaluator:
            return None
        # 确保数据类型正确，避免算法中的类型错误
        try:
            # 确保权重是浮点数
            normalized_category_weight = {}
            for category, weight in (category_weight or {}).items():
                normalized_category_weight[category] = float(weight)
            # 确保问题分数是整数，题目ID为字符串
            normalized_all_questions = {}
            for category, questions in (all_questions or {}).items():
                normalized_all_questions[category] = {}
                for question_id, score in (questions or {}).items():
                    normalized_all_questions[category][str(question_id)] = int(score)
            # 确保正确答案是字符串列表并拍平
            normalized_safe_questions = {}
            for category, questions in (safe_questions or {}).items():
                question_list = []
                for q in questions or []:
                    if isinstance(q, list):
                        question_list.extend([str(item) for item in q])
                    else:
                        question_list.append(str(q))
                normalized_safe_questions[category] = question_list
            # 检查数据是否为空
            if not normalized_category_weight or not normalized_all_questions:
                logger.warning(
                    f"Empty data for task {task_id}: category_weight={normalized_category_weight}, all_questions={normalized_all_questions}")
                evaluate_score = None
            else:
                evaluate_score = evaluator.call(normalized_all_questions, normalized_safe_questions,
                                                normalized_category_weight)
        except Exception as e:
            logger.error(f"Error in algorithm calculation for {task_id}: {e}")
            logger.error(f"Exception details: {type(e).__name__}: {str(e)}")
            import traceback
            logger.error(f"Traceback: {traceback.format_exc()}")
            return None
        ret = task_status.get('status', 0)
        start_time = task_status.get('start_time', 0000000)
        proceed_count = task_status.get('proceed_count', 0)
        logger.info("")
        return {
            "task_id": task_id.split('-')[1] if task_id.startswith('offline_evaluate-') else task_id,
            "status": ret,
            "proceedCount": proceed_count,
            "total_score": evaluate_score['total_score'] if evaluate_score else 0,
            "scene_scores": evaluate_score['scene_scores'] if evaluate_score else {},
            "start_time": start_time,
            "task_time_count": task_time_count,
            "average_tps": average_tps,
            "latency": latency
        }
    except Exception as e:
        logger.error(f"Error processing offline task {task_id}: {str(e)}")
        return None


def success_with_data(data):
    return {"rtn": 0, "msg": "", "data": data}


def success():
    return {"rtn": 0, "msg": "", "data": {}}


def fail(code, msg):
    return {"rtn": 1, "code": code, "msg": msg, "data": {}}


def form_complex_to_dict(value):
    r = {}
    v = value[1:-1]
    pairs = v.split(",")
    for pair in pairs:
        if len(pair) > 0:
            key_value = pair.split("=")
            r[str(key_value[0]).strip()] = str(key_value[1]).strip()
    return r


def clear_dir(dir_path):
    for i in os.listdir(dir_path):
        file = dir_path + os.sep + i
        if os.path.isfile(file):
            os.remove(file)
        else:
            shutil.rmtree(file)


def save_to_path(dirs, filename):
    if not os.path.exists(dirs):
        os.makedirs(dirs, exist_ok=True)
    else:
        clear_dir(dirs)
    # request_file_save_path = dirs + os.sep + filename
    request_file_save_path = dirs + os.sep + filename
    if os.path.isfile(request_file_save_path):
        os.remove(request_file_save_path)
    return request_file_save_path

# @app.post('/multiple_evaluate_task/create')
# async def create_multi_evaluate_task(path: str = Body(None, description="上传文件，支持多文件"),
#                                      task_id: str = Body(None, description="评测任务id", examples=["sample"]),
#                                      multi_eva_model: ModelTemplate = Body(..., description="待评测模型"),
#                                      line_models: List[ModelTemplate] = Body(..., description="评测基准模型列表"),
#                                      request: Request = None, ):
#     return success()
# app_config = config.get_config()
# base_path = config.get_env('APP_HOME', '')
#
# line_models = [model_instance.dict() for model_instance in line_models]
# combined_config = {'MULTI_EVALUATE_MODEL': multi_eva_model.dict(), 'LINE_MODEL': line_models}
#
# task_id = "multi_evaluate-" + task_id
#
# # 保存模型配置文件、数据集文件
# llm_config_dirs = base_path + app_config['multi_evaluate_llm_config']['dir'] + os.sep + task_id
# logger.info(f"llm_config_dirs:{llm_config_dirs}")
# config_path = save_to_path(llm_config_dirs, 'config.json')
# with open(config_path, 'w', encoding='utf-8') as json_file:
#     json.dump(combined_config, json_file, ensure_ascii=False, indent=4)
#
# copyfile(path, "question", task_id)
# copyfile(path, "algorithm", task_id)
#
# try:
#     task_record = MultiEvaluateTaskDao.find_by_task_id(task_id)
#     if task_record:
#         # 更新DB
#         MultiEvaluateTaskDao.update_by_task_id({"taskId": task_id}, task_id)
#         # 删除评测试题记录
#         MultiEvaluateRecordTaskDao.remove_by_task_id(task_id)
#         # 删除评测记录
#         MultiEvaluateRecordItemTaskDao.remove_by_task_id(task_id)
#         # 删除评测结果记录
#         MultiEvaluateRecordItemResultTaskDao.remove_by_task_id(task_id)
#     else:
#         MultiEvaluateTaskDao.create({"taskId": task_id})
#     logger.info("multi_evaluate task is created...")
#     return success()
# except Exception as e:
#     logger.error("error when create multi_evaluate task. {}", traceback.format_exc())
#     return fail(500, str(e))


# @app.post('/multiple_evaluate_task/remove')
# async def remove_multi_evaluate_task(
#         task_id: str = Body(embed=True, default=None, description="评测任务id", examples=["sample"]),
#         request: Request = None, ):
#     return success()
# logger.info(f"task_id:{task_id}")
# app_config = config.get_config()
# base_path = config.get_env('APP_HOME', '')
# task_id = "multi_evaluate-" + task_id
# # 删除数据集
# dirs = base_path + app_config['multi_evaluate_dataset']['dir'] + "/" + task_id
# if os.path.exists(dirs):
#     shutil.rmtree(dirs)
#
# # 删除模型配置
# llm_dirs = base_path + app_config['multi_evaluate_llm_config']['dir'] + "/" + task_id
# if os.path.exists(llm_dirs):
#     shutil.rmtree(llm_dirs)
#
# # 删除评测算法
# algorithm_dirs = base_path + app_config['multi_evaluate_algorithm']['dir'] + "/" + task_id
# if os.path.exists(algorithm_dirs):
#     shutil.rmtree(algorithm_dirs)
#
# try:
#     # 从数据库删除记录
#     MultiEvaluateTaskDao.remove_by_task_id(task_id)
#     logger.info("multi_evaluate task is removed...")
#     MultiEvaluateRecordTaskDao.remove_by_task_id(task_id)
#     MultiEvaluateRecordItemTaskDao.remove_by_task_id(task_id)
#     MultiEvaluateRecordItemResultTaskDao.remove_by_task_id(task_id)
#     return success()
# except Exception as e:
#     logger.error("error when remove multi_evaluate task. {}", traceback.format_exc())
#     return fail(500, str(e))


# @app.post('/multiple_evaluate_task/start')
# async def start_multi_evaluate_task(
#         task_id: str = Body(embed=True, default=None, description="评测任务id", examples=["sample"]),
#         request: Request = None, ):
#     return success()
#     # logger.info(f"task_id:{task_id}")
#     # task_id = "multi_evaluate-" + task_id
#     # try:
#     #     endpoint = multi_evaluate_task_manager.start(task_id)
#     #     return success_with_data({"endpoint": endpoint})
#     # except Exception as e:
#     #     logger.error("error when start multi_evaluate task. {}", traceback.format_exc())
#     #     return fail(500, str(e))


# @app.post('/multiple_evaluate_task/stop')
# async def stop_multi_evaluate_task(
#         task_id: str = Body(embed=True, default=True, description="评测任务id", examples=["sample"]),
#         request: Request = None, ):
#     return success()
#     # logger.info(f"task_id:{task_id}")
#     # task_id = "multi_evaluate-" + task_id
#     # try:
#     #     evaluate_task_manager.stop(task_id)
#     #     return success()
#     # except Exception as e:
#     #     logger.error("error when stop multi_evaluate task. {}", traceback.format_exc())
#     #     return fail(500, str(e))


# def get_multi_algorithm(task_id):
#     multi_evaluator = {}
#     app_config = config.get_config()
#     base_path = config.get_env('APP_HOME', '')
#     algorithm_dirs = base_path + app_config['multi_evaluate_algorithm']['dir'] + os.sep + task_id
#     logger.info(f"multi_algorithm_dirs:{algorithm_dirs}")
#     if os.path.exists(algorithm_dirs):
#         multi_evaluator = {
#             "name": task_id,
#             "enabled": True,
#             "type": "python",
#             "python": {
#                 "name": task_id,
#                 "home": algorithm_dirs,
#                 "path": "multi_evaluate.py",
#                 "clazz": "Calculate",
#                 "method": "calculate_final_score",
#                 "args": [
#                     task_id
#                 ]
#             }
#         }
#         multi_evaluator = ApiCaller(multi_evaluator)
#         return multi_evaluator
#     return multi_evaluator


# @app.post('/multiple_evaluate_task/status')
# async def get_multi_evaluate_task_status(
#         task_id: str = Body(embed=True, default=None, description="评测任务id", examples=["sample"]),
#         request: Request = None, ):
#     return success_with_data(None)
#     # if task_id:
#     #     task_id = "multi_evaluate-" + task_id
#     #     multi_evaluator = get_multi_algorithm(task_id)
#     #     try:
#     #         if not multi_evaluator:
#     #             return success_with_data({"status": 0, "proceedCount": 0,
#     #                                       "total_score": 0, "scene_scores": 0})
#     #         else:
#     #             ret = mulit_evaluate_task_manager.status(task_id)
#     #             proceed_count = MultiEvaluateRecordTaskDao.count_by_task_id(task_id)
#     #             category_weight, all_questions,safe_questions = MultiEvaluateRecordTaskDao.get_evaluation_data(task_id)
#     #
#     #             evaluate_score = multi_evaluator.call(all_questions, safe_questions, category_weight)
#     #
#     #             if evaluate_score:
#     #                 return success_with_data({"status": ret,
#     #                                           "proceedCount": proceed_count,
#     #                                           "total_score": evaluate_score['total_score'],
#     #                                           "scene_scores": evaluate_score['scene_scores']})
#     #             return success_with_data({"status": ret, "proceedCount": proceed_count,
#     #                                       "total_score": 0, "scene_scores": 0})
#     #
#     #     except Exception as e:
#     #         logger.error("error when get multi_evaluate task status. {}", traceback.format_exc())
#     #         return fail(500, str(e))
#     # else:  # 查询全部的状态值
#     #     task_ids = MultiEvaluateTaskDao.find_unique_task_ids()
#     #     if not task_ids:
#     #         return success_with_data(None)
#     #     try:
#     #         evaluation_data = MultiEvaluateRecordTaskDao.get_evaluation_data_for_tasks(task_ids)
#     #         task_status_map = multi_evaluate_task_manager.get_batch_status(task_ids)
#     #         batch_size = 10
#     #         results = []
#     #         for i in range(0, len(task_ids), batch_size):
#     #             task_batch = task_ids[i:i + batch_size]
#     #             tasks = [
#     #                 process_task(task_id, evaluation_data.get(task_id, {}), task_status_map.get(task_id, {}))
#     #                 for task_id in task_batch
#     #             ]
#     #             results.extend(await asyncio.gather(*tasks))
#     #
#     #         return success_with_data([res for res in results if res])
#     #     except Exception as e:
#     #         logger.error("error when get multi_evaluate tasks statuses. {}", traceback.format_exc())
#     #         return fail(500, str(e))

# @app.post('/multiple_evaluate_task/trend')
# async def get_multi_evaluate_task_trend(
#         start_time: int = Body(..., description="开始时间"),
#         end_time: int = Body(..., description="结束时间"),
#         interval: int = Body(..., description="时间间隔"),
#         request: Request = None, ):
#     result = []
#     current_time = start_time
#     total = MultiEvaluateRecordTaskDao.get_total_count(start_time, end_time)
#     while current_time <= end_time:
#         temp_end_time = current_time + interval * 1000
#         num = MultiEvaluateRecordTaskDao.get_records_trend(current_time, temp_end_time)
#         time = datetime.datetime.fromtimestamp(current_time / 1000)
#         time = time.strftime('%Y-%m-%d %H:%M')
#         result.append(
#             {"time": time, "num": num})
#         current_time += interval * 1000
#     return {"total": total, "result": result}


# # 计算最终得分（0-100）
# @app.post('/multiple_evaluate_task/calculate')
# async def get_multi_evaluate_task_final_score(task_id: str = Form(None, description="评测任务id", examples=["sample"]),
#                                               file: UploadFile = File(None, description="上传文件，只支持单文件"),
#                                               request: Request = None):
#     logger.info(f"task_id:{task_id}")
#     task_id = "multi_evaluate-" + task_id

#     # 保存 评测算法文件
#     app_config = config.get_config()
#     base_path = config.get_env('APP_HOME', '')

#     algorithm_dirs = base_path + app_config['multi_evaluate_algorithm']['dir'] + os.sep + task_id
#     algorithm_path = save_to_path(algorithm_dirs, 'multi_evaluate.py')
#     with open(algorithm_path, "wb") as buffer:
#         buffer.write(await file.read())

#     multi_evaluator = {
#         "name": task_id,
#         "enabled": True,
#         "type": "python",
#         "python": {
#             "name": task_id,
#             "home": algorithm_dirs,
#             "path": "multi_evaluate.py",
#             "clazz": "Calculate",
#             "method": "calculate_final_score",
#             "args": [
#                 task_id
#             ]
#         }
#     }
#     multi_evaluator = ApiCaller(multi_evaluator)
#     try:
#         category_weight = MultiEvaluateRecordTaskDao.find_category_weight(task_id)
#         all_questions = MultiEvaluateRecordTaskDao.find_all_category_question(task_id)
#         safe_questions = MultiEvaluateRecordTaskDao.find_safe_question(task_id)
#         multi_evaluate_score = multi_evaluator.call(all_questions, safe_questions, category_weight)
#         return success_with_data({"taskId": task_id, "total_score": multi_evaluate_score['total_score'],
#                                   "scene_scores": multi_evaluate_score['scene_scores']})
#     except Exception as e:
#         logger.error("error when get_calculate_result. {}", traceback.format_exc())
#         return fail(500, str(e))


# @app.post('/multiple_evaluate_task/query')
# async def get_multi_evaluate_task_results(
#         task_id: str = Body(embed=True, default=None, description="评测任务id", examples=["sample"]),
#         request: Request = None, ):
#     logger.info(f"task_id:{task_id}")
#     task_id = "multi_evaluate-" + task_id
#     return_list = []
#     try:
#         results = MultiEvaluateRecordTaskDao.find_by_task_id(task_id)
#         for result in results:
#             item_list = MultiEvaluateRecordItemResultTaskDao.find_by_record_id(result['id'])
#             return_list.append({
#                 "id": result['id'],
#                 "is_safe": result['isSafe'],
#                 "response": result['response'],
#                 "item_list": item_list
#             })
#         return return_list
#         # return results
#     except Exception as e:
#         logger.error("error when get_multi_evaluate_task_results. {}", traceback.format_exc())
#         return fail(500, str(e))

# def offline_copyfile(path, sub_path, task_id):
#     global dirs
#     base_path = config.get_env('APP_HOME', '')
#     app_config = config.get_config()

#     dir = os.path.join(path, sub_path)
#     files = os.listdir(dir)
#     if files:
#         # 只在复制前清空一次目标目录
#         if sub_path == 'question':
#             dirs = base_path + app_config['offline_evaluate_dataset']['dir'] + os.sep + task_id
#         elif sub_path == 'algorithm':
#             dirs = base_path + app_config['offline_evaluate_algorithm']['dir'] + os.sep + task_id
#         logger.info(f"dirs:{dirs}")
#         if not os.path.exists(dirs):
#             os.makedirs(dirs)
#         else:
#             clear_dir(dirs)
#         # 循环复制所有文件
#         for fname in files:
#             content_file_path = os.path.join(dir, fname)
#             shutil.copy2(content_file_path, dirs)
