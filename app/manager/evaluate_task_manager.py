# coding=utf-8
import os
import subprocess
import time
import socket

from loguru import logger
from app import config
from app.task_broker import task_broker
from db.evaluate_task import EvaluateTaskDao
from lib.util import os_util
from db.evaluate_record_task import EvaluateRecordTaskDao


class EvaluateTaskManager(object):

    def __init__(self):
        self.process_holder = {}

    def start(self, task_id):

        # 先检查进程是否存在，如果已存在，则先kill
        self.stop(task_id)

        # 启动
        app_mode = config.get_mode()
        app_home = config.get_app_home()

        # 返回获取的端口
        endpoint = task_broker.acquire(task_id)

        self._start(app_mode, app_home, task_id, endpoint)

        # 检查PID
        pid_arr_list = self.get_process_ids(task_id, endpoint)
        if len(pid_arr_list) == 1:
            logger.info("start evaluate task {} success, pid={}", task_id, str(pid_arr_list))
            return endpoint

        else:
            logger.error("error when start evaluate task {}. (pid={},endpoint={})", task_id, str(pid_arr_list),
                         endpoint)
            self.stop(task_id)
            return None

    def status(self, task_id):
        endpoint = task_broker.get(task_id)
        pid_arr_list = self.get_process_ids(task_id, endpoint)
        logger.info(f"+++++++++++:{pid_arr_list}")
        # 查询数据库获取完成进度
        # proceed_count = EvaluateRecordTaskDao.count_by_task_id(task_id)
        if pid_arr_list and len(pid_arr_list) == 1:
            return 1
        else:
            return 0

    # def get_batch_status(self, task_ids):
    #     # 批量获取任务状态和进度
    #     endpoint_map = {task_id: task_broker.get(task_id) for task_id in task_ids}
    #     proceed_counts = EvaluateRecordTaskDao.count_by_task_ids(task_ids)
    #
    #     return {
    #         task_id: {
    #             "status": 1 if endpoint_map.get(task_id) else 0,
    #             "proceed_count": proceed_counts.get(task_id, 0),
    #         }
    #
    #         for task_id in task_ids
    #     }

    def get_batch_status(self, task_ids):
        # 批量获取任务状态和进度
        # ret = {task_id: self.status(task_id) for task_id in task_ids}
        ret = self.get_all_process_ids(task_ids)

        logger.info(f"*************ret:{ret}")
        proceed_counts = EvaluateRecordTaskDao.count_by_task_ids(task_ids)
        return {
            task_id: {
                "status": 1 if ret.get(task_id) else 0,
                "proceed_count": proceed_counts.get(task_id, 0),
                "start_time":EvaluateTaskDao.find_time_by_task_id(task_id),
                "average_tps":EvaluateTaskDao.find_average_tps_by_task_id(task_id)
            }
            for task_id in task_ids
        }

    def stop(self, task_id):
        endpoint = task_broker.get(task_id)
        pid_arr_list = self.get_process_ids(task_id, endpoint)
        if pid_arr_list and len(pid_arr_list) > 0:
            for pid_arr in pid_arr_list:
                for pid in pid_arr:
                    logger.info("stopping evaluate task. task_id={}, pid={}", task_id, pid)
                    os_util.kill(pid)
            # 稍作等待，等待进程释放资源
            time.sleep(2)
        else:
            logger.warning("stop evaluate task failed. task_id={}, pid not found.", task_id)

        # 释放获取的端口
        if task_broker.exists(task_id):
            return task_broker.release(task_id)

    def _start(self, app_mode, app_home, task_id, endpoint):
        cmd = self.make_executor_cmd(app_mode, app_home, task_id, endpoint)
        if os_util.is_windows():
            sh = [app_home + "\\bin\\start-executor.bat"]
            sh.extend(cmd.split())
        else:
            sh = ["sh", app_home + "/bin/start-executor.sh", cmd]
            logger.info("command: [{} {} {}]", "sh", app_home + "/bin/start-executor.sh", cmd)
        subprocess.Popen(sh)
        time.sleep(3)

    def get_process_ids(self, task_id, endpoint):
        app_mode = config.get_mode()
        app_home = config.get_app_home()

        cmd_arr = []
        cmd = self.make_executor_cmd(app_mode, app_home, task_id, endpoint)
        cmd_arr.append(cmd)

        return os_util.get_pid_arr(cmd_arr)

    def get_all_process_ids(self, task_ids):
        app_mode = config.get_mode()
        app_home = config.get_app_home()

        cmd_prefix = self.make_executor_cmd_prefix(app_mode, app_home)
        pid_cmds = os_util.get_process_cmds(cmd_prefix)

        result = {}
        for task_id in task_ids:
            task_feature = f" -t {task_id}"
            for pid, cmd in pid_cmds:
                if task_feature in cmd:
                # if cmd.index(task_feature) >= 0:
                    result[task_id] = pid
        return result

    @staticmethod
    def make_executor_cmd(app_mode, app_home, task_id, endpoint):
        if endpoint is None:
            return "{}{}{} -m {} -t {}".format(app_home, os.sep, "evaluate_task_executor.py", app_mode, task_id)
        return "{}{}{} -m {} -t {} -p {}".format(app_home, os.sep, "evaluate_task_executor.py", app_mode, task_id,
                                                 endpoint)

    @staticmethod
    def make_executor_cmd_prefix(app_mode, app_home):
        return "{}{}{} -m {}".format(app_home, os.sep, "evaluate_task_executor.py", app_mode)


evaluate_task_manager = EvaluateTaskManager()
