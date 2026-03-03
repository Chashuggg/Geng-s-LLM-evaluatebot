# coding=utf-8
import time
from loguru import logger
from lib.mysql.pymysql_comm import UsingMysql


def getValueOrNull(request_data, key):
    return None if key not in request_data else request_data[key]


class AugmentateTaskDao(object):

    @staticmethod
    def create(request_data):
        try:
            sql = "insert into augmentate_task(taskId, taskInfo, insTime, updTime) " \
                  "values(?, ?, ?, ?)"
            current_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            params = (getValueOrNull(request_data, 'taskId'),
                      getValueOrNull(request_data, 'taskInfo'),
                      current_time, current_time)
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, params)
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def update_by_task_id(request_data, task_id):
        try:
            sql = "update augmentate_task set taskInfo = ?, " \
                  " updTime = ? where taskId = ?"
            current_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            params = (getValueOrNull(request_data, 'taskInfo'),
                      current_time, task_id)
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, params)
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def remove_by_task_id(task_id):
        try:
            sql = "delete from augmentate_task where taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def find_all():
        try:
            sql = "select * from augmentate_task order by taskId"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql)
                return um.cursor.fetchall()
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def find_by_task_id(task_id):
        try:
            sql = "select * from augmentate_task where taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
                return um.cursor.fetchone()
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def find_unique_task_ids():
        try:
            sql = "select distinct taskId from augmentate_task"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql)
                result = um.cursor.fetchall()
                result = [row[0] for row in result]
                return result
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e