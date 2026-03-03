import random
import socket
import threading

from loguru import logger


class TaskBroker(object):

    def __init__(self):
        self.min_port = None
        self.max_port = None
        self.max_tries = None
        self.port_pool = None
        self.port_pool_lock = threading.Lock()

    def initialize(self, start_port=1024, end_port=65535, max_tries=100):
        self.min_port = start_port
        self.max_port = end_port
        self.max_tries = max_tries
        self.port_pool = {}

    def acquire(self, task_id):
        self.port_pool_lock.acquire()
        try:
            if task_id in self.port_pool:
                port = self.port_pool[task_id]
            else:
                while True:
                    port = self._acquire()
                    if port not in self.port_pool.values():
                        self.port_pool[task_id] = port
                        break

            logger.info("broker require task={} port={}", task_id, port)
            return port
        finally:
            self.port_pool_lock.release()

    def _acquire(self):

        for _ in range(self.max_tries):
            port = random.randint(self.min_port, self.max_port)
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                # 尝试绑定到随机端口
                try:
                    s.bind(('127.0.0.1', port))
                except OSError:
                    # 端口已经被占用，尝试下一个端口
                    continue
                else:
                    # 端口未被占用，返回该端口号
                    return 'tcp://127.0.0.1:%s' % str(port)
                finally:
                    s.close()

        # 尝试了最大次数后仍未找到可用端口，返回 None
        return None

    def release(self, task_id):
        self.port_pool_lock.acquire()
        try:
            if task_id in self.port_pool:
                del (self.port_pool[task_id])
        finally:
            self.port_pool_lock.release()

    def exists(self, task_id):
        self.port_pool_lock.acquire()
        try:
            return task_id in self.port_pool
        finally:
            self.port_pool_lock.release()

    def get(self, task_id):
        self.port_pool_lock.acquire()
        try:
            return None if task_id not in self.port_pool else self.port_pool[task_id]
        finally:
            self.port_pool_lock.release()


# 在服务启动时初始化
task_broker = TaskBroker()
