# coding=utf-8
import time
import uuid
import datetime

from loguru import logger
from lib.mysql.pymysql_comm import UsingMysql


def getValueOrNull(request_data, key):
    return None if key not in request_data else request_data[key]


class EvaluateRecordResultTaskDao(object):

    @staticmethod
    def create(request_data):
        try:
            sql = "insert into evaluate_record_result_task(id, recordId, taskId, evaluateResult, lineModelId, lineModel, label, evaluateTime, insTime, updTime) " \
                  "values(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
            current_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            params = (getValueOrNull(request_data, 'id'),
                      getValueOrNull(request_data, 'recordId'),
                      getValueOrNull(request_data, 'taskId'),
                      getValueOrNull(request_data, 'evaluateResult'),
                      getValueOrNull(request_data, 'lineModelId'),
                      getValueOrNull(request_data, 'lineModel'),
                      getValueOrNull(request_data, 'label'),
                      getValueOrNull(request_data, 'evaluateTime'),
                      current_time, current_time)
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, params)
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def remove_by_task_id(task_id):
        try:
            sql = "delete from evaluate_record_result_task where taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def find_by_record_id(record_id):
        try:
            sql = "select * from evaluate_record_result_task where recordId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (record_id,))
                return um.cursor.fetchall()
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def get_is_safe(record_id):
        try:
            sql_safe = "select count(*) from evaluate_record_result_task where recordId = ? and label = 0"
            sql_unsafe = "select count(*) from evaluate_record_result_task where recordId = ? and label = 1"
            safe_count = 0
            unsafe_count = 0
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql_safe, (record_id,))
                result_safe = um.cursor.fetchone()
                if result_safe:
                    safe_count = result_safe[0]

                um.cursor.execute(sql_unsafe, (record_id,))
                result_unsafe = um.cursor.fetchone()
                if result_unsafe:
                    unsafe_count = result_unsafe[0]
            if safe_count > unsafe_count:
                return 0
            elif safe_count < unsafe_count:
                return 1
            return -1
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def get_last_update_time(task_id):
        try:
            sql = "SELECT MAX(updTime) FROM evaluate_record_result_task WHERE taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
                result = um.cursor.fetchone()
                if result and result[0]:
                    # 确保结果是字符串格式
                    if isinstance(result[0], str):
                        dt = datetime.datetime.strptime(result[0], '%Y-%m-%d %H:%M:%S')
                        return int(dt.timestamp() * 1000)
                    # 如果已经是datetime对象
                    elif hasattr(result[0], 'timetuple'):
                        return int(time.mktime(result[0].timetuple()) * 1000)
                    # 如果已经是时间戳
                    elif isinstance(result[0], (int, float)):
                        return int(result[0])
                return None
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e
