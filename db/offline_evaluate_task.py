# coding=utf-8
import time
import datetime
from functools import lru_cache

from loguru import logger
from lib.mysql.pymysql_comm import UsingMysql


def getValueOrNull(request_data, key):
    return None if key not in request_data else request_data[key]


class OfflineEvaluateTaskDao(object):


    @staticmethod
    def create(request_data):
        try:
            sql = "insert into offline_evaluate_task(taskId, insTime, updTime, endTime) " \
                  "values(?, ?, ?, ?)"
            current_time = int(time.time())
            params = (getValueOrNull(request_data, 'taskId'),
                      current_time, current_time, current_time)
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, params)
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def remove_by_task_id(task_id):
        try:
            sql = "delete from offline_evaluate_task where taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def update_by_task_id(data, task_id):
        """
        根据 task_id 更新任务信息
        Args:
            data: dict，包含要更新的字段
            task_id: 要更新的任务ID
        """
        try:
            # 这里只更新 taskId 字段
            sql = "UPDATE offline_evaluate_task SET taskId = ?, updTime = ? WHERE taskId = ?"
            upd_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (data.get('taskId'), upd_time, task_id))
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def find_by_task_id(task_id):
        try:
            sql = "select * from offline_evaluate_task where taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
                return um.cursor.fetchall()
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def count_by_task_id(task_id):
        try:
            sql = "select count(*) from offline_evaluate_task where taskId = ?"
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
            sql = f"select taskId, count(*) as proceed_count from offline_evaluate_task WHERE taskId IN ({placeholders}) GROUP BY taskId"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, task_ids,)
                result = um.cursor.fetchall()
                return {row['taskId']: row['proceed_count'] for row in result}
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def find_time_by_task_id(task_id):
        try:
            sql = "SELECT updTime FROM offline_evaluate_task WHERE taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
                result = um.cursor.fetchone()
                if result:
                    return result[0]  # 返回 updTime 字段的值
        except Exception as e:
            logger.exception("DB操作错误: {}", e)
            raise e

    @staticmethod
    def find_time_count_by_task_id(task_id):
        try:
            sql = "SELECT MAX(updTime) FROM offline_evaluate_record_result_task WHERE taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
                result = um.cursor.fetchone()
                if not result or not result[0]:
                    return None
                raw = result[0]
                # 1) 如果是数字（int/float）或纯数字字符串，按时间戳处理
                try:
                    if isinstance(raw, (int, float)):
                        ts = int(raw)
                    else:
                        s = str(raw).strip()
                        if s.isdigit():
                            ts = int(s)
                        else:
                            ts = None
                    if ts is not None:
                        # 小于 10^12 认为是秒级，转毫秒
                        return ts * 1000 if ts < 10**12 else ts
                except Exception:
                    pass
                # 2) 按常见的日期时间字符串尝试解析
                s = str(raw).strip()
                for fmt in ['%Y-%m-%d %H:%M:%S', '%Y/%m/%d %H:%M:%S']:
                    try:
                        dt = datetime.datetime.strptime(s, fmt)
                        return int(dt.timestamp() * 1000)
                    except Exception:
                        continue
                # 3) 兜底：无法解析
                return None
        except Exception as e:
            logger.exception("DB操作错误: {}", e)
            raise e

    @staticmethod
    def find_latency_by_task_id(task_id):
        try:
            # offline_evaluate_task 表没有 latency 字段，返回默认值 0
            # 如果需要计算延迟，可以从 offline_evaluate_record_result_task 表的 evaluateTime 字段计算
            return 0
        except Exception as e:
            logger.exception("DB操作错误: {}", e)
            raise e

    @staticmethod
    def find_average_tps_by_task_id(task_id):
        try:
            # sql = "SELECT secondTps FROM offline_evaluate_task WHERE taskId = ?"
            # with UsingMysql(log_time=True) as um:
            #     um.cursor.execute(sql, (task_id,))
            #     result = um.cursor.fetchone()
            #     logger.info(f"*********result:{result}")
            #     if result:
            #         second_tps = result[0] if result[0] is not None else 0
            #         logger.info(f"*second_tps:{second_tps}")
            #         # 只有当两个值都不为0时才计算平均值
            #         if second_tps > 0:
            #             return second_tps
                return 0  # 如果没有有效值，返回0
        except Exception as e:
            logger.exception("DB操作错误: {}", e)
            raise e


    @staticmethod
    def find_all_category_question(task_id):
        try:
            sql = "select category, id, score from offline_evaluate_task where taskId = ? and isSafe != -1" #排查处理异常的题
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
    def get_records_trend_batch(start_time, end_time, interval):
        sql = """
        SELECT (evaRecordTime / ?) * ? AS time_group, COUNT(*) 
        FROM offline_evaluate_task 
        WHERE evaRecordTime >= ? AND evaRecordTime <= ? 
        GROUP BY time_group
        """
        interval_ms = interval * 1000  # 转为毫秒
        with UsingMysql(log_time=True) as um:
            um.cursor.execute(sql, (interval_ms, interval_ms, start_time, end_time))
            records = um.cursor.fetchall()
            return {time_group: count for time_group, count in records}

    @staticmethod
    def find_unique_task_ids():
        try:
            sql = "select distinct taskId from offline_evaluate_task"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql)
                result = um.cursor.fetchall()
                unique_task_ids = [task_id[0] for task_id in result if task_id[0] is not None]
                logger.info(f"unique_task_ids:{unique_task_ids}")
                return unique_task_ids
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e
