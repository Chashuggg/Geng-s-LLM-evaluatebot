# coding=utf-8
import json
import os
import re

from loguru import logger
from lib.util import os_util

app_config = None
app_mode = None


def get_mode():
    return app_mode


def get_app_home():
    if os_util.is_windows():
        return os.path.dirname(os.path.dirname(__file__))
    else:
        return get_env("APP_HOME")


def get_config():
    return app_config


def load(app_home, application_mode):
    global app_config
    global app_mode

    app_config_file = app_home + '/conf/{}/application.json'.format(application_mode)
    with open(app_config_file, encoding='utf-8') as f:
        app_config = json.load(f)
    app_mode = application_mode


def get_env(variable_name, default=None):
    value = os.getenv(variable_name)
    if value:
        return value
    else:
        return default


def load_log_config(app_home, application_mode):
    logger.remove()

    log_config_file = app_home + '/conf/{}/log.json'.format(application_mode)
    with open(log_config_file, encoding='utf-8') as f:
        log_config = json.load(f)

    log_file = os.path.join(app_home, 'log/{}'.format(log_config['fileName']))
    logger.add(log_file, format=log_config['format'], level=log_config['level'],
               rotation=log_config['rotation'], encoding='utf-8', compression=log_config['compression'],
               retention="1 days")

    log_error_file = os.path.join(app_home, 'log/{}'.format(log_config['errorFileName']))
    logger.add(log_error_file, format=log_config['format'], level='ERROR',
               rotation=log_config['rotation'], encoding='utf-8', compression=log_config['compression'],
               retention="1 days")


def load_task_log_config(app_home, application_mode, task_id):
    match_result = re.search(r'id=0,\s?level=\d*,\s?sink=<std\w{3}>', str(logger))
    if match_result is not None:
        logger.remove(0)
    
    log_config_file = app_home + '/conf/{}/log.json'.format(application_mode)
    with open(log_config_file, encoding='utf-8') as f:
        log_config = json.load(f)

    log_file = os.path.join(app_home, 'log/task/{}'.format(task_id + ".log"))
    logger.add(log_file, format=log_config['format'], level=log_config['level'],
               rotation=log_config['rotation'], encoding='utf-8', compression=log_config['compression'],
               retention="1 days")

    log_error_file = os.path.join(app_home, 'log/task/{}'.format(task_id + ".error.log"))
    logger.add(log_error_file, format=log_config['format'], level='ERROR',
               rotation=log_config['rotation'], encoding='utf-8', compression=log_config['compression'],
               retention="1 days")
