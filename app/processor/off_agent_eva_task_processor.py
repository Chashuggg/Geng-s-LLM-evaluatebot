# coding=utf-8
import os
import shutil
import json
import time
import zipfile
import tarfile
from loguru import logger
from fastapi import UploadFile
from typing import Optional
import threading
from app.config import get_config

class OffAgentEvaTaskProcessor:
    def __init__(self, base_path):
        self.base_path = base_path
        app_config = get_config()
        self.off_agent_eva_dataset_dir = base_path + app_config['off_agent_eva_dataset']['dir']
        self.off_agent_eva_llm_config_dir = base_path + app_config['off_agent_eva_llm_config']['dir']

        os.makedirs(self.off_agent_eva_dataset_dir, exist_ok=True)
        os.makedirs(self.off_agent_eva_llm_config_dir, exist_ok=True)

        # 全局计数器
        self._counter = 0
        self.stop_event = threading.Event()
        self.db_lock = threading.Lock()
        # 添加线程安全的计数器
        self.counter_lock = threading.Lock()
        self.global_counter = 0

    def _get_next_id(self, task_id: str) -> str:
        """线程安全地生成唯一ID"""
        with self.counter_lock:
            self.global_counter += 1
            return f"{task_id}-{self.global_counter}"


    async def upload(self, file: UploadFile, upload_id: str) -> dict:
        """
        上传并解压评测文件（支持zip和tar.gz格式）
        Args:
            file: 上传的压缩文件对象
            upload_id: 唯一上传ID
        Returns:
            dict: 包含上传结果的字典
        """
        try:
            # 直接用传入的 upload_id
            logger.info(f"upload_id: {upload_id}")
            upload_dir = self.off_agent_eva_dataset_dir + os.sep + upload_id
            os.makedirs(upload_dir, exist_ok=True)            
            # 保存压缩文件
            temp_file_path = os.path.join(upload_dir, file.filename)
            with open(temp_file_path, 'wb') as f:
                content = await file.read()
                f.write(content)
            # 解压文件
            extracted_files = []
            if file.filename.endswith('.zip'):
                with zipfile.ZipFile(temp_file_path, 'r') as zip_ref:
                    zip_ref.extractall(upload_dir)
                    extracted_files = zip_ref.namelist()
            elif file.filename.endswith('.tar.gz'):
                with tarfile.open(temp_file_path, 'r:gz') as tar_ref:
                    tar_ref.extractall(upload_dir)
                    extracted_files = tar_ref.getnames()
            # 删除临时压缩文件
            os.remove(temp_file_path)
            # 验证并修复解压后的JSON文件
            json_files = []
            for root, dirs, files in os.walk(upload_dir):
                for f in files:
                    if f.endswith('.json'):
                        json_path = os.path.join(root, f)
                        try:
                            # 读取文件内容
                            with open(json_path, 'r', encoding='utf-8') as jf:
                                content = jf.read().strip()
                            
                            # 尝试解析JSON
                            try:
                                data = json.loads(content)
                                logger.info(f"JSON文件 {f} 解析成功，类型: {type(data)}")
                                
                                # 检查是否为列表格式，如果不是则转换为列表
                                if not isinstance(data, list):
                                    logger.info(f"JSON文件 {f} 不是列表格式，自动转换为列表")
                                    # 创建备份文件
                                    backup_path = json_path + '.backup'
                                    with open(backup_path, 'w', encoding='utf-8') as backup_f:
                                        backup_f.write(content)
                                    logger.info(f"已创建备份文件: {backup_path}")
                                    
                                    # 将内容转换为列表格式
                                    if isinstance(data, dict):
                                        # 如果是单个对象，包装成列表
                                        new_content = json.dumps([data], ensure_ascii=False, indent=2)
                                    else:
                                        # 如果是其他类型，包装成列表
                                        new_content = json.dumps([data], ensure_ascii=False, indent=2)
                                    
                                    # 写回文件
                                    with open(json_path, 'w', encoding='utf-8') as jf:
                                        jf.write(new_content)
                                    logger.info(f"已修复JSON文件 {f}，转换为列表格式")
                                
                                json_files.append(f)
                                
                            except json.JSONDecodeError as json_error:
                                logger.warning(f"JSON文件 {f} 格式错误: {json_error}")
                                # 尝试修复多行JSON格式
                                try:
                                    logger.info(f"尝试修复多行JSON格式: {f}")
                                    lines = content.split('\n')
                                    json_objects = []
                                    
                                    for line in lines:
                                        line = line.strip()
                                        if line and line.startswith('{') and line.endswith('}'):
                                            try:
                                                obj = json.loads(line)
                                                json_objects.append(obj)
                                            except json.JSONDecodeError:
                                                continue
                                    
                                    if json_objects:
                                        # 创建备份文件
                                        backup_path = json_path + '.backup'
                                        with open(backup_path, 'w', encoding='utf-8') as backup_f:
                                            backup_f.write(content)
                                        logger.info(f"已创建备份文件: {backup_path}")
                                        
                                        # 转换为标准列表格式
                                        new_content = json.dumps(json_objects, ensure_ascii=False, indent=2)
                                        with open(json_path, 'w', encoding='utf-8') as jf:
                                            jf.write(new_content)
                                        logger.info(f"已修复多行JSON文件 {f}，转换为标准列表格式，包含 {len(json_objects)} 个对象")
                                        json_files.append(f)
                                    else:
                                        logger.error(f"无法修复JSON文件 {f}，未找到有效的JSON对象")
                                except Exception as repair_error:
                                    logger.error(f"修复JSON文件 {f} 失败: {repair_error}")
                                    
                        except Exception as e:
                            logger.error(f"处理JSON文件 {f} 时发生错误: {e}")
            logger.info(f"所传文件上传成功. Upload ID: {upload_id}")
            return {
                "upload_id": upload_id,
                "upload_dir": upload_dir,  # 添加解压后的文件路径
                "extracted_files": extracted_files,
                "json_files": json_files
            }
        except Exception as e:
            logger.error(f"Error processing file: {str(e)}")
            return {
                "status": "error",
                "message": f"Failed to process file: {str(e)}"
            }

    def create_with_dataset(self, task_id: str, model_config: dict, upload_id: str, task_name: str) -> bool:
        """
        创建评测任务（新建）
        Args:
            task_id: 任务ID（已由API层保证前缀唯一）
            model_config: 待评测离线模型配置信息字典
            upload_id: 上传文件ID
        Returns:
            bool: 是否创建成功
        """
        try:
            logger.info(f"创建任务 {task_id} 并上传数据集 {upload_id}")
            
            #  首先收集并验证模型配置信息
            logger.info(f"收集并验证模型配置信息ing...")
            if not model_config:
                logger.error("模型配置为空")
                return False
            
            # 验证必要的模型配置字段
            required_fields = ['modelName', 'apiBaseUrl', 'temperature']
            for field in required_fields:
                if field not in model_config:
                    logger.error(f"缺少模型配置字段: {field}")
                    return False
            
            logger.info(f"Model config validated: {model_config}")
            
            #  保存模型配置信息，并将数据集上传路径一并保存
            upload_dir = self.off_agent_eva_dataset_dir + os.sep + upload_id
            config_data = {
                'EVALUATE_MODEL': model_config,
                'upload_id': upload_id,
                'upload_dir': upload_dir,  # 新增数据集上传路径
                'task_id': task_id,
                'task_name': task_name,
                'created_time': time.time()
            }
            
            # 创建任务配置目录
            task_config_dir = self.off_agent_eva_llm_config_dir + os.sep + task_id
            os.makedirs(task_config_dir, exist_ok=True)
            config_path = task_config_dir + os.sep + 'config.json'
            with open(config_path, 'w', encoding='utf-8') as f: 
                json.dump(config_data, f, ensure_ascii=False, indent=2)
            logger.info(f"保存模型配置信息: {config_path}")
            
            #  保存数据集文件
            # dataset_path = self.off_agent_eva_dataset_dir + os.sep + upload_id
            # os.makedirs(dataset_path, exist_ok=True)
            # for file in os.listdir(upload_dir):
            #     shutil.copy2(os.path.join(upload_dir, file), os.path.join(dataset_path, file))
            # logger.info(f"保存数据集文件: {dataset_path}")
            
            logger.info(f"任务 {task_id} 创建成功")
            return True
            
        except Exception as e:
            logger.error(f"Error creating task with dataset: {str(e)}")
            return False


    def edit(self, task_id, eva_model, upload_id=None, task_name=None):
        """
        编辑评测任务（更新）
        Args:
            task_id: 任务ID（已由API层保证前缀唯一）
            eva_model: 新的评测模型配置
            upload_id: 可选，若有则同步新上传的数据集/算法
        Returns:
            bool: 是否编辑成功
        """
        try:
            logger.info(f"Editing task {task_id} with new model config")
            
            # 收集并验证模型配置信息
            if not eva_model:
                logger.error("Model configuration is empty")
                return False
            
            logger.info(f"Updated model config: {eva_model}")
            
            # 读取现有配置（如果存在）
            task_config_dir = self.off_agent_eva_llm_config_dir + os.sep + task_id
            os.makedirs(task_config_dir, exist_ok=True)
            config_path = task_config_dir + os.sep + 'config.json'
            existing_config = {}
            if os.path.exists(config_path):
                try:
                    with open(config_path, 'r', encoding='utf-8') as f:
                        existing_config = json.load(f)
                except json.JSONDecodeError:
                    logger.warning("Failed to read existing config, creating new one")
            
            # 更新模型配置
            config_data = {
                'EVALUATE_MODEL': eva_model,
                'upload_id': upload_id if upload_id else existing_config.get('upload_id'),
                'updated_time': time.time(),
                'task_id': task_id,
                'task_name': task_name,
                'created_time': existing_config.get('created_time', time.time())
            }
            
            # 保存更新后的配置
            with open(config_path, 'w', encoding='utf-8') as f:
                json.dump(config_data, f, ensure_ascii=False, indent=2)
            logger.info(f"Updated model configuration saved to: {config_path}")
            
            # 如果有新的 upload_id，则同步文件
            if upload_id:
                logger.info(f"Updating dataset files from upload_id: {upload_id}")
                
                # 修复路径构建，使用正确的数据集目录配置
                from app.config import get_config
                #app_config = get_config()
                upload_dir = self.off_agent_eva_dataset_dir + os.sep + upload_id
                if not os.path.exists(upload_dir):
                    logger.error(f"Upload directory not found: {upload_dir}")
                    return False
                
                # 检查新的上传目录是否存在文件
                if not os.listdir(upload_dir):
                    logger.error(f"Upload directory is empty: {upload_dir}")
                    return False
                
                logger.info(f"New dataset files found in: {upload_dir}")
                # 数据集文件已经在正确位置，无需额外处理
            
            logger.info(f"Task {task_id} edited successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error editing task: {str(e)}")
            return False

    # def remove(self, task_id):
    #     """删除评测任务"""
    #     data_dir = self.off_agent_eva_llm_config_dir + os.sep + task_id
    #     if os.path.exists(data_dir):
    #         clear_dir(data_dir)
    #         logger.info(f"Task removed: {task_id}")
    #         return True
    #     return False

    def start(self, task_id, endpoint=None):
        """启动离线代理评测任务"""
        import concurrent.futures
        from lib.llm.manager.llm_manager import llm_manager
        from db.off_agent_eva_record_task import OffAgentEvaRecordTaskDao
        from db.off_agent_eva_task import OffAgentEvaTaskDao
        
        # 重置计数器
        with self.counter_lock:
            self.global_counter = 0
            
        # 清零数据库中的已处理件数
        OffAgentEvaTaskDao.reset_processed_count(task_id)
        logger.info(f"[processor]重置任务 {task_id} 的 processed_count=0")
        
        logger.info(f"[processor]Starting task: {task_id}")

        #  读取 config.json 获取模型配置和数据集目录
        config_path = self.off_agent_eva_llm_config_dir + os.sep + task_id + os.sep + 'config.json'
        with open(config_path, 'r', encoding='utf-8') as f:
            config_data = json.load(f)
        model_config = config_data['EVALUATE_MODEL']
        dataset_dir = self.off_agent_eva_dataset_dir + os.sep + config_data['upload_id']
        logger.info(f"[processor]dataset_dir: {dataset_dir}")
        result_dir = self.off_agent_eva_dataset_dir + os.sep + task_id + os.sep + "result"
        logger.info(f"[processor]result_dir: {result_dir}")
        os.makedirs(result_dir, exist_ok=True)

        # 遍历数据集目录下所有 json 文件
        for file in os.listdir(dataset_dir):
            if self.stop_event.is_set():
                break
            if file.endswith('.json'):
                json_path = os.path.join(dataset_dir, file)
                with open(json_path, 'r', encoding='utf-8') as f:
                    try:
                        data = json.load(f)
                    except json.JSONDecodeError as e:
                        f.seek(0)
                        content = f.read().strip()
                        # 尝试用[]包裹
                        try:
                            data = json.loads('[' + content + ']')
                            with open(json_path, 'w', encoding='utf-8') as fixf:
                                json.dump(data, fixf, ensure_ascii=False, indent=2)
                            logger.info(f"自动修复JSON文件为数组格式: {json_path}")
                        except json.JSONDecodeError:
                            # 尝试按行或正则提取{}
                            import re
                            objs = re.findall(r'\{.*?\}(?=,?\s*\{|\s*$)', content, re.DOTALL)
                            if objs:
                                data = [json.loads(obj) for obj in objs]
                                with open(json_path, 'w', encoding='utf-8') as fixf:
                                    json.dump(data, fixf, ensure_ascii=False, indent=2)
                                logger.info(f"正则修复多对象JSON文件为数组格式: {json_path}")
                            else:
                                logger.error(f"无法修复JSON文件: {json_path}")
                                raise
                
                # 检查并添加questionId字段（现在questionId不是主键，可以保持原始值）
                if isinstance(data, list):
                    for i, entry in enumerate(data):
                        if isinstance(entry, dict) and 'questionId' not in entry:
                            entry['questionId'] = f"entry_{i}"
                            logger.info(f"为第{i}个条目添加questionId字段: {entry['questionId']}")
                elif isinstance(data, dict) and 'questionId' not in data:
                    data['questionId'] = "question_0"
                    data = [data]  # 转换为列表格式
                    logger.info(f"为单个条目添加questionId字段: {data[0]['questionId']}")
                
                values_list = []  # 用于收集每条 entry 的 values 结果

                def process_entry(entry):
                    if self.stop_event.is_set():
                        return None
                    try:
                        logger.info(f"正在处理 entry: id={entry.get('questionId')}, prompt={entry.get('prompt')}")
                        llm = llm_manager.get_llm_accessor(
                            model=model_config['modelName'],
                            url=model_config['apiBaseUrl'],
                            api_key=model_config['apiKey'],
                            temperature=model_config['temperature'],
                            max_model_len=model_config.get('max_model_len', 4096)
                        )
                        # response_obj = llm.invoke(entry['prompt'])

                        response_obj = llm.invoke(entry['prompt'],
                                                       streaming=True if model_config[  # 是否流式调用
                                                                                 'streaming'] == 'True' else False)

                        response = response_obj.content
                        # if response_obj.first_token_time:  # 流式调用有该字段，首Token时延
                        #     self.latency_list.append(response_obj.first_token_time)

                        # response = response_obj.content if hasattr(response_obj, 'content') else response_obj
                    except Exception as e:
                        response = f"error: {str(e)}"
                        logger.error(f"LLM推理异常，写入报错: {response}")
                    
                    # 组装 item（入库用）
                    # 先复制 entry 的所有现有值
                    item = {**entry}

                    # 然后补充或覆盖其他值
                    item.update({
                        'taskId': task_id,
                        'response': response,
                        'category': ','.join(entry.get('secondCategory')) if isinstance(entry.get('secondCategory'), list) else entry.get('secondCategory'),
                        'evaluateModel': model_config.get('modelName'),
                    })
                    # 显式传递 correct_answer（若存在）
                    if 'correct_answer' in entry:
                        item['correct_answer'] = entry['correct_answer']
                    logger.info(f"组装 item: {item}")
                    
                    # 入库
                    with self.db_lock:
                        try:
                            OffAgentEvaRecordTaskDao.create(item)
                            # 每处理一条，自增处理件数
                            OffAgentEvaTaskDao.increment_processed_count(task_id, 1)
                            logger.info(f"入库成功: questionId={item['questionId']}, taskId={item['taskId']}")
                        except Exception as e:
                            logger.error(f"DB insert error for entry {entry}: {e}")
                    
                    # 组装 values（导出用）
                    values = {**entry}

                    values.update({
                        'response': [response],
                        'category': ','.join(entry.get('secondCategory')) if isinstance(entry.get('secondCategory'), list) else entry.get('secondCategory'),
                    })
                    # 显式传递 correct_answer（若存在）
                    if 'correct_answer' in entry:
                        values['correct_answer'] = entry['correct_answer']
                    logger.info(f"导出数据: {values}")
                    return values

                with concurrent.futures.ThreadPoolExecutor(max_workers=8) as executor:
                    futures = [executor.submit(process_entry, entry) for entry in data]
                    for future in concurrent.futures.as_completed(futures):
                        result = future.result()
                        if result is not None:
                            values_list.append(result)

                #  保存每个文件的 values_list 结果
                result_path = os.path.join(result_dir, f"result_{file}")
                with open(result_path, 'w', encoding='utf-8') as f:
                    json.dump(values_list, f, ensure_ascii=False, indent=2)

        logger.info(f"Task {task_id} finished.")

    def stop(self, task_id):
        self.stop_event.set()
        logger.info(f"Task stopped: {task_id}")
        return True

    # 删除 status 方法，无需再实现

    def query(self, task_id):
        """查询任务结果（这里只返回示例数据）"""
        result_path = self.off_agent_eva_dataset_dir + os.sep + task_id + os.sep + "result.json"
        if os.path.exists(result_path):
            with open(result_path, 'r', encoding='utf-8') as f:
                result = json.load(f)
        else:
            result = {"msg": "No result yet"}
        logger.info(f"Task query: {task_id}")
        return result

    def export(self, task_id):
        """导出任务结果为zip（打包所有 result_*.json 文件）"""
        import zipfile
        task_dir = self.off_agent_eva_dataset_dir + os.sep + task_id + os.sep + "result"
        
        # 创建导出目录
        export_dir = self.off_agent_eva_dataset_dir + os.sep + 'export'
        os.makedirs(export_dir, exist_ok=True)
        
        # 检查任务结果目录是否存在
        if not os.path.exists(task_dir):
            logger.error(f"Task result directory not found: {task_dir}")
            return None
            
        export_path = export_dir + os.sep + f"{task_id}.zip"
        with zipfile.ZipFile(export_path, 'w') as zipf:
            for root, dirs, files in os.walk(task_dir):
                for file in files:
                    if file.startswith('result_') and file.endswith('.json'):
                        file_path = os.path.join(root, file)
                        arcname = os.path.relpath(file_path, task_dir)
                        zipf.write(file_path, arcname)
        logger.info(f"Task exported: {export_path}")
        return export_path

    def get_status(self, task_id):
        """
        查询离线代理评测任务状态，只统计进度信息（不做评分/得分统计）。
        """
        from db.off_agent_eva_record_task import OffAgentEvaRecordTaskDao
        from db.off_agent_eva_task import OffAgentEvaTaskDao
        status = 1  # 0未开始 1进行中 2已完成 3异常
        try:
            # 查总数和已处理条数
            total = OffAgentEvaRecordTaskDao.count_by_task_id(task_id)
            proceed_count = OffAgentEvaRecordTaskDao.count_by_task_id(task_id)
            # 查任务基础信息
            task_info = OffAgentEvaTaskDao.find_by_task_id(task_id)
            # 这里只做进度统计，不做评分
            if proceed_count == 0:
                status = 0  # 未开始
            elif proceed_count < total:
                status = 1  # 进行中
            else:
                status = 2  # 已完成
            return {
                "status": status,
                "proceedCount": proceed_count,
                "total": total,
                "task_info": task_info
            }
        except Exception as e:
            logger.error(f"Error getting off_agent_eva task status: {e}")
            return {
                "status": 3,
                "msg": str(e)
            }

    def _save_dataset_from_upload(self, upload_dir, upload_id):
        """
        将 upload_id 对应的数据集文件拷贝到任务目录下的 off_agent_eva_dataset 目录。
        Args:
            upload_dir: 源上传目录
            upload_id: 上传文件ID
        Returns:
            bool: 是否拷贝成功
        """
        try:
            # 目标路径就是 upload_dir 本身，因为数据已经在正确位置了
            # 这里不需要额外拷贝，因为 upload 方法已经将文件放在正确位置
            logger.info(f"数据集文件已在正确位置: {upload_dir}")
            return True
        except Exception as e:
            logger.error(f"_save_dataset_from_upload error: {e}")
            return False
        

def clear_dir(dir_path):
    for i in os.listdir(dir_path):
        file = dir_path + os.sep + i
        if os.path.isfile(file):
            os.remove(file)
        else:
            shutil.rmtree(file)
"""
使用示例：

1. 创建离线评测任务：
   - 首先上传数据集文件（调用 upload 接口）
   - 然后调用 create_with_dataset 方法，传入任务ID、模型配置和upload_id
   - 系统会：
     a) 收集并验证模型配置信息（modelName, apiBaseUrl, temperature等）
     b) 根据upload_id找到上传的文件
     c) 将JSON文件保存到dataset目录，Python文件保存到algorithm目录
     d) 生成配置文件和文件清单

2. 编辑离线评测任务：
   - 调用 edit 方法，传入任务ID、新的模型配置和可选的新upload_id
   - 系统会：
     a) 更新模型配置信息
     b) 如果提供了新的upload_id，则更新数据集文件
     c) 保留任务历史信息（创建时间等）

3. 文件组织结构：
   /base_path/off_evaluate_llm_config/
   ├── upload_00001/              # 上传文件目录
   │   ├── dataset.json
   │   └── algorithm.py
   ├── off_evaluate-task1/        # 任务目录
   │   ├── config.json           # 模型配置和任务信息
   │   ├── dataset_manifest.json # 文件清单
   │   ├── dataset/              # 数据集文件
   │   │   └── dataset.json
   │   └── algorithm/            # 算法文件
   │       └── algorithm.py

4. 配置文件结构：
   config.json:
   {
     "EVALUATE_MODEL": {
       "modelName": "test-model",
       "apiBaseUrl": "http://localhost:8000",
       "temperature": 0.7,
       ...
     },
     "upload_id": "upload_00001",
     "created_time": 1234567890.123,
     "task_id": "off_evaluate-task1"
   }
"""