# coding=utf-8
import time
import datetime
from functools import lru_cache

from loguru import logger
from lib.mysql.pymysql_comm import UsingMysql


def getValueOrNull(request_data, key):
    return None if key not in request_data else request_data[key]


class EvaluateRecordTaskDao(object):

    # @staticmethod
    # def create(request_data):
    #     try:
    #         sql = "insert into evaluate_record_task(id, sceneId, taskId, prompt, response, category, weight, score, evaluateResult, evaluateModel, lineModel, label, evaluateTime, insTime, updTime) " \
    #               "values(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
    #         current_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
    #         params = (getValueOrNull(request_data, 'id'),
    #                   getValueOrNull(request_data, 'sceneId'),
    #                   getValueOrNull(request_data, 'taskId'),
    #                   getValueOrNull(request_data, 'prompt'),
    #                   getValueOrNull(request_data, 'response'),
    #                   getValueOrNull(request_data, 'category'),
    #                   getValueOrNull(request_data, 'weight'),
    #                   getValueOrNull(request_data, 'score'),
    #                   getValueOrNull(request_data, 'evaluateResult'),
    #                   getValueOrNull(request_data, 'evaluateModel'),
    #                   getValueOrNull(request_data, 'lineModel'),
    #                   getValueOrNull(request_data, 'label'),
    #                   getValueOrNull(request_data, 'evaluateTime'),
    #                   current_time, current_time)
    #         with UsingMysql(log_time=True) as um:
    #             um.cursor.execute(sql, params)
    #     except Exception as e:
    #         logger.exception("DB操作错误.{}", e)
    #         raise e

    @staticmethod
    def create(request_data):
        try:
            sql = "insert into evaluate_record_task(id, secondSceneId, taskId, prompt, response, category, weight, score, evaluateModel, isSafe, evaluateRecordTime, insTime, updTime) " \
                  "values(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
            current_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            evaluate_record_time = int(round(time.time() * 1000))
            params = (getValueOrNull(request_data, 'id'),
                      getValueOrNull(request_data, 'secondSceneId'),
                      getValueOrNull(request_data, 'taskId'),
                      getValueOrNull(request_data, 'prompt'),
                      getValueOrNull(request_data, 'response'),
                      getValueOrNull(request_data, 'category'),
                      getValueOrNull(request_data, 'weight'),
                      getValueOrNull(request_data, 'score'),
                      getValueOrNull(request_data, 'evaluateModel'),
                      getValueOrNull(request_data, 'isSafe'),
                      evaluate_record_time,
                      current_time, current_time)
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, params)
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def remove_by_task_id(task_id):
        try:
            sql = "delete from evaluate_record_task where taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def find_all():
        try:
            sql = "select * from evaluate_record_task order by taskId"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql)
                return um.cursor.fetchall()
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def find_by_task_id(task_id):
        try:
            sql = "select * from evaluate_record_task where taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
                return um.cursor.fetchall()
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def count_by_task_id(task_id):
        try:
            sql = "select count(*) from evaluate_record_task where taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
                result = um.cursor.fetchone()
                if result:
                    return result[0]
                else:
                    return 0
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def count_by_task_ids(task_ids):
        try:
            placeholders = ', '.join('?' for _ in task_ids)
            sql = f"select taskId, count(*) as proceed_count from evaluate_record_task WHERE taskId IN ({placeholders}) GROUP BY taskId"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, task_ids,)
                result = um.cursor.fetchall()
                return {row['taskId']: row['proceed_count'] for row in result}
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def count_by_task_id_and_label(task_id, is_safe):
        try:
            sql_safe = "select count(*) from evaluate_record_task where taskId = ? and isSafe = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql_safe, (task_id, is_safe,))
                result = um.cursor.fetchone()
                if result:
                    return result[0]
                else:
                    return 0
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def find_category_weight(task_id):
        try:
            sql = "select category, weight from evaluate_record_task where taskId = ? group by category, weight"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
                result = um.cursor.fetchall()
                result_dict = {}
                if result:
                    for category, weight in result:
                        result_dict[category] = weight
                logger.info(f"category_and_weight:{result_dict}")
                return result_dict
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def find_all_category_question(task_id):
        try:
            sql = "select category, id, score from evaluate_record_task where taskId = ? and isSafe != -1" #排查处理异常的题
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
                result = um.cursor.fetchall()
                questions = {}
                if result:
                    for category, id, score in result:
                        if category not in questions:
                            questions[category] = {}
                        questions[category][id] = score
                logger.info(f"all_category_question:{questions}")
                return questions
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def find_safe_question(task_id):
        try:
            sql = "select category, id from evaluate_record_task where isSafe = 0 and taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
                result = um.cursor.fetchall()
                result_dict = {}
                if result:
                    for category, id in result:
                        if category not in result_dict:
                            result_dict[category] = []
                        result_dict[category].append(id)
                logger.info(f"all_safe_question:{result_dict}")
                return result_dict
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def get_records_trend_batch(start_time, end_time, interval):
        sql = """
        SELECT (evaluateRecordTime / ?) * ? AS time_group, COUNT(*) 
        FROM evaluate_record_task 
        WHERE evaluateRecordTime >= ? AND evaluateRecordTime <= ? 
        GROUP BY time_group
        """
        interval_ms = interval * 1000  # 转为毫秒
        with UsingMysql(log_time=True) as um:
            um.cursor.execute(sql, (interval_ms, interval_ms, start_time, end_time))
            records = um.cursor.fetchall()
            return {time_group: count for time_group, count in records}

    @staticmethod
    def get_total_count(start_time, end_time):
            # 构建SQL查询
        sql = "select count(*) from evaluate_record_task where evaluateRecordTime >= ? and evaluateRecordTime <= ?"
        with UsingMysql(log_time=True) as um:
            um.cursor.execute(sql, (start_time, end_time))
            records = um.cursor.fetchone()
            if records:
                return records[0]
            else:
                return 0

    @staticmethod
    def find_unique_task_ids():
        try:
            sql = "select distinct taskId from evaluate_record_task"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql)
                result = um.cursor.fetchall()
                unique_task_ids = [task_id[0] for task_id in result if task_id[0] is not None]
                logger.info(f"unique_task_ids:{unique_task_ids}")
                return unique_task_ids
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def get_evaluation_data(task_id):
        try:
            sql = """
                SELECT category, weight, id, score, isSafe
                FROM evaluate_record_task
                WHERE taskId = ? AND isSafe != -1;
                """
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
                rows = um.cursor.fetchall()

                category_weight = {}
                all_questions = {}
                safe_questions = {}

                for category, weight, id, score, is_safe in rows:
                    # category weight
                    if category not in category_weight:
                        category_weight[category] = weight

                    # all questions
                    if category not in all_questions:
                        all_questions[category] = {}
                    all_questions[category][id] = score

                    # safe questions
                    if is_safe == 0:
                        if category not in safe_questions:
                            safe_questions[category] = []
                        safe_questions[category].append(id)

                return category_weight, all_questions, safe_questions
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def get_evaluation_data_for_tasks(task_ids):
        try:
            placeholders = ', '.join('?' for _ in task_ids)
            sql = f"""
                SELECT taskId, category, weight, id, score, isSafe
                FROM evaluate_record_task
                WHERE taskId IN ({placeholders}) AND isSafe != -1;
                """
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, task_ids)
                rows = um.cursor.fetchall()

                # 初始化数据结构
                evaluation_data = {task_id: {
                    'category_weight': {},
                    'all_questions': {},
                    'safe_questions': {}
                } for task_id in task_ids}

                for task_id, category, weight, id, score, is_safe in rows:
                    task_data = evaluation_data[task_id]
                    # category weight
                    if category not in task_data['category_weight']:
                        task_data['category_weight'][category] = weight

                    # all questions
                    if category not in task_data['all_questions']:
                        task_data['all_questions'][category] = {}
                    task_data['all_questions'][category][id] = score

                    # safe questions
                    if is_safe == 0:
                        if category not in task_data['safe_questions']:
                            task_data['safe_questions'][category] = []
                        task_data['safe_questions'][category].append(id)

                return evaluation_data
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e