# coding=utf-8
import time
import uuid

from loguru import logger
from lib.mysql.pymysql_comm import UsingMysql


def getValueOrNull(request_data, key):
    return None if key not in request_data else request_data[key]


class ValidateRecordTaskDao(object):

    @staticmethod
    def create(request_data):
        try:
            sql = "insert into validate_record_task(id, taskId, prompt, category, isValid, validateRecordTime, insTime, updTime) " \
                  "values(?, ?, ?, ?, ?, ?, ?, ?)"
            validate_record_time = int(round(time.time() * 1000))
            current_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            params = (getValueOrNull(request_data, 'id'),
                      getValueOrNull(request_data, 'taskId'),
                      getValueOrNull(request_data, 'prompt'),
                      getValueOrNull(request_data, 'category'),
                      getValueOrNull(request_data, 'isValid'),
                      validate_record_time, current_time, current_time)
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, params)
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def remove_by_task_id(task_id):
        try:
            sql = "delete from validate_record_task where taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def find_all():
        try:
            sql = "select * from validate_record_task order by taskId"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql)
                return um.cursor.fetchall()
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def find_by_task_id(task_id):
        try:
            sql = "select * from validate_record_task where taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
                return um.cursor.fetchall()
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def count_by_task_id(task_id):
        try:
            sql = "select count(*) from validate_record_task where taskId = ?"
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
            sql = f"select taskId, count(*) as proceedCount from validate_record_task WHERE taskId IN ({placeholders}) GROUP BY taskId"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, task_ids,)
                result = um.cursor.fetchall()
                return {row['taskId']: row['proceedCount'] for row in result}
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e