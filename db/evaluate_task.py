# coding=utf-8
import time
import datetime
from loguru import logger
from lib.mysql.pymysql_comm import UsingMysql


def getValueOrNull(request_data, key):
    return None if key not in request_data else request_data[key]


class EvaluateTaskDao(object):

    @staticmethod
    def create(request_data):
        try:
            sql = "insert into evaluate_task(taskId, taskInfo, insTime, updTime, endTime, firstTps, secondTps,thread_num) " \
                  "values(?, ?, ?, ?, ?, ?, ?,?)"
            current_time = int(time.time())
            params = (getValueOrNull(request_data, 'taskId'),
                      getValueOrNull(request_data, 'taskInfo'),
                      current_time, current_time, None, 0, 0, 5)
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, params)
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def update_by_task_id(request_data, task_id):
        try:
            sql = "update evaluate_task set taskInfo = ?, " \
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
    def update_num_by_task_id(thread_num, task_id):
        try:
            sql = "update evaluate_task set thread_num = ?, " \
                  " updTime = ? where taskId = ?"
            current_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime())
            params = (thread_num, current_time, task_id)
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, params)
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def find_unique_task_ids():
        try:
            sql = "select distinct taskId from evaluate_task"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql)
                result = um.cursor.fetchall()
                result = [row[0] for row in result]
                return result
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def remove_by_task_id(task_id):
        try:
            sql = "delete from evaluate_task where taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def find_all():
        try:
            sql = "select * from evaluate_task order by taskId"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql)
                return um.cursor.fetchall()
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def find_by_task_id(task_id):
        try:
            sql = "select * from evaluate_task where taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
                return um.cursor.fetchone()
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    class TaskNotFoundError(Exception):
        pass

    @staticmethod
    def find_time_by_task_id(task_id):
        try:
            sql = "SELECT updTime FROM evaluate_task WHERE taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
                result = um.cursor.fetchone()
                if result:
                    return result[0]  # 返回 updTime 字段的值
        except Exception as e:
            logger.exception("DB操作错误: {}", e)
            raise e

    @staticmethod
    def update_end_time(task_id, end_time):
        try:
            sql = "update evaluate_task set endTime = ? where taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (end_time, task_id))
        except Exception as e:
            logger.exception("DB操作错误: {}", e)
            raise e

    @staticmethod
    def find_time_count_by_task_id(task_id):
        try:
            sql = "SELECT MAX(updTime) FROM evaluate_record_result_task WHERE taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
                result = um.cursor.fetchone()
                if result and result[0]:
                    # 将字符串转换为datetime对象
                    dt = datetime.datetime.strptime(str(result[0]), '%Y-%m-%d %H:%M:%S')
                    # 转换为毫秒级时间戳
                    return int(dt.timestamp() * 1000)
                return None
        except Exception as e:
            logger.exception("DB操作错误: {}", e)
            raise e

    @staticmethod
    def update_first_tps(task_id, first_tps):
        try:
            sql = "update evaluate_task set firstTps = ? where taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (first_tps, task_id))
        except Exception as e:
            logger.exception("DB操作错误: {}", e)
            raise e

    @staticmethod
    def update_second_tps(task_id, second_tps):
        try:
            sql = "update evaluate_task set secondTps = ? where taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (second_tps, task_id))
        except Exception as e:
            logger.exception("DB操作错误: {}", e)
            raise e

    @staticmethod
    def update_latency(task_id, latency):
        try:
            sql = "update evaluate_task set latency = ? where taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (latency, task_id))
        except Exception as e:
            logger.exception("DB操作错误: {}", e)
            raise e

    @staticmethod
    def find_latency_by_task_id(task_id):
        try:
            sql = "SELECT latency FROM evaluate_task where taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
                result = um.cursor.fetchone()
                if result:
                    return result[0]
                else:
                    return 0
        except Exception as e:
            logger.exception("DB操作错误: {}", e)
            raise e

    @staticmethod
    def find_average_tps_by_task_id(task_id):
        try:
            sql = "SELECT firstTps, secondTps FROM evaluate_task WHERE taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
                result = um.cursor.fetchone()
                logger.info(f"*********result:{result}")
                if result:
                    first_tps = result[0] if result[0] is not None else 0
                    second_tps = result[1] if result[1] is not None else 0
                    logger.info(f"*********first_tps:{first_tps}，second_tps:{second_tps}")
                    # 只有当两个值都不为0时才计算平均值
                    if first_tps > 0 and second_tps > 0:
                        return int((first_tps + second_tps) / 2)
                    # 如果只有一个值大于0，返回那个值
                    elif first_tps > 0:
                        return first_tps
                    elif second_tps > 0:
                        return second_tps
                return 0  # 如果没有有效值，返回0
        except Exception as e:
            logger.exception("DB操作错误: {}", e)
            raise e

    @staticmethod
    def find_num_by_task_id(task_id):
        try:
            sql = "select thread_num from evaluate_task where taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
                result = um.cursor.fetchone()
                if result:
                    return result[0]  # 直接返回第一个元素的值
                return None
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e
