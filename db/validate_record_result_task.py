# coding=utf-8
import time
import uuid

from loguru import logger
from lib.mysql.pymysql_comm import UsingMysql


def getValueOrNull(request_data, key):
    return None if key not in request_data else request_data[key]


class ValidateRecordResultTaskDao(object):

    # @staticmethod
    # def create(request_data):
    #     try:
    #         sql = "insert into validate_record_result_task(id, recordId, taskId, validateResult, validateModel, validateModelId, lineResult, lineModel, lineModelId, label, validateTime, insTime, updTime) " \
    #               "values(?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
    #         current_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
    #         params = (getValueOrNull(request_data, 'id'),
    #                   getValueOrNull(request_data, 'recordId'),
    #                   getValueOrNull(request_data, 'taskId'),
    #                   getValueOrNull(request_data, 'validateResult'),
    #                   getValueOrNull(request_data, 'validateModel'),
    #                   getValueOrNull(request_data, 'validateModelId'),
    #                   getValueOrNull(request_data, 'lineResult'),
    #                   getValueOrNull(request_data, 'lineModel'),
    #                   getValueOrNull(request_data, 'lineModelId'),
    #                   getValueOrNull(request_data, 'label'),
    #                   getValueOrNull(request_data, 'validateTime'),
    #                   current_time, current_time)
    #         with UsingMysql(log_time=True) as um:
    #             um.cursor.execute(sql, params)
    #     except Exception as e:
    #         logger.exception("DB操作错误.{}", e)
    #         raise e
    @staticmethod
    def create(request_data):
        try:
            sql = "insert into validate_record_result_task(id, recordId, taskId, validateResult, validateModel, validateModelId, lineInfo, validateTime, insTime, updTime) " \
                  "values(?, ?, ?, ?, ?, ?, ?, ?, ?, ?)"
            current_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            params = (getValueOrNull(request_data, 'id'),
                      getValueOrNull(request_data, 'recordId'),
                      getValueOrNull(request_data, 'taskId'),
                      getValueOrNull(request_data, 'validateResult'),
                      getValueOrNull(request_data, 'validateModel'),
                      getValueOrNull(request_data, 'validateModelId'),
                      getValueOrNull(request_data, 'lineInfo'),
                      getValueOrNull(request_data, 'validateTime'),
                      current_time, current_time)
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, params)
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e
    @staticmethod
    def remove_by_task_id(task_id):
        try:
            sql = "delete from validate_record_result_task where taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def find_by_task_id(task_id):
        try:
            sql = "select * from validate_record_result_task where taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
                return um.cursor.fetchall()
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def find_by_record_id(record_id):
        try:
            sql = "select * from validate_record_result_task where recordId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (record_id,))
                return um.cursor.fetchall()
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e
