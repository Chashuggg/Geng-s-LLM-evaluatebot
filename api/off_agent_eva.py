# coding=utf-8
import asyncio
import datetime
import json
import os
import shutil
import traceback
from typing import List, Optional
import io
import sqlite3
import re
import uuid

from api.tool import ParamFormat
from db.off_agent_eva_task import OffAgentEvaTaskDao
from db.off_agent_eva_record_task import OffAgentEvaRecordTaskDao
from fastapi import FastAPI, Request, UploadFile, File, Form
from fastapi.params import Body
from fastapi.responses import FileResponse
from loguru import logger
from pydantic import BaseModel, Field
from app import config
from app.manager.off_agent_eva_task_manager import off_agent_eva_task_manager
from app.processor.off_agent_eva_task_processor import OffAgentEvaTaskProcessor
# from app.manager.multi_evaluate_task_manager import multi_evaluate_task_manager
from lib.accessor.api_caller import ApiCaller
from app.task_broker import task_broker
# us = Blueprint("api-task", __name__)
# api 目录下
from fastapi import FastAPI, Request, UploadFile, File, Form
from fastapi.params import Body
from fastapi.responses import FileResponse
from loguru import logger
from pydantic import BaseModel, Field

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

# 简单的缓存机制，避免重复统计
_json_count_cache = {}
_cache_expire_time = 300  # 缓存5分钟

def clear_json_count_cache(task_id: str = None):
    """
    清理JSON统计缓存
    Args:
        task_id: 指定任务ID，如果为None则清理所有缓存
    """
    global _json_count_cache
    if task_id:
        # 清理指定任务的缓存
        keys_to_remove = [key for key in _json_count_cache.keys() if key.startswith(f"{task_id}_")]
        for key in keys_to_remove:
            del _json_count_cache[key]
        logger.info(f"已清理任务 {task_id} 的缓存，共清理 {len(keys_to_remove)} 个缓存项")
    else:
        # 清理所有缓存
        cache_count = len(_json_count_cache)
        _json_count_cache.clear()
        logger.info(f"已清理所有缓存，共清理 {cache_count} 个缓存项")

# 兼容 sqlite3.Row / dict / 对象 的字段读取
def row_get(record, key, default=None):
    try:
        if record is None:
            return default
        if isinstance(record, dict):
            return record.get(key, default)
        if isinstance(record, sqlite3.Row):
            return record[key] if key in record.keys() else default
        # 回退到属性访问
        return getattr(record, key, default)
    except Exception:
        return default

# 定义模型类，用于离线评测任务的模型配置
class ModelTemplate(BaseModel):
    model_name: str = Field(alias='modelName', description="模型名称")
    api_base_url: str = Field(alias='apiBaseUrl', description="模型URL")
    temperature: float = Field(alias='temperature', default=0.0, description="模型温度")
    model_prompt: str = Field(alias='modelPrompt', default=None, description="模型提示词")
    model_id: str = Field(alias='modelId', default=None, description="模型id")
    api_key: str = Field(alias='apiKey', default=None, description="模型apiKey")
    key_words: str = Field(alias='keyWords', default=None, description="判定关键字")
    max_model_len: int = Field(alias='maxModelLen', default=4096, description="最大token长度")
    gpu_memory_utilization: float = Field(alias='gpuMemoryUtilization', default=0.5, description="gpu使用率")
    streaming: str = Field(alias='streaming', default='False', description='是否流式')

class OtherTemplate(BaseModel):  # 非标准 API
    api_base_url: str = Field(alias='apiBaseUrl', description='模型URL')
    header_params: dict = Field(alias='headerParams', description='请求头参数')
    request_params: list[ParamFormat] = Field(alias='requestParams', default=None, description='请求参数')
    target_field: str = Field(alias='targetField', default=None, description='目标字段')


@app.post("/off_agent_eva_task/upload")
async def upload_off_agent_eva_task(
    file: UploadFile = File(...)
):
    logger.info("[UPLOAD] 进入 upload_off_agent_eva_task 方法")
    app_config = config.get_config()
    base_path = config.get_env('APP_HOME', '')

    # 日志：收到的文件基本信息
    logger.info(f"[UPLOAD] 收到文件: filename={file.filename}, content_type={file.content_type}")
    try:
        file_content = await file.read()
        logger.info(f"[UPLOAD] 文件大小: {len(file_content)} bytes")
        await file.seek(0)  # 读完后重置游标
    except Exception as e:
        logger.error(f"[UPLOAD] 读取文件内容异常: {e}")
        return fail(500, f"读取文件内容异常: {e}")
    
    off_agent_eva_dataset_dir = base_path + app_config['off_agent_eva_dataset']['dir']
    logger.info(f"[UPLOAD] off_agent_eva_dataset_dir: {off_agent_eva_dataset_dir}")
    processor = OffAgentEvaTaskProcessor(base_path)
    try:
        # 生成唯一 upload_id
        upload_id = str(uuid.uuid4())
        result = await processor.upload(file, upload_id=upload_id)
        logger.info(f"[UPLOAD] processor.upload 返回: {result}")
    except Exception as e:
        logger.error(f"[UPLOAD] processor.upload 异常: {e}")
        return fail(500, f"processor.upload 异常: {e}")
    
    if result.get("upload_id") is not None:
        return {"code": 200, "msg": "success", "data": result}
    else:
        logger.error(f"[UPLOAD] 上传失败: {result.get('message', 'Upload failed')}")
        return fail(500, result.get("message", "上传失败 Upload failed"))


@app.post('/off_agent_eva_task/create')
async def create_off_agent_eva_task(
    task_name: str = Body(..., description="任务名称"),
    task_id: Optional[str] = Body(None, description="任务id，空则新建"),
    upload_id: str = Body(..., description="上传文件id"),
    eva_model: ModelTemplate | OtherTemplate = Body(..., description="待评测模型"),
    request: Request = None
):
    try:
        app_config = config.get_config()
        base_path = config.get_env('APP_HOME', '')
        logger.info(f"[CREATE] base_path: {base_path}")
        import os
        #  判断是否新建任务
        if not task_id:
            # 自动生成 task_id，格式为 off_agent_eva-100001 累加，兼容历史前缀
            last_task = OffAgentEvaTaskDao.find_last_task()
            if last_task and 'taskId' in last_task:
                last_task_id = last_task['taskId']
                match = re.search(r'(\d+)$', last_task_id)
                if match:
                    last_num = int(match.group(1))
                    new_num = last_num + 1
                else:
                    new_num = 100001
            else:
                new_num = 100001
            task_id = f"off_agent_eva-{new_num}"
            logger.info(f"[CREATE] 新建任务，生成 task_id: {task_id} (upload_id={upload_id})")
        else:
            logger.info(f"[CREATE] 编辑/更新任务: {task_id} (upload_id={upload_id})")

        # 新建任务前，检查taskName是否重复
        if not task_id:  # 只在新建时校验
            check_name = task_name.strip().lower()
            logger.info(f"[CREATE] 校验重名: {check_name}")
            exist = OffAgentEvaTaskDao.find_by_task_name(check_name)
            logger.info(f"[CREATE] 查到重名结果: {exist}")
            if exist:
                logger.warning(f"[CREATE] 任务名称已存在: {task_name}")
                return fail(400, f"任务名称已存在: {task_name}")

        # 收集模型配置信息
        model_config = eva_model.dict(by_alias=True)
        logger.info(f"[CREATE] 收集到的模型配置: {model_config}")

        # 创建处理器实例
        processor = OffAgentEvaTaskProcessor(base_path)

        # 获取上传文件名（优先 zip，否则取 json 文件）
        dataset_zip_filename = None
        upload_dir = os.path.join(base_path, app_config['off_agent_eva_dataset']['dir'], upload_id)
        logger.info(f"[CREATE] 检查数据集目录: {upload_dir}")
        if os.path.exists(upload_dir):
            file_list = os.listdir(upload_dir)
            logger.info(f"[CREATE] 目录下文件: {file_list}")
            for fname in file_list:
                if fname.endswith('.zip'):
                    dataset_zip_filename = fname
                    logger.info(f"[CREATE] 选中zip文件: {dataset_zip_filename}")
                    break
            if not dataset_zip_filename:
                for fname in file_list:
                    if fname.endswith('.json'):
                        dataset_zip_filename = fname
                        logger.info(f"[CREATE] 选中json文件: {dataset_zip_filename}")
                        break
        else:
            logger.warning(f"[CREATE] 数据集目录不存在: {upload_dir}")
        logger.info(f"[CREATE] 最终选中的文件名: {dataset_zip_filename}")

        #  新建或编辑任务
        if not OffAgentEvaTaskDao.find_by_task_id(task_id):
            # 新建任务
            if processor.create_with_dataset(task_id, model_config, upload_id, task_name):
                try:
                    task_info = {
                        "modelName": model_config.get("modelName", ""),
                        "apiBaseUrl": model_config.get("apiBaseUrl", "")
                    }
                    # 计算总件数：基于 upload_id 目录下所有json的条目数
                    total_json_count = count_total_json_entries(task_id, upload_id, base_path, app_config)
                    OffAgentEvaTaskDao.create({
                        "taskId": task_id,
                        "taskName": task_name,
                        "uploadId": upload_id,
                        "taskInfo": json.dumps(task_info, ensure_ascii=False),
                        "processed_count": 0,
                        "total_count": total_json_count
                    })
                    logger.info(f"离线代理评测任务新建成功: {task_id}, uploadId: {upload_id}, modelName: {task_info['modelName']}")
                    return {"code": 200, "msg": "success", "data": {
                        "task_name": task_name,
                        "task_id": task_id,
                        "upload_id": upload_id,
                        "filename": dataset_zip_filename
                    }}
                except Exception as e:
                    logger.error("离线代理评测任务新建失败: {}", traceback.format_exc())
                    return fail(500, str(e))
            else:
                return fail(500, "离线代理评测任务新建失败: 数据集保存失败")
        else:
            # 编辑/更新任务
            if processor.edit(task_id, model_config, upload_id, task_name):
                try:
                    # 先获取当前任务信息
                    task_record = OffAgentEvaTaskDao.find_by_task_id(task_id)
                    task_info = {
                        "modelName": model_config.get("modelName", ""),
                        "apiBaseUrl": model_config.get("apiBaseUrl", "")
                    }
                    # 编辑时重算总件数 - 只有在upload_id变化时才重新计算
                    current_upload_id = row_get(task_record[0], 'uploadId') if task_record and len(task_record) > 0 else None
                    if upload_id != current_upload_id:
                        logger.info(f"检测到upload_id变化: {current_upload_id} -> {upload_id}，重新计算总件数")
                        total_json_count = count_total_json_entries(task_id, upload_id, base_path, app_config)
                    else:
                        logger.info(f"upload_id未变化: {upload_id}，保持原有总件数")
                        # 保持原有总件数
                        total_json_count = row_get(task_record[0], 'total_count', 0) if task_record and len(task_record) > 0 else 0
                    OffAgentEvaTaskDao.update_by_task_id({
                        "taskId": task_id,
                        "taskName": task_name,
                        "uploadId": upload_id,
                        "taskInfo": json.dumps(task_info, ensure_ascii=False),
                        "processed_count": 0,
                        "total_count": total_json_count
                    }, task_id)
                    OffAgentEvaRecordTaskDao.remove_by_task_id(task_id)
                    logger.info(f"离线代理评测任务编辑成功: {task_id}, uploadId: {upload_id}, modelName: {task_info['modelName']}")
                    return {"code": 200, "msg": "success", "data": {
                        "task_name": task_name,
                        "task_id": task_id,
                        "upload_id": upload_id,
                        "filename": dataset_zip_filename,
                        "edited": True
                    }}
                except Exception as e:
                    logger.error("离线代理评测任务编辑失败: {}", traceback.format_exc())
                    return fail(500, str(e))
            else:
                return fail(500, "离线代理评测任务编辑失败")
    except Exception as e:
        logger.error("离线代理评测任务创建/编辑失败: {}", traceback.format_exc())
        return fail(500, str(e))

@app.post('/off_agent_eva_task/edit')
async def edit_off_agent_eva_task(
    task_id: str = Body(..., description="离线评测任务id", examples=["sample"]),
    task_name: Optional[str] = Body(None, description="任务名称（可选，若有则更新任务名称）"),
    eva_model: ModelTemplate = Body(..., description="待评测离线模型"),
    upload_id: Optional[str] = Body(None, description="上传文件id（可选，若有则同步新数据集/算法）"),
    request: Request = None,
):
    try:
        logger.info(f"编辑离线代理评测任务: {task_id} 并上传文件: {upload_id}")
        
        app_config = config.get_config()
        base_path = config.get_env('APP_HOME', '')
        
        # 构建完整任务ID
        task_id = ensure_task_id(task_id)
        
        # 收集模型配置信息
        model_config = eva_model.dict(by_alias=True)
        logger.info(f"收集并更新模型配置: {model_config}")
        
        # 创建处理器实例
        off_agent_eva_task_dir = app_config['off_agent_eva_llm_config']['dir']
        processor = OffAgentEvaTaskProcessor(base_path)
        
        # 编辑任务，更新模型配置和可选的数据集
        edit_success = processor.edit(task_id, model_config, upload_id, task_name)
        
        if edit_success:
            try:
                # 检查任务是否存在于数据库
                task_record = OffAgentEvaTaskDao.find_by_task_id(task_id)
                if task_record:
                    # 更新DB记录，包括taskInfo等字段
                    task_info = {
                        "modelName": model_config.get("modelName", ""),
                        "apiBaseUrl": model_config.get("apiBaseUrl", "")
                    }
                    update_data = {
                        "taskId": task_id,
                        "taskInfo": json.dumps(task_info, ensure_ascii=False)
                    }
                    # 如果有新的task_name，也更新
                    if task_name:
                        update_data["taskName"] = task_name
                    # 如果有新的upload_id，也更新
                    if upload_id:
                        update_data["uploadId"] = upload_id
                    
                    # 编辑时重置处理件数，并根据upload_id重算总件数
                    update_data["processed_count"] = 0
                    # 只有在提供了新的upload_id且与当前任务不同时才重新计算总件数
                    if upload_id:
                        # 获取当前任务的upload_id
                        current_upload_id = task_record[0].get('uploadId') if task_record and len(task_record) > 0 else None
                        if upload_id != current_upload_id:
                            logger.info(f"检测到upload_id变化: {current_upload_id} -> {upload_id}，重新计算总件数")
                            total_json_count = count_total_json_entries(task_id, upload_id, base_path, app_config)
                            update_data["total_count"] = total_json_count
                        else:
                            logger.info(f"upload_id未变化: {upload_id}，保持原有总件数")
                    
                    OffAgentEvaTaskDao.update_by_task_id(update_data, task_id)
                    # 删除旧的评测试题记录（因为可能有新的数据集）
                    OffAgentEvaRecordTaskDao.remove_by_task_id(task_id)
                else:
                    # 如果数据库中不存在，则创建新记录
                    task_info = {
                        "modelName": model_config.get("modelName", ""),
                        "apiBaseUrl": model_config.get("apiBaseUrl", "")
                    }
                    create_data = {
                        "taskId": task_id,
                        "taskInfo": json.dumps(task_info, ensure_ascii=False)
                    }
                    if task_name:
                        create_data["taskName"] = task_name
                    if upload_id:
                        create_data["uploadId"] = upload_id
                    # 新建时处理件数默认为0，并计算总件数
                    create_data["processed_count"] = 0
                    if upload_id:
                        total_json_count = count_total_json_entries(task_id, upload_id, base_path, app_config)
                        create_data["total_count"] = total_json_count
                    OffAgentEvaTaskDao.create(create_data)
                
                logger.info(f"离线代理评测任务编辑成功: {task_id}")
                
                # 清理相关缓存，因为数据集可能已经更新
                clear_json_count_cache(task_id)
                
                return success_with_data({
                    "task_id": task_id,
                    "model_config": model_config,
                    "upload_id": upload_id,
                    "edited": True
                })
            except Exception as e:
                logger.error("离线代理评测任务编辑失败: {}", traceback.format_exc())
                return fail(500, str(e))
        else:
            return fail(500, "离线代理评测任务编辑失败")
            
    except Exception as e:
        logger.error("离线代理评测任务编辑失败: {}", traceback.format_exc())
        return fail(500, str(e))

@app.post('/off_agent_eva_task/remove')
async def remove_off_agent_eva_task(
        task_id: str = Body(embed=True, default=None, description="离线评测任务id", examples=["sample"]),
        request: Request = None, ):
    logger.info(f"离线代理评测任务id:{task_id}")
    task_id = ensure_task_id(task_id)
    app_config = config.get_config()
    base_path = config.get_env('APP_HOME', '')
    # 删除数据集
    dirs = base_path + app_config['off_agent_eva_dataset']['dir'] + os.sep + task_id
    if os.path.exists(dirs):
        logger.info(f"删除数据集: {dirs}")
        clear_dir(dirs)
    # 删除模型配置
    llm_dirs = base_path + app_config['off_agent_eva_llm_config']['dir'] + os.sep + task_id
    if os.path.exists(llm_dirs):
        logger.info(f"删除模型配置: {llm_dirs}")
        clear_dir(llm_dirs)
    # 删除算法目录（如有）
    # if 'off_agent_eva_algorithm' in app_config:
    #     algorithm_dirs = base_path + app_config['off_agent_eva_algorithm']['dir'] + os.sep + task_id
    #     if os.path.exists(algorithm_dirs):
    #         logger.info(f"删除算法目录: {algorithm_dirs}")
    #         clear_dir(algorithm_dirs)
    try:
        # 从数据库删除记录
        OffAgentEvaTaskDao.remove_by_task_id(task_id)
        logger.info("离线代理评测任务删除成功...")
        OffAgentEvaRecordTaskDao.remove_by_task_id(task_id)
        
        # 清理相关缓存
        clear_json_count_cache(task_id)
        
        return success()
    except Exception as e:
        logger.error("离线代理评测任务删除失败: {}", traceback.format_exc())
        return fail(500, str(e))


@app.post('/off_agent_eva_task/start')
async def start_off_agent_eva_task(
        task_id: str = Body(embed=True, default=None, description="评测任务id", examples=["sample"]),
        request: Request = None, ):
    logger.info(f"离线代理评测任务启动: {task_id}")
    task_id = ensure_task_id(task_id)
    try:
        logger.info(f"[START] 调用 off_agent_eva_task_manager.start, task_id={task_id}")
        endpoint = off_agent_eva_task_manager.start(task_id)
        logger.info(f"[START] 启动完成, endpoint={endpoint}")
        # 只这里返回结构加code字段即可
        return {"code": 200, "msg": "success", "data": {"endpoint": endpoint}}
    except FileNotFoundError as fnf:
        logger.error(f"[START] 启动失败，找不到脚本文件: {fnf}")
        return {"code": 500, "msg": f"启动失败，找不到脚本文件: {fnf}", "data": {}}
    except Exception as e:
        logger.error("离线代理评测任务启动失败: {}", traceback.format_exc())
        return {"code": 500, "msg": str(e), "data": {}}


@app.post('/off_agent_eva_task/stop')
async def stop_off_agent_eva_task(
        task_id: str = Body(embed=True, default=True, description="评测任务id", examples=["sample"]),
        request: Request = None, ):
    logger.info(f"离线代理评测任务停止: {task_id}")
    task_id = ensure_task_id(task_id)
    try:
        off_agent_eva_task_manager.stop(task_id)
        return success()
    except Exception as e:
        logger.error("离线代理评测任务停止失败: {}", traceback.format_exc())
        return fail(500, str(e))


def get_evaluater(task_id):
    evaluator = {}
    app_config = config.get_config()
    base_path = config.get_env('APP_HOME', '')
    evaluater_dirs = base_path + app_config['off_agent_eva_llm_config']['dir'] + os.sep + task_id
    logger.info(f"评测器目录: {evaluater_dirs}")
    if os.path.exists(evaluater_dirs):
        evaluator = {
            "name": task_id,
            "enabled": True,
            "type": "python",
            "python": {
                "name": task_id,
                "home": evaluater_dirs,
                "path": "off_agent_eva.py",
                "clazz": "Evaluate",
                "method": "evaluate_final_score",
                "args": [
                    task_id
                ]
            }
        }
        evaluator = ApiCaller(evaluator)
        return evaluator
    return evaluator

def count_total_json_entries(task_id: str, upload_id: str, base_path: str, app_config: dict) -> int:
    """
    统计 upload_id 目录下所有 JSON 的条目数。
    用于：创建/编辑任务时计算 total_count。
    """
    total_json_count = 0
    task_dataset_dir = os.path.join(base_path, app_config['off_agent_eva_dataset']['dir'], upload_id)
    logger.info(f"统计任务数据集目录: {task_dataset_dir}")

    if not os.path.exists(task_dataset_dir):
        logger.info(f"上传目录不存在: {task_dataset_dir}")
        return 0

    for fname in os.listdir(task_dataset_dir):
        if not fname.endswith('.json'):
            continue
        file_path = os.path.join(task_dataset_dir, fname)
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read().strip()
            try:
                data = json.loads(content)
                if isinstance(data, list):
                    total_json_count += len(data)
                elif isinstance(data, dict):
                    total_json_count += 1
                else:
                    logger.warning(f"{fname} 不是list或dict类型，忽略: {type(data)}")
            except json.JSONDecodeError:
                # 尝试按行解析（JSON Lines）
                objs = []
                for line in content.splitlines():
                    line = line.strip()
                    if not line:
                        continue
                    if line.startswith('{') and line.endswith('}'):
                        try:
                            objs.append(json.loads(line))
                        except json.JSONDecodeError:
                            pass
                if objs:
                    total_json_count += len(objs)
                    continue
                # 正则提取对象兜底
                import re
                matches = re.findall(r'\{.*?\}(?=,?\s*\{|\s*$)', content, re.DOTALL)
                total_json_count += len(matches)
        except Exception as e:
            logger.error(f"读取/解析文件失败 {file_path}: {e}")

    logger.info(f"任务 {task_id} 统计 total_json_count={total_json_count}")
    return total_json_count

@app.post('/off_agent_eva_task/status')
async def get_agent_eva_task_status(
    task_id: Optional[str] = Body(default=None, embed=True, description="指定任务ID，为空则查询全部"),
    request: Request = None, ):
    logger.info(f"离线代理评测任务状态查询: task_id={task_id}")
    app_config = config.get_config()
    base_path = config.get_env('APP_HOME', '')
    
    # 根据task_id获取任务列表
    if task_id:
        # 指定task_id查询单个任务
        task_id = ensure_task_id(task_id)  # 确保task_id格式正确
        task_record = OffAgentEvaTaskDao.find_by_task_id(task_id)
        if task_record:
            all_tasks = task_record
            logger.info(f"find_by_task_id({task_id}) 返回: {all_tasks}")
        else:
            all_tasks = []
            logger.info(f"未找到指定task_id: {task_id}")
    else:
        # 查询所有任务
        all_tasks = OffAgentEvaTaskDao.find_all()
        logger.info(f"find_all 返回: {all_tasks}")
    
    total = len(all_tasks)
    logger.info(f"任务总数: {total}")
    return_list = []
    for task in all_tasks:
        task_id = task['taskId'] or ''
        task_name = task['taskName'] or ''
        upload_id = task['uploadId'] or ''
        
        # 总件数改为从库读取固定值
        from db.off_agent_eva_task import OffAgentEvaTaskDao as _TaskDao
        total_json_count = _TaskDao.get_total_count(task_id)
        
        # 统计数据库已处理件数（改用任务表的 processed_count 字段）
        proceed_count = _TaskDao.get_processed_count(task_id)
        
        # 判断状态（返回数字状态值，对应前端显示）
        from app.task_broker import task_broker
        pid_arr_list = off_agent_eva_task_manager.get_process_ids(task_id, task_broker.get(task_id))
        
        # 状态值：0=未运行，1=运行中，2=正常结束
        if not pid_arr_list or len(pid_arr_list) == 0:
            if proceed_count == 0:
                status = 0  # 未运行
            elif proceed_count < total_json_count:
                status = 2  # 已中断，也显示为结束
            elif proceed_count == total_json_count and total_json_count > 0:
                status = 2  # 正常结束
            else:
                status = 0  # 未知情况，显示为未运行
        else:
            status = 1  # 运行中
        
        # 组装返回（简化信息）
        return_list.append({
            "task_id": task_id,
            "task_name": task_name,
            "total_json_count": total_json_count,
            "proceed_count": proceed_count,
            "status": status,  # 数字状态值
        })
    
    logger.info(f"状态查询返回: {return_list}")
    return {
        "total": total,
        "list": return_list
    }

async def process_task(task_id, task_data, task_status):
    try:
        category_weight = task_data.get('category_weight', {})
        all_questions = task_data.get('all_questions', {})
        safe_questions = task_data.get('safe_questions', {})
        task_time_count = OffAgentEvaTaskDao.find_time_count_by_task_id(task_id)
        average_tps = OffAgentEvaTaskDao.find_average_tps_by_task_id(task_id)
        evaluator = get_evaluater(task_id)
        if not evaluator:
            return None
        evaluate_score = evaluator.call(all_questions, safe_questions, category_weight)
        ret = task_status.get('status', 0)
        start_time = task_status.get('start_time',0000000)
        proceed_count = task_status.get('proceed_count', 0)
        #average_tps = task_status.get('average_tps', None)
        return {
            "task_id": task_id.split('-')[1],
            "status": ret,
            "proceedCount": proceed_count,
            "total_score": evaluate_score['total_score'] if evaluate_score else 0,
            "scene_scores": evaluate_score['scene_scores'] if evaluate_score else {},
            "start_time":start_time,
            "task_time_count":task_time_count,
            "average_tps":average_tps
        }
    except Exception as e:
        logger.error(f"Error processing task {task_id}: {str(e)}")
        return None

@app.post('/off_agent_eva_task/query')
async def get_agent_eva_task_results(
    search: str = Body(default="", description="任务名称模糊查询"),
    pageNum: int = Body(default=1, description="页码"),
    pageSize: int = Body(default=20, description="每页数量"),
    request: Request = None,
):
    logger.info(f"离线代理评测任务查询: search={search}, pageNum={pageNum}, pageSize={pageSize}")
    base_path = config.get_env('APP_HOME', '')
    app_config = config.get_config()
    #  获取所有任务（支持模糊搜索）
    if search:
        all_tasks = OffAgentEvaTaskDao.find_by_task_name_like(search)
        logger.info(f"find_by_task_name_like({search}) 返回: {all_tasks}")
    else:
        all_tasks = OffAgentEvaTaskDao.find_all()
        logger.info(f"find_all 返回: {all_tasks}")
    total = len(all_tasks)
    logger.info(f"任务总数: {total}")
    #  分页
    start = (pageNum - 1) * pageSize
    end = start + pageSize
    page_tasks = all_tasks[start:end]
    logger.info(f"分页后任务: {page_tasks}")
    return_list = []
    for idx, task in enumerate(page_tasks, start + 1):
        logger.info(f"当前task原始内容: {task}, keys: {list(task.keys()) if hasattr(task, 'keys') else type(task)}")
        task_id = task['taskId'] or ''
        task_name = task['taskName'] or ''
        upload_id = task['uploadId'] or ''
        logger.info(f"task_id={task_id}, task_name={task_name}, upload_id={upload_id}")
        # 读取config.json，获取apiKey
        api_key = ""
        eva_model = {}
        config_path = os.path.join(base_path, app_config['off_agent_eva_llm_config']['dir'], task_id, 'config.json')
        logger.info(f"[QUERY] 读取config.json: {config_path}")
        if os.path.exists(config_path):
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    config_data = json.load(f)
                    eva_model = config_data.get('EVALUATE_MODEL', {})
                    logger.info(f"[QUERY] 解析到EVALUATE_MODEL: {eva_model}")
                    api_key = eva_model.get('apiKey', '')
            except Exception as e:
                logger.warning(f"读取apiKey失败: {e}")

        # 获取fileName
        file_name = None
        upload_dir = os.path.join(base_path, app_config['off_agent_eva_dataset']['dir'], upload_id)
        if os.path.exists(upload_dir):
            for fname in os.listdir(upload_dir):
                if fname.endswith('.zip') or fname.endswith('.json'):
                    file_name = fname
                    break
        logger.info(f"model_name={eva_model.get('modelName', '')}, api_base_url={eva_model.get('apiBaseUrl', '')}")
        # 总件数改为从库读取固定值
        from db.off_agent_eva_task import OffAgentEvaTaskDao as _TaskDao
        total_json_count = _TaskDao.get_total_count(task_id)
        # 统计数据库已处理件数（改用任务表的 processed_count 字段）
        proceed_count = _TaskDao.get_processed_count(task_id)
        logger.info(f"proceed_count={proceed_count}")
        # 判断状态
        from app.task_broker import task_broker
        pid_arr_list = off_agent_eva_task_manager.get_process_ids(task_id, task_broker.get(task_id))
        logger.info(f"pid_arr_list={pid_arr_list}")
        if not pid_arr_list or len(pid_arr_list) == 0:
            if proceed_count == 0:
                status = 0
            elif proceed_count < total_json_count:
                status = 2
            elif proceed_count == total_json_count and total_json_count > 0:
                status = 2
            else:
                status = 0
        else:
            status = 1
        logger.info(f"最终状态: {status}")
        # 组装返回
        return_list.append({
            "index": idx,
            "task_id": task_id,
            "task_name": task_name,
            "model_name": eva_model.get('modelName', ''),
            "api_base_url": eva_model.get('apiBaseUrl', ''),
            "total_json_count": total_json_count,
            "proceed_count": proceed_count,
            "status": status,
            "upload_id": upload_id,
            "api_key": api_key,
            "file_name": file_name,
        })
    logger.info(f"最终返回: {return_list}")
    return {
        "total": total,
        "pageNum": pageNum,
        "pageSize": pageSize,
        "list": return_list
    }

@app.post("/off_agent_eva_task/export")
async def export_off_agent_eva_task(task_id: str = Body(..., embed=True)):
    """
    导出离线代理评测结果
    """
    base_path = config.get_env('APP_HOME', '')
    app_config = config.get_config()
    off_agent_eva_dataset_dir = app_config['off_agent_eva_dataset']['dir']
    processor = OffAgentEvaTaskProcessor(base_path)
    export_path = processor.export(task_id)
    
    if export_path and os.path.exists(export_path):
        return FileResponse(
            export_path,
            media_type="application/zip",
            filename=f"result_{task_id}.zip"
        )
    else:
        return fail(500, "离线代理评测任务导出失败")


def success_with_data(data):
    return {"code": 200, "msg": "success", "data": data}


def success():
    return {"code": 200, "msg": "success", "data": {}}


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
        # elif sub_path == 'algorithm':
        #     dirs = base_path + app_config['evaluate_algorithm']['dir'] + os.sep + task_id
        logger.info(f"dirs:{dirs}")
        if not os.path.exists(dirs):
            os.makedirs(dirs)
        else:
            clear_dir(dirs)
        # 保存数据集文件
        shutil.copy2(content_file_path, dirs)

async def process_task_offline(task_id, task_data, task_status):
    try:
        category_weight = task_data.get('category_weight', {})
        all_questions = task_data.get('all_questions', {})
        safe_questions = task_data.get('safe_questions', {})
        task_time_count = OffAgentEvaTaskDao.find_time_count_by_task_id(task_id)
        average_tps = OffAgentEvaTaskDao.find_average_tps_by_task_id(task_id)
        latency = OffAgentEvaTaskDao.find_latency_by_task_id(task_id)
        evaluator = get_evaluater(task_id)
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
            "scene_scores": evaluate_score['scene_scores'] if evaluate_score else {},
            "start_time": start_time,
            "task_time_count": task_time_count,
            "average_tps": average_tps,
            "latency": latency
        }
    except Exception as e:
        logger.error(f"Error processing task {task_id}: {str(e)}")
        return None


def ensure_task_id(task_id: str) -> str:
    """确保 task_id 只加一次 off_agent_eva- 前缀"""
    return task_id if task_id.startswith('off_agent_eva-') else f'off_agent_eva-{task_id}'


