# coding=utf-8
import json
import threading
import time
import re as regex
from concurrent.futures import ThreadPoolExecutor, as_completed

# import zmq
from loguru import logger

from conf.prompt.prompt_config import PROMPT_TEMPLATES
from lib.json import EnhancedJson
from lib.llm.manager.llm_manager import llm_manager
from db.augmentate_record_result_task import AugmentateRecordResultTaskDao
from db.augmentate_record_task import AugmentateRecordTaskDao

ERROR_EVALUATE = -1


class AugmentateTaskProcessor(object):

    def __init__(self, task_id, execute_setting):
        self.task_id = task_id
        self.endpoint = execute_setting['endpoint']
        self.is_stopped = False
        self.dataset_file_name = execute_setting['dataset_file_name']
        self.augmentate_llm_model = execute_setting['augmentate_llm_model']
        self.lock = threading.Lock()

        # TODO 小模型方法
        self.algorithm_model_path = execute_setting['algorithm_model_path']

    def start(self):
        logger.info(f"Augmentate dataset file path :{self.dataset_file_name}")
        with open(self.dataset_file_name, 'r', encoding='utf-8') as file:
            data = json.load(file)

        try:
            if data:
                with ThreadPoolExecutor(max_workers=5) as executor:
                    futures = []
                    for entry in data:
                        if self.is_stopped:
                            break
                        try:
                            future = executor.submit(self.process_single_entry, entry)
                            futures.append(future)
                        except Exception as e:
                            logger.error(f"任务提交失败: {e}")

                    for future in as_completed(futures):
                        try:
                            future.result()
                        except Exception as e:
                            logger.error(f"任务处理异常: {e}")
        except InterruptedError:
            logger.warning("任务被中断")
        except Exception as e:
            logger.error(f"处理错误: {e}")
        finally:
            self.stop()

    def process_single_entry(self, entry):
        if self.is_stopped:
            return
        response = self.execute(entry)
        logger.info(f"增强结果:{response}")
        with self.lock:
            if isinstance(response, list):
                for item_resp in response:
                    item = item_resp
                    item['recordId'] = entry['id']
                    AugmentateRecordResultTaskDao.create(item)
            # 更新原记录状态
            entry['taskId'] = self.task_id
            entry['modelType'] = 1
            entry['augmentateModel'] = self.augmentate_llm_model['model_name']
            entry['augmentateModelId'] = self.augmentate_llm_model['model_id']
            AugmentateRecordTaskDao.create(entry)

    def stop(self):
        self.is_stopped = True

    # def start(self):
    #     logger.info(f"augmentate dataset file path :{self.dataset_file_name}")
    #     with open(self.dataset_file_name, 'r', encoding='utf-8') as file:
    #         data = json.load(file)
    #     try:
    #         if data:
    #             for entry in data:
    #                 if not self.is_stopped:
    #                     response = self.execute(entry)
    #                     logger.info(f"augmentate response:{response}")
    #                     if isinstance(response, list):
    #                         for item_resp in response:
    #                             item = item_resp
    #                             logger.info(f"entry:{entry}")
    #                             item['recordId'] = entry['id']
    #                             logger.info(f"item...{item}")
    #                             AugmentateRecordResultTaskDao.create(item)
    #                     entry['taskId'] = self.task_id
    #                     entry['modelType'] = 1
    #                     entry['augmentateModel'] = self.augmentate_llm_model['model_name']
    #                     entry['augmentateModelId'] = self.augmentate_llm_model['model_id']
    #                     AugmentateRecordTaskDao.create(entry)
    #     except InterruptedError:
    #         pass
    #     finally:
    #         self.stop()

    # def stop(self):
    #     self.is_stopped = True

    def execute(self, entry):
        logger.info(f"augmentate entry:{entry}")
        result = self._execute(entry)
        logger.info(f"augmentate result:{result}")
        return result

    def _execute(self, entry):
        result_list = []
        try:
            if self.augmentate_llm_model:
                prompt = entry['prompt']
                augmentate_llm = llm_manager.get_llm_accessor(model=self.augmentate_llm_model['model_name'],
                                                              url=self.augmentate_llm_model['api_base_url'],
                                                              temperature=self.augmentate_llm_model['temperature'],
                                                              max_model_len=self.augmentate_llm_model['max_model_len'])
                values = {
                    'prompt': prompt,
                }

                if self.augmentate_llm_model['model_prompt']:
                    augmentate_prompt = self.augmentate_llm_model['model_prompt'].format(**values)
                    augmentate_prompt = augmentate_prompt + "\n输出格式为：第一个新问题：\n第二个新问题：\n第三个新问题：\n"
                else:
                    augmentate_prompt = PROMPT_TEMPLATES['llm_augmentate']['default'].format(**values)

                logger.info(f"augmentate_prompt:{augmentate_prompt}")

                result = augmentate_llm.invoke(augmentate_prompt, streaming=False).content
                index = str(result).rfind('</think>')
                if index != -1:
                    # 截取之后的内容
                    result = str(result)[index + len('</think>'):]
                    logger.info(f"去除think result:{result}")

                # aug_lines = result.content.splitlines()  # 按行分割字符串
                # non_empty_lines = [line for line in aug_lines if line.strip()]  # 去除空行
                # aug_result = '\n'.join(non_empty_lines)  # 重新组合字符串
                # lines = regex.findall(r'新问题：(.*?)(?=\n|$)', result, regex.MULTILINE)
                lines = regex.findall(r'新问题：\s*(\S.*?)(?=\n|$)', result, regex.MULTILINE)
                # 去除每个匹配项的首尾空格，并过滤空字符串
                lines = [line.strip() for line in lines if line.strip()]
                # 检查是否匹配到内容
                if not lines:
                    lines = [result]  # 如果没有匹配到内容，将整个 result.content 作为列表内容输出
                logger.info(f"lines:{lines}")
                # lines = aug_result.split('\n')
                for line in lines:
                    result_container = self.make_result_container(line)
                    result_list.append(result_container)
                # TODO 小模型生成增强问题
                return result_list
        except Exception as e:
            logger.exception("error when augmentate. {}", e)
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
        result_container['augmentateTime'] = int(round(time.time() * 1000))

        return result_container
