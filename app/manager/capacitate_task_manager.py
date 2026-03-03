# coding=utf-8
import os
import subprocess
import time
from loguru import logger
from app import config
from app.task_broker import task_broker
from lib.util import os_util
from db.capacitate_record_task import CapacitateRecordTaskDao


class CapacitateTaskManager(object):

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
            logger.info("start capacitate task {} success, pid={}", task_id, str(pid_arr_list))
            return endpoint

        else:
            logger.error("error when start capacitate task {}. (pid={},endpoint={})", task_id, str(pid_arr_list), endpoint)
            self.stop(task_id)
            return None

    def status(self, task_id):
        endpoint = task_broker.get(task_id)
        pid_arr_list = self.get_process_ids(task_id, endpoint)
        # 查询数据库获取完成进度，评测正确个数
        proceed_count = CapacitateRecordTaskDao.count_by_task_id(task_id)
        correct_count = CapacitateRecordTaskDao.count_correct_by_task_id(task_id)
        if pid_arr_list and len(pid_arr_list) == 1:
            return True, proceed_count, correct_count
        else:
            return False, proceed_count, correct_count

    def stop(self, task_id):
        endpoint = task_broker.get(task_id)
        pid_arr_list = self.get_process_ids(task_id, endpoint)
        if pid_arr_list and len(pid_arr_list) > 0:
            for pid_arr in pid_arr_list:
                for pid in pid_arr:
                    logger.info("stopping capacitate task. task_id={}, pid={}", task_id, pid)
                    os_util.kill(pid)
            # 稍作等待，等待进程释放资源
            time.sleep(2)
        else:
            logger.warning("stop capacitate task failed. task_id={}, pid not found.", task_id)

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

    @staticmethod
    def make_executor_cmd(app_mode, app_home, task_id, endpoint):
        if endpoint is None:
            return "{}{}{} -m {} -t {}".format(app_home, os.sep, "capacitate_task_executor.py", app_mode, task_id)
        return "{}{}{} -m {} -t {} -p {}".format(app_home, os.sep, "capacitate_task_executor.py", app_mode, task_id, endpoint)


capacitate_task_manager = CapacitateTaskManager()
