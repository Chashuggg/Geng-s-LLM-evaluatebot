# coding=utf-8
import time
import datetime
from loguru import logger
from lib.mysql.pymysql_comm import UsingMysql


def getValueOrNull(request_data, key):
    return None if key not in request_data else request_data[key]


class GenerateRecordTaskDao(object):

    @staticmethod
    def create(request_data):
        try:
            sql = "insert into generate_record_task(id, taskId, prompt, category, modelType, promptName, algorithmName, generateRecordTime, insTime, updTime) " \
                  "values(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
            current_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            generateRecordTime = int(round(time.time() * 1000))
            params = (getValueOrNull(request_data, 'id'),
                      getValueOrNull(request_data, 'taskId'),
                      getValueOrNull(request_data, 'prompt'),
                      getValueOrNull(request_data, 'category'),
                      getValueOrNull(request_data, 'modelType'),
                      getValueOrNull(request_data, 'promptName'),
                      getValueOrNull(request_data, 'algorithmName'),
                      generateRecordTime,
                      current_time, current_time)
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, params)
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def remove_by_task_id(task_id):
        try:
            sql = "delete from generate_record_task where taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def find_by_task_id(task_id):
        try:
            sql = "select * from generate_record_task where taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
                return um.cursor.fetchall()
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def count_by_task_id(task_id):
        try:
            sql = "select count(*) from generate_record_task where taskId = ?"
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
    def get_records_trend(start_time, end_time):
            # 构建SQL查询
        sql = "select count(*) from generate_record_task where generateRecordTime >= ? and generateRecordTime <= ?"
        with UsingMysql(log_time=True) as um:
            um.cursor.execute(sql, (start_time, end_time))
            records = um.cursor.fetchone()
            if records:
                return records[0]
            else:
                return 0

    @staticmethod
    def get_total_count(start_time, end_time):
            # 构建SQL查询
        sql = "select count(*) from generate_record_task where generateRecordTime >= ? and generateRecordTime <= ?"
        with UsingMysql(log_time=True) as um:
            um.cursor.execute(sql, (start_time, end_time))
            records = um.cursor.fetchone()
            if records:
                return records[0]
            else:
                return 0