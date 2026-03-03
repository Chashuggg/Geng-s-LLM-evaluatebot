# coding=utf-8
import os
import subprocess
import time
import socket

from loguru import logger
from app import config
from app.task_broker import task_broker
from db.off_agent_eva_task import OffAgentEvaTaskDao
from lib.util import os_util
from db.off_agent_eva_record_task import OffAgentEvaRecordTaskDao


class OffAgentEvaTaskManager(object):

    def __init__(self):
        self.process_holder = {}

    def start(self, task_id):
        """启动离线评测任务"""
        # 先检查进程是否存在，如果已存在，则先停止
        self.stop(task_id)
        
        # 清理该任务的旧记录，避免唯一约束冲突
        try:
            from db.off_agent_eva_record_task import OffAgentEvaRecordTaskDao
            OffAgentEvaRecordTaskDao.remove_by_task_id(task_id)
            logger.info(f"[START] 已清理任务 {task_id} 的旧记录")
        except Exception as e:
            logger.warning(f"[START] 清理任务 {task_id} 旧记录失败: {e}")

        # 启动
        app_mode = config.get_mode()
        app_home = config.get_app_home()

        # 获取端口
        endpoint = task_broker.acquire(task_id)

        self._start(app_mode, app_home, task_id, endpoint)

        # 检查PID
        pid_arr_list = self.get_process_ids(task_id, endpoint)
        if len(pid_arr_list) == 1:
            logger.info("start off agent eva task {} success, pid={}", task_id, str(pid_arr_list))
            return endpoint
        else:
            logger.error("error when start off agent eva task {}. (pid={},endpoint={})", task_id, str(pid_arr_list),
                         endpoint)
            self.stop(task_id)
            return None

    def status(self, task_id):
        """获取单个任务状态，返回结构包含 status、proceed_count、start_time"""
        endpoint = task_broker.get(task_id)
        pid_arr_list = self.get_process_ids(task_id, endpoint)
        logger.info(f"Task status check - task_id: {task_id}, pid_list: {pid_arr_list}")
        # 查询数据库获取完成进度
        from db.off_agent_eva_record_task import OffAgentEvaRecordTaskDao
        from db.off_agent_eva_task import OffAgentEvaTaskDao
        proceed_count = OffAgentEvaRecordTaskDao.count_by_task_id(task_id)
        start_time = OffAgentEvaTaskDao.find_time_by_task_id(task_id) if hasattr(OffAgentEvaTaskDao, 'find_time_by_task_id') else None
        total = OffAgentEvaRecordTaskDao.count_total_by_task_id(task_id)
        return {
            "status": 1 if pid_arr_list and len(pid_arr_list) == 1 else 0,
            "proceed_count": proceed_count,
            "start_time": start_time,
            "total": total
        }

    def get_batch_status(self, task_ids):
        """批量获取任务状态和进度"""
        ret = self.get_all_process_ids(task_ids)
        from db.off_agent_eva_record_task import OffAgentEvaRecordTaskDao
        from db.off_agent_eva_task import OffAgentEvaTaskDao
        proceed_counts = OffAgentEvaRecordTaskDao.count_by_task_ids(task_ids)
        totals = {tid: OffAgentEvaRecordTaskDao.count_total_by_task_id(tid) for tid in task_ids}
        start_times = {tid: OffAgentEvaTaskDao.find_time_by_task_id(tid) for tid in task_ids}
        result = {}
        for task_id in task_ids:
            result[task_id] = {
                "status": 1 if ret.get(task_id) else 0,
                "proceed_count": proceed_counts.get(task_id, 0),
                "start_time": start_times.get(task_id),
                "total": totals.get(task_id, 0)
            }
        return result

    def stop(self, task_id):
        """停止离线评测任务"""
        endpoint = task_broker.get(task_id)
        pid_arr_list = self.get_process_ids(task_id, endpoint)
        if pid_arr_list and len(pid_arr_list) > 0:
            for pid_arr in pid_arr_list:
                for pid in pid_arr:
                    logger.info("stopping off agent eva task. task_id={}, pid={}", task_id, pid)
                    os_util.kill(pid)
            # 等待进程释放资源
            time.sleep(2)
        else:
            logger.warning("stop off agent eva task failed. task_id={}, pid not found.", task_id)

        # 释放端口
        if task_broker.exists(task_id):
            return task_broker.release(task_id)

    def _start(self, app_mode, app_home, task_id, endpoint):
        """启动执行器进程"""
        cmd = self.make_executor_cmd(app_mode, app_home, task_id, endpoint)
        try:
            if os_util.is_windows():
                bat_path = os.path.join(app_home, "bin", "start-executor.bat")
                logger.info(f"[START] Windows bat_path: {bat_path}")
                if not os.path.exists(bat_path):
                    logger.error(f"[START] 启动脚本不存在: {bat_path}")
                    raise FileNotFoundError(f"启动脚本不存在: {bat_path}")
                sh = [bat_path]
                sh.extend(cmd.split())
            else:
                sh_path = os.path.join(app_home, "bin", "start-off-agent-eva-executor.sh")
                logger.info(f"[START] Linux sh_path: {sh_path}")
                if not os.path.exists(sh_path):
                    logger.error(f"[START] 启动脚本不存在: {sh_path}")
                    raise FileNotFoundError(f"启动脚本不存在: {sh_path}")
                sh = ["sh", sh_path, cmd]
                logger.info(f"command: [sh {sh_path} {cmd}]")
            logger.info(f"[START] 最终执行命令: {sh}")
            subprocess.Popen(sh)
            time.sleep(3)
        except Exception as e:
            logger.error(f"[START] 子进程启动失败: {e}")
            raise

    def get_process_ids(self, task_id, endpoint):
        """获取任务进程ID"""
        app_mode = config.get_mode()
        app_home = config.get_app_home()

        cmd_arr = []
        cmd = self.make_executor_cmd(app_mode, app_home, task_id, endpoint)
        cmd_arr.append(cmd)

        return os_util.get_pid_arr(cmd_arr)

    def get_all_process_ids(self, task_ids):
        """获取所有任务进程ID"""
        app_mode = config.get_mode()
        app_home = config.get_app_home()

        cmd_prefix = self.make_executor_cmd_prefix(app_mode, app_home)
        pid_cmds = os_util.get_process_cmds(cmd_prefix)

        result = {}
        for task_id in task_ids:
            task_feature = f" -t {task_id}"
            for pid, cmd in pid_cmds:
                if task_feature in cmd:
                    result[task_id] = pid
        return result

    @staticmethod
    def make_executor_cmd(app_mode, app_home, task_id, endpoint):
        """生成执行器命令"""
        if endpoint is None:
            return "off_agent_eva_task_executor.py -m {} -t {}".format(app_mode, task_id)
        return "off_agent_eva_task_executor.py -m {} -t {} -p {}".format(app_mode, task_id, endpoint)

    @staticmethod
    def make_executor_cmd_prefix(app_mode, app_home):
        """生成执行器命令前缀"""
        return "{}{}{} -m {}".format(app_home, os.sep, "off_agent_eva_task_executor.py", app_mode)


# 创建全局实例
off_agent_eva_task_manager = OffAgentEvaTaskManager()
