# coding=utf-8
import json
import logging
import os
import sys

import fastchat.constants
from loguru import logger as loguru_logger

# 默认日志设置(为直接跑main函数保底)
logging.basicConfig(format='%(asctime)s - %(filename)s[%(lineno)d] - %(levelname)s: %(message)s', level=logging.INFO)
logger = logging.getLogger()

LOGGING_CONFIG = {}


def load_logger_config(app_home, app_mode):
    log_home = os.path.join(os.path.dirname(app_home), 'log')
    conf_home = os.path.join(os.path.dirname(app_home), 'conf')

    # 全局设置fastchat的日志目录
    fastchat.constants.LOGDIR = log_home

    # 根据服务启动模式读取不同的日志配置
    log_config_file = os.path.join(conf_home, app_mode, 'log_config.json')
    with open(log_config_file, 'r') as f:
        log_config = json.load(f)
    default_logger = logger

    # 删除logging默认的handler
    default_handlers = default_logger.handlers
    for default_handler in default_handlers:
        default_logger.removeHandler(default_handler)

    # 加入loguru的handler
    loguru_handler = LoguruHandler(log_home, log_config)
    loguru_handler.setFormatter(LoguruCompatibleFormatter())
    default_logger.addHandler(loguru_handler)


def load_uvicorn_logger_config(app_home, app_mode):
    log_home = os.path.join(os.path.dirname(app_home), 'log')
    conf_home = os.path.join(os.path.dirname(app_home), 'conf')
    log_config_file = os.path.join(conf_home, app_mode, 'log_config.json')
    with open(log_config_file, 'r') as f:
        log_config = json.load(f)

    return {
        "version": 1,
        "disable_existing_loggers": True,
        "formatters": {
            "default": {
                "()": LoguruCompatibleFormatter,
                "fmt": "%(levelprefix)s %(message)s",
            },
        },
        "handlers": {
            "default": {
                "formatter": "default",
                "()": LoguruHandler,
                "log_home": log_home,
                "log_config": log_config
            },
        },
        "loggers": {
            "": {"handlers": ["default"], "level": logger.level, "propagate": False},
            "uvicorn": {"handlers": ["default"], "level": logger.level, "propagate": False},
            "uvicorn.error": {"handlers": ["default"], "level": logger.level, "propagate": False},
        },
    }


def copy_logger(origin_logger, target_name):
    target = logging.getLogger(target_name)
    for h in target.handlers:
        target.removeHandler(h)
    for h in origin_logger.handlers:
        target.addHandler(h)
    target.setLevel(origin_logger.level)


class LoguruHandler(logging.Handler):

    def __init__(self, log_home, log_config):
        super().__init__()
        loguru_logger.remove()

        for config_name, config in log_config.items():
            origin_format = config['format'] + "\n"
            by_logging_format = self.rebuild_logging_format(config['format']) + "\n"
            level = config['level']

            def loguru_dynamic_formatter(context):
                # 使用logging输出的场合
                if 'extra' in context and 'logging' in context['extra'] and context['extra']['logging']:
                    return by_logging_format

                # 使用loguru输出的场合
                else:
                    return origin_format

            if "fileName" in config and config["fileName"]:
                log_file = os.path.join(log_home, config['fileName'])
                loguru_logger.add(log_file, format=loguru_dynamic_formatter, level=level,
                                  rotation=config['rotation'], encoding='utf-8',
                                  compression=config['compression'])
            else:
                loguru_logger.add(sys.stdout, format=loguru_dynamic_formatter, level=config['level'])

    def rebuild_logging_format(self, origin_format):
        return origin_format.replace("{file}", "{extra[file]}").replace("{line}", "{extra[line]}")

    def emit(self, record):
        # 获取日志级别名称
        level = record.levelname.upper()
        # 将 logging 记录转换为 Loguru 记录
        log_record = self.format(record)
        # 根据不同的日志级别调用 Loguru 的相应方法
        with loguru_logger.contextualize(file=record.filename, line=record.lineno, logging=True):
            loguru_logger.log(level, log_record)


class LoguruCompatibleFormatter(logging.Formatter):
    def format(self, record):
        try:
            record.levelprefix = ''

            # 使用%s风格的格式化
            return super().format(record)
        except TypeError:
            # 使用f-string风格的格式化
            if record.msg:
                return record.msg.format(*record.args)
            return ''
