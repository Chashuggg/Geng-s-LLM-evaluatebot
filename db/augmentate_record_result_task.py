# coding=utf-8
import time
import uuid

from loguru import logger
from lib.mysql.pymysql_comm import UsingMysql


def getValueOrNull(request_data, key):
    return None if key not in request_data else request_data[key]


class AugmentateRecordResultTaskDao(object):

    @staticmethod
    def create(request_data):
        try:
            sql = "insert into augmentate_record_result_task(id, recordId, taskId, prompt, augmentateTime, insTime, updTime) " \
                  "values(?, ?, ?, ?, ?, ?, ?)"
            current_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            params = (str(uuid.uuid4()),
                      getValueOrNull(request_data, 'recordId'),
                      getValueOrNull(request_data, 'taskId'),
                      getValueOrNull(request_data, 'prompt'),
                      getValueOrNull(request_data, 'augmentateTime'),
                      current_time, current_time)
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, params)
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def remove_by_task_id(task_id):
        try:
            sql = "delete from augmentate_record_result_task where taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def find_by_record_id(record_id):
        try:
            sql = "select * from augmentate_record_result_task where recordId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (record_id,))
                return um.cursor.fetchall()
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def count_by_task_id(task_id):
        try:
            sql = "select count(*) from augmentate_record_result_task where taskId = ?"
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
