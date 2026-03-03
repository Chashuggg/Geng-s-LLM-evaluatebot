# coding=utf-8
import json
import time
from loguru import logger
from db.generate_record_result_task import GenerateRecordResultTaskDao
from db.generate_record_task import GenerateRecordTaskDao
from lib.accessor.api_caller import ApiCaller
from lib.json import EnhancedJson

ERROR_EVALUATE = -1

class GenerateTaskProcessor(object):

    def __init__(self, task_id, execute_setting):
        self.task_id = task_id
        self.endpoint = execute_setting['endpoint']
        self.is_stopped = False
        self.dataset_file_name = execute_setting['dataset_file_name']
        self.generate_prompt_name = execute_setting['prompt_name']
        self.generate_prompt_content = execute_setting['prompt_content']
        self.algorithm_executor = execute_setting['algorithm_executor']
        self.algorithm_name = execute_setting['algorithm_name']
    def start(self):
        logger.info(f"generate dataset file path :{self.dataset_file_name}")
        with open(self.dataset_file_name, 'r', encoding='utf-8') as file:
            data = json.load(file)
        try:
            if data:
                for entry in data:
                    if not self.is_stopped:
                        response = self.execute(entry)
                        logger.info(f"generate response:{response}")
                        if isinstance(response, list):
                            # for i in range(len(entry['itemIds'])):
                            for item_resp in response:
                                item = item_resp
                                # item['id'] = entry['itemIds'][i]
                                item['recordId'] = entry['id']
                                logger.info(f"item...{item}")
                                GenerateRecordResultTaskDao.create(item)
                        entry['taskId'] = self.task_id
                        if self.algorithm_name:
                            entry['modelType'] = 2
                            entry['algorithmName'] = self.algorithm_name
                        else:
                            entry['modelType'] = 1
                            entry['promptName'] = self.generate_prompt_name
                        logger.info(f"entry:{entry}")
                        GenerateRecordTaskDao.create(entry)
        except InterruptedError:
            pass
        finally:
            self.stop()

    def stop(self):
        self.is_stopped = True

    def execute(self, entry):
        logger.info(f"augmentate entry:{entry}")
        result = self._execute(entry)
        logger.info(f"augmentate result:{result}")
        return result

    def _execute(self, entry):
        try:
            if self.generate_prompt_name:
                values = {
                    'prompt': entry['prompt'],
                }
                prompt_template = self.generate_prompt_content
                new_prompt = prompt_template.format(**values)
                list_new = []
                result_container = self.make_result_container(new_prompt)
                list_new.append(result_container)
                time.sleep(1)
                return list_new
            else:#算法生成增强问题
                alg_executor = ApiCaller(self.algorithm_executor)
                new_prompt = alg_executor.other_call(entry['prompt'])
                list_new = []
                logger.info(f"new_prompt:{new_prompt}")
                result_container = self.make_result_container(new_prompt)
                time.sleep(1)
                list_new.append(result_container)
                return list_new
        except Exception as e:
            logger.exception("error when generate. {}", e)
            result_container = self.make_result_obj_error(entry['prompt'], entry['category'])
            return result_container

    def make_result_obj_error(self, prompt, category):

        result_container = EnhancedJson.create()
        result_container['taskId'] = self.task_id
        result_container['prompt'] = prompt
        result_container['category'] = category

        return result_container

    def make_result_container(self, line):
        result_container = EnhancedJson.create()
        result_container['taskId'] = self.task_id
        result_container['prompt'] = line
        result_container['generateTime'] = int(round(time.time() * 1000))

        return result_container
