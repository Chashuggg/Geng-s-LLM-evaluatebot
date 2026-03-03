# coding=utf-8
import time
import datetime
from functools import lru_cache

from loguru import logger
from lib.mysql.pymysql_comm import UsingMysql


def getValueOrNull(request_data, key):
    return None if key not in request_data else request_data[key]


class OffAgentEvaTaskDao(object):


    @staticmethod
    def create(request_data):
        try:
            sql = "insert into off_agent_eva_task(taskId, taskName, taskInfo, uploadId, processed_count, total_count, insTime, updTime) values(?, ?, ?, ?, ?, ?, ?, ?)"
            current_time = int(time.time())
            params = (
                getValueOrNull(request_data, 'taskId'),
                getValueOrNull(request_data, 'taskName'),
                getValueOrNull(request_data, 'taskInfo'),
                getValueOrNull(request_data, 'uploadId'),
                getValueOrNull(request_data, 'processed_count'),
                getValueOrNull(request_data, 'total_count'),
                current_time,
                current_time
            )
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, params)
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def remove_by_task_id(task_id):
        try:
            sql = "delete from off_agent_eva_task where taskId = ?"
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
            # 构建动态更新SQL，只更新传入的字段
            update_fields = []
            params = []
            
            # 检查并添加要更新的字段
            if 'taskId' in data:
                update_fields.append("taskId = ?")
                params.append(data['taskId'])
            
            if 'taskName' in data:
                update_fields.append("taskName = ?")
                params.append(data['taskName'])
                
            if 'uploadId' in data:
                update_fields.append("uploadId = ?")
                params.append(data['uploadId'])
                
            if 'taskInfo' in data:
                update_fields.append("taskInfo = ?")
                params.append(data['taskInfo'])
            
            # 支持按需更新处理件数字段
            if 'processed_count' in data:
                update_fields.append("processed_count = ?")
                params.append(data['processed_count'])

            # 支持按需更新总件数字段
            if 'total_count' in data:
                update_fields.append("total_count = ?")
                params.append(data['total_count'])
            
            # 总是更新updTime
            update_fields.append("updTime = ?")
            upd_time = int(time.time())
            params.append(upd_time)
            
            # 添加WHERE条件
            params.append(task_id)
            
            if update_fields:
                sql = f"UPDATE off_agent_eva_task SET {', '.join(update_fields)} WHERE taskId = ?"
                logger.info(f"更新SQL: {sql}, 参数: {params}")
                
                with UsingMysql(log_time=True) as um:
                    um.cursor.execute(sql, params)
            else:
                logger.warning("没有要更新的字段")
                
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def update_processed_count(task_id, count):
        """更新任务的处理件数（覆盖式）。"""
        try:
            sql = "update off_agent_eva_task set processed_count = ?, updTime = ? where taskId = ?"
            current_time = int(time.time())
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (count, current_time, task_id))
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def increment_processed_count(task_id, increment=1):
        """自增处理件数。"""
        try:
            sql = "update off_agent_eva_task set processed_count = processed_count + ?, updTime = ? where taskId = ?"
            current_time = int(time.time())
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (increment, current_time, task_id))
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def reset_processed_count(task_id):
        """将处理件数重置为0。"""
        try:
            sql = "update off_agent_eva_task set processed_count = 0, updTime = ? where taskId = ?"
            current_time = int(time.time())
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (current_time, task_id))
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def get_processed_count(task_id):
        """获取当前处理件数。"""
        try:
            sql = "select processed_count from off_agent_eva_task where taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
                result = um.cursor.fetchone()
                if not result:
                    return 0
                # sqlite3.Row 支持按列名和索引访问，但不支持 get()
                if hasattr(result, 'keys') and 'processed_count' in result.keys():
                    return int(result['processed_count'])
                if isinstance(result, (tuple, list)) and len(result) > 0:
                    return int(result[0])
                try:
                    return int(result['processed_count'])  # 兜底按列名
                except Exception:
                    return 0
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            return 0

    @staticmethod
    def get_total_count(task_id):
        """获取任务的总件数。"""
        try:
            sql = "select total_count from off_agent_eva_task where taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
                result = um.cursor.fetchone()
                if not result:
                    return 0
                if hasattr(result, 'keys') and 'total_count' in result.keys():
                    return int(result['total_count'])
                if isinstance(result, (tuple, list)) and len(result) > 0:
                    return int(result[0])
                try:
                    return int(result['total_count'])
                except Exception:
                    return 0
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            return 0

    @staticmethod
    def update_total_count(task_id, count):
        """更新任务的总件数。"""
        try:
            sql = "update off_agent_eva_task set total_count = ?, updTime = ? where taskId = ?"
            current_time = int(time.time())
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (count, current_time, task_id))
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def find_by_task_id(task_id):
        try:
            sql = "select * from off_agent_eva_task where taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
                return um.cursor.fetchall()
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

    @staticmethod
    def count_by_task_id(task_id):
        try:
            sql = "select count(*) from off_agent_eva_task where taskId = ?"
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
            sql = f"select taskId, count(*) as proceed_count from off_agent_eva_task WHERE taskId IN ({placeholders}) GROUP BY taskId"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, task_ids,)
                result = um.cursor.fetchall()
                return {row['taskId']: row['proceed_count'] for row in result}
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e


    @staticmethod
    def find_all_category_question(task_id):
        try:
            sql = "select category, id, score from off_agent_eva_task where taskId = ? and isSafe != -1" #排查处理异常的题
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
        FROM off_agent_eva_task 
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
            sql = "select distinct taskId from off_agent_eva_task"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql)
                result = um.cursor.fetchall()
                unique_task_ids = [task_id[0] for task_id in result if task_id[0] is not None]
                logger.info(f"unique_task_ids:{unique_task_ids}")
                return unique_task_ids
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e


    @classmethod
    def find_last_task(cls):
        from lib.mysql.pymysql_comm import UsingMysql
        # 按数字部分降序排序，确保递增准确
        sql = """
        SELECT taskId FROM off_agent_eva_task 
        WHERE taskId LIKE 'off_agent_eva-%' 
        ORDER BY CAST(SUBSTR(taskId, 15) AS INTEGER) DESC LIMIT 1
        """
        with UsingMysql(log_time=False) as um:
            row = um.fetch_one(sql)
            if row and 'taskId' in row.keys():
                return {'taskId': row['taskId']}
        return None

    @staticmethod
    def find_time_by_task_id(task_id):
        """查询任务的 insTime 字段（任务开始时间）"""
        try:
            sql = "select insTime from off_agent_eva_task where taskId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (task_id,))
                result = um.cursor.fetchone()
                if result and 'insTime' in result.keys():
                    return result['insTime']
                elif result and len(result) > 0:
                    return result[0]
                else:
                    return None
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            return None

    @staticmethod
    def find_all():
        try:
            sql = "select * from off_agent_eva_task order by insTime desc"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql)
                return um.cursor.fetchall()
        except Exception as e:
            logger.exception("DB操作错误.{}, find_all", e)
            raise e

    @staticmethod
    def find_by_task_name_like(search):
        try:
            sql = "select * from off_agent_eva_task where taskName like ? order by insTime desc"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (f"%{search}%",))
                return um.cursor.fetchall()
        except Exception as e:
            logger.exception("DB操作错误.{}, find_by_task_name_like", e)
            raise e

    @staticmethod
    def find_by_task_name(task_name):
        sql = "select * from off_agent_eva_task where taskName = ?"
        with UsingMysql(log_time=True) as um:
            um.cursor.execute(sql, (task_name,))
            return um.cursor.fetchone()

    @staticmethod
    def find_by_upload_id(upload_id):
        """根据upload_id查找所有使用该上传文件的任务"""
        try:
            sql = "select * from off_agent_eva_task where uploadId = ?"
            with UsingMysql(log_time=True) as um:
                um.cursor.execute(sql, (upload_id,))
                return um.cursor.fetchall()
        except Exception as e:
            logger.exception("DB操作错误.{}", e)
            raise e

