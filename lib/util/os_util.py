# coding=utf-8
import os
import platform
import signal
import subprocess
from typing import AsyncIterator, cast, Union, Literal

import psutil
import asyncio


class AsyncResponseIteratorCallbackHandler:
    queue: asyncio.Queue[str]
    done: asyncio.Event

    @property
    def always_verbose(self) -> bool:
        return True

    def __init__(self) -> None:
        self.queue = asyncio.Queue()
        self.done = asyncio.Event()

    async def on_start(self) -> None:
        self.done.clear()

    async def on_new_token(self, token: str) -> None:
        if token is not None and token != "":
            self.queue.put_nowait(token)

    async def on_end(self) -> None:
        self.done.set()

    async def on_error(self, error: BaseException) -> None:
        self.done.set()

    async def aiter(self) -> AsyncIterator[str]:
        while not self.queue.empty() or not self.done.is_set():
            done, other = await asyncio.wait(
                [
                    asyncio.ensure_future(self.queue.get()),
                    asyncio.ensure_future(self.done.wait()),
                ],
                return_when=asyncio.FIRST_COMPLETED,
            )
            if other:
                other.pop().cancel()
            token_or_done = cast(Union[str, Literal[True]], done.pop().result())
            if token_or_done is True:
                break
            yield token_or_done


def is_windows():
    if platform.system() == 'Windows':
        return True
    return False


def kill(pid):
    if is_windows():
        os.popen('taskkill /f /pid ' + str(pid))
    else:
        os.kill(pid, signal.SIGKILL)


def pid_exists(pid):
    pl = psutil.pids()
    return pid in pl


def get_pid_arr(process_names):
    pid_arr_list = []
    for process_name in process_names:
        pid_arr = get_pid(process_name)
        if pid_arr and len(pid_arr) > 0:
            pid_arr_list.append(pid_arr)
    return pid_arr_list


def get_pid(process_name):
    if is_windows():
        pid_arr = []
        process_arr = process_name.split()
        process_arr_len = len(process_arr)
        for p in psutil.process_iter():
            match = True
            try:
                line_arr = p.cmdline()
                line_arr_len = len(line_arr)
                if line_arr_len < process_arr_len:
                    match = False
                else:
                    for i in range(1, process_arr_len):
                        if line_arr[line_arr_len - i] != process_arr[process_arr_len - i]:
                            match = False
            except (psutil.AccessDenied, psutil.ZombieProcess):
                match = False
            except psutil.NoSuchProcess:
                match = False

            if match:
                pid_arr.append(p.pid)
        return pid_arr
    else:
        child = subprocess.Popen(['pgrep', '-f', process_name], stdout=subprocess.PIPE, shell=False)
        response = child.communicate()[0]
        return [int(pid) for pid in response.split()]


def get_process_cmds(process_filter: str):
    if is_windows():
        raise NotImplementedError
    else:
        child = subprocess.Popen(['pgrep', '-fa', process_filter], stdout=subprocess.PIPE, shell=False)
        response = child.communicate()[0]
        output = response.decode('utf-8')
        result = []
        for line in output.splitlines():
            process = line.split(" ", 1)
            result.append((process[0], process[1]))
    return result
