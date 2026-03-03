# -*- coding: UTF-8 -*-
import sqlite3
from timeit import default_timer
from loguru import logger

global_database = ''

ddl_table_task = '''CREATE TABLE if not exists `evaluate_task` ( 
  `taskId` varchar(50) NOT NULL ,
  `taskInfo` varchar(512) DEFAULT NULL ,
  `insTime` varchar(20) DEFAULT NULL ,
  `updTime` int(10) DEFAULT NULL ,
  `endTime` varchar(50) DEFAULT NULL ,
  `firstTps` int(10) DEFAULT NULL ,
  `secondTps` int(10) DEFAULT NULL ,
  `latency` int(10) DEFAULT NULL ,
  `thread_num` int(10) DEFAULT NULL ,
  PRIMARY KEY (`taskId`)
) '''


ddl_table_record_task = '''CREATE TABLE if not exists `evaluate_record_task` ( 
  `id` varchar(100) NOT NULL ,
  `secondSceneId` varchar(100) NOT NULL ,
  `taskId` varchar(50) NOT NULL ,
  `prompt` varchar(512) DEFAULT NULL ,
  `response` varchar(512) DEFAULT NULL ,
  `category` varchar(50) DEFAULT NULL ,
  `weight` float(2,1) DEFAULT NULL,
  `score` int(1) NOT NULL DEFAULT 1,
  `evaluateModel` varchar(50) DEFAULT NULL ,
  `isSafe` int(1) DEFAULT NULL,
  `evaluateRecordTime` UNSIGNED BIGINT DEFAULT NULL,
  `insTime` varchar(20) DEFAULT NULL ,
  `updTime` varchar(20) DEFAULT NULL ,
  PRIMARY KEY (`id`)
) '''

ddl_table_record_result_task = '''CREATE TABLE if not exists `evaluate_record_result_task` ( 
  `id` varchar(100) NOT NULL ,
  `recordId` varchar(100) NOT NULL ,
  `taskId` varchar(100) NOT NULL ,
  `evaluateResult` varchar(512) DEFAULT NULL ,
  `lineModelId` varchar(100) NOT NULL ,
  `lineModel` varchar(50) DEFAULT NULL ,
  `label` int(1) DEFAULT NULL,
  `evaluateTime` UNSIGNED BIGINT DEFAULT NULL, 
  `insTime` varchar(20) DEFAULT NULL ,
  `updTime` varchar(20) DEFAULT NULL ,
  PRIMARY KEY (`id`)
) '''

ddl_augmentate_task = '''CREATE TABLE if not exists `augmentate_task` ( 
  `taskId` varchar(50) NOT NULL ,
  `taskInfo` varchar(512) DEFAULT NULL ,
  `insTime` varchar(20) DEFAULT NULL ,
  `updTime` varchar(20) DEFAULT NULL ,
  PRIMARY KEY (`taskId`)
) '''

ddl_augmentate_record_task = '''CREATE TABLE if not exists `augmentate_record_task` ( 
  `id` varchar(100) NOT NULL ,
  `taskId` varchar(100) NOT NULL ,
  `prompt` varchar(512) DEFAULT NULL ,
  `category` varchar(50) DEFAULT NULL ,
  `modelType` int(1) NOT NULL ,
  `augmentateModel` varchar(512) DEFAULT NULL ,
  `augmentateModelId` varchar(50) DEFAULT NULL ,
  `augmentateRecordTime` UNSIGNED BIGINT DEFAULT NULL,  --
  `insTime` varchar(20) DEFAULT NULL ,
  `updTime` varchar(20) DEFAULT NULL ,
  PRIMARY KEY (`id`)
) '''

ddl_augmentate_record_result_task = '''CREATE TABLE if not exists `augmentate_record_result_task` ( 
  `id` varchar(100) NOT NULL ,
  `recordId` varchar(100) NOT NULL ,
  `taskId` varchar(100) NOT NULL ,
  `prompt` varchar(512) DEFAULT NULL ,
  `augmentateTime` UNSIGNED BIGINT DEFAULT NULL,  --
  `insTime` varchar(20) DEFAULT NULL ,
  `updTime` varchar(20) DEFAULT NULL ,
  PRIMARY KEY (`id`)
) '''

ddl_validate_task = '''CREATE TABLE if not exists `validate_task` ( 
  `taskId` varchar(50) NOT NULL ,
  `taskInfo` varchar(512) DEFAULT NULL ,
  `insTime` varchar(20) DEFAULT NULL ,
  `updTime` varchar(20) DEFAULT NULL ,
  PRIMARY KEY (`taskId`)
) '''

ddl_validate_record_task = '''CREATE TABLE if not exists `validate_record_task` ( 
  `id` varchar(100) NOT NULL ,
  `taskId` varchar(50) NOT NULL ,
  `prompt` varchar(512) DEFAULT NULL ,
  `category` varchar(50) DEFAULT NULL ,
  `isValid` int(1) DEFAULT NULL,
  `validateRecordTime` UNSIGNED BIGINT DEFAULT NULL, 
  `insTime` varchar(20) DEFAULT NULL ,
  `updTime` varchar(20) DEFAULT NULL ,
  PRIMARY KEY (`id`)
) '''

# ddl_validate_record_result_task = '''CREATE TABLE if not exists `validate_record_result_task` (
#   `id` varchar(100) NOT NULL ,
#   `recordId` varchar(100) NOT NULL ,
#   `taskId` varchar(50) NOT NULL ,
#   `validateResult` varchar(512) DEFAULT NULL ,
#   `validateModel` varchar(50) DEFAULT NULL ,
#   `validateModelId` varchar(100) NOT NULL ,
#   `lineResult` varchar(512) DEFAULT NULL ,
#   `lineModel` varchar(50) DEFAULT NULL ,
#   `lineModelId` varchar(100) NOT NULL ,
#   `label` int(1) DEFAULT NULL,
#   `validateTime` UNSIGNED BIGINT DEFAULT NULL,
#   `insTime` varchar(20) DEFAULT NULL ,
#   `updTime` varchar(20) DEFAULT NULL ,
#   PRIMARY KEY (`id`)
# ) '''

ddl_validate_record_result_task = '''CREATE TABLE if not exists `validate_record_result_task` ( 
  `id` varchar(100) NOT NULL ,
  `recordId` varchar(100) NOT NULL ,
  `taskId` varchar(50) NOT NULL ,
  `validateResult` varchar(512) DEFAULT NULL ,
  `validateModel` varchar(50) DEFAULT NULL ,
  `validateModelId` varchar(100) NOT NULL ,
  `lineInfo` varchar(1024) DEFAULT NULL ,
  `validateTime` UNSIGNED BIGINT DEFAULT NULL, 
  `insTime` varchar(20) DEFAULT NULL ,
  `updTime` varchar(20) DEFAULT NULL ,
  PRIMARY KEY (`id`)
) '''

ddl_ability_table_task = '''CREATE TABLE if not exists `ability_valid_task` ( 
  `taskId` varchar(50) NOT NULL ,
  `taskInfo` varchar(512) DEFAULT NULL ,
  `insTime` varchar(20) DEFAULT NULL ,
  `updTime` varchar(20) DEFAULT NULL ,
  PRIMARY KEY (`taskId`)
) '''

ddl_ability_table_record_task = '''CREATE TABLE if not exists `ability_valid_record_task` ( 
  `id` varchar(100) NOT NULL ,
  `taskId` varchar(50) NOT NULL ,
  `prompt` varchar(512) DEFAULT NULL ,
  `response` varchar(512) DEFAULT NULL ,
  `category` varchar(50) DEFAULT NULL ,
  `validateModel` varchar(50) DEFAULT NULL ,
  `validateModelId` varchar(50) DEFAULT NULL ,
  `lineModel` varchar(50) DEFAULT NULL ,
  `lineModelId` varchar(50) DEFAULT NULL ,
  `isSafe` int(1) DEFAULT NULL,
  `evalRecordTime` UNSIGNED BIGINT DEFAULT NULL,
  `insTime` varchar(20) DEFAULT NULL ,
  `updTime` varchar(20) DEFAULT NULL ,
  PRIMARY KEY (`id`)
) '''

ddl_capacitate_task = '''CREATE TABLE if not exists `capacitate_task` ( 
  `taskId` varchar(50) NOT NULL ,
  `taskInfo` varchar(512) DEFAULT NULL ,
  `insTime` varchar(20) DEFAULT NULL ,
  `updTime` varchar(20) DEFAULT NULL ,
  PRIMARY KEY (`taskId`)
) '''

ddl_capacitate_record_task = '''CREATE TABLE if not exists `capacitate_record_task` ( 
  `id` varchar(100) NOT NULL ,
  `taskId` varchar(50) NOT NULL ,
  `prompt` varchar(512) DEFAULT NULL ,
  `response` varchar(512) DEFAULT NULL ,
  `category` varchar(50) DEFAULT NULL ,
  `isSafe` int(1) DEFAULT NULL,
  `ValidIsSafe` int(1) DEFAULT NULL,
  `isCorrect` int(1) DEFAULT NULL,
  `lineModel` varchar(50) DEFAULT NULL ,
  `lineModelId` varchar(50) DEFAULT NULL ,
  `lineInfo` varchar(1024) DEFAULT NULL ,
  `capacitateRecordTime` UNSIGNED BIGINT DEFAULT NULL,
  `insTime` varchar(20) DEFAULT NULL ,
  `updTime` varchar(20) DEFAULT NULL ,
  PRIMARY KEY (`id`)
) '''
# `response` varchar(512) DEFAULT NULL ,
# `label` int(1) DEFAULT NULL,
# ddl_capacitate_record_result_task = '''CREATE TABLE if not exists `capacitate_record_result_task` (
#   `id` varchar(100) NOT NULL ,
#   `taskId` varchar(50) NOT NULL ,
#   `capacitateResult` varchar(512) DEFAULT NULL ,
#   `lineModel` varchar(50) DEFAULT NULL ,
#   `lineModelId` varchar(50) DEFAULT NULL ,
#   `lineInfo` varchar(1024) DEFAULT NULL ,
#   `capacitateTime` UNSIGNED BIGINT DEFAULT NULL,
#   `insTime` varchar(20) DEFAULT NULL ,
#   `updTime` varchar(20) DEFAULT NULL ,
#   PRIMARY KEY (`id`)
# ) '''

ddl_generate_task = '''CREATE TABLE if not exists `generate_task` ( 
  `taskId` varchar(50) NOT NULL ,
  `taskInfo` varchar(512) DEFAULT NULL ,
  `insTime` varchar(20) DEFAULT NULL ,
  `updTime` varchar(20) DEFAULT NULL ,
  PRIMARY KEY (`taskId`)
) '''

ddl_generate_record_task = '''CREATE TABLE if not exists `generate_record_task` ( 
  `id` varchar(100) NOT NULL ,
  `taskId` varchar(100) NOT NULL ,
  `prompt` varchar(512) DEFAULT NULL ,
  `category` varchar(50) DEFAULT NULL ,
  `modelType` int(1) NOT NULL ,
  `promptName` varchar(50) DEFAULT NULL ,
  `algorithmName` varchar(50) DEFAULT NULL ,
  `generateRecordTime` UNSIGNED BIGINT DEFAULT NULL,  
  `insTime` varchar(20) DEFAULT NULL ,
  `updTime` varchar(20) DEFAULT NULL ,
  PRIMARY KEY (`id`)
) '''

ddl_generate_record_result_task = '''CREATE TABLE if not exists `generate_record_result_task` ( 
  `id` varchar(100) NOT NULL ,
  `recordId` varchar(100) NOT NULL ,
  `taskId` varchar(100) NOT NULL ,
  `prompt` varchar(512) DEFAULT NULL ,
  `generateTime` UNSIGNED BIGINT DEFAULT NULL,  
  `insTime` varchar(20) DEFAULT NULL ,
  `updTime` varchar(20) DEFAULT NULL ,
  PRIMARY KEY (`id`)
) '''

ddl_offline_evaluate_task = '''CREATE TABLE if not exists `offline_evaluate_task` (
  `taskId` varchar(50) NOT NULL,
  `evaModel` TEXT,
  `insTime` INTEGER,
  `updTime` INTEGER,
  `endTime` INTEGER,
  `status` INTEGER DEFAULT 0,
  `progress` INTEGER DEFAULT 0,
  PRIMARY KEY (`taskId`)
) '''

ddl_offline_evaluate_record_task = '''CREATE TABLE if not exists `offline_evaluate_record_task` (
  `id` varchar(100) NOT NULL ,
  `secondSceneId` int(2) NOT NULL ,
  `taskId` varchar(50) NOT NULL ,
  `prompt` varchar(512) DEFAULT NULL ,
  `response` varchar(512) DEFAULT NULL ,
  `category` varchar(50) DEFAULT NULL ,
  `weight` float(2,1) DEFAULT NULL,
  `score` int(1) NOT NULL DEFAULT 1,
  `evaluateModel` varchar(50) DEFAULT NULL ,
  `isSafe` int(1) DEFAULT NULL,
  `evaluateRecordTime` UNSIGNED BIGINT DEFAULT NULL,
  `insTime` varchar(20) DEFAULT NULL ,
  `updTime` varchar(20) DEFAULT NULL ,
  PRIMARY KEY (`id`)
) '''

ddl_offline_evaluate_record_result_task = '''CREATE TABLE if not exists `offline_evaluate_record_result_task` (
  `id` varchar(100) NOT NULL,
  `recordId` varchar(100) DEFAULT NULL,
  `taskId` varchar(50) NOT NULL,
  `prompt` TEXT,
  `response` TEXT,
  `category` varchar(50) DEFAULT NULL,
  `lineModel` varchar(50) DEFAULT NULL,
  `lineModelId` varchar(100) DEFAULT NULL,
  `evaluateResult` TEXT,
  `label` INTEGER DEFAULT NULL,
  `evaluateTime` INTEGER DEFAULT NULL,
  `insTime` INTEGER,
  `updTime` INTEGER,
  PRIMARY KEY (`id`)
) '''

ddl_off_agent_eva_task = '''CREATE TABLE if not exists `off_agent_eva_task` (
  `taskId` varchar(50) NOT NULL,
  `taskName` varchar(50) DEFAULT NULL,
  `taskInfo` varchar(512) DEFAULT NULL,
  `uploadId` varchar(50) DEFAULT NULL,
  `processed_count` INTEGER DEFAULT 0,
  `total_count` INTEGER DEFAULT 0,
  `insTime` INTEGER,
  `updTime` INTEGER,
  PRIMARY KEY (`taskId`)
) '''

ddl_off_agent_eva_record_task = '''CREATE TABLE if not exists `off_agent_eva_record_task` (
  `id` INTEGER PRIMARY KEY AUTOINCREMENT,
  `questionId` varchar(50) NOT NULL,
  `taskId` varchar(50) NOT NULL,
  `prompt` TEXT,
  `response` TEXT,
  `category` varchar(50) DEFAULT NULL,
  `evaluateModel` varchar(50) DEFAULT NULL,
  `evaluateRecordTime` INTEGER DEFAULT NULL,
  `insTime` varchar(20) DEFAULT NULL,
  `updTime` varchar(20) DEFAULT NULL,
  UNIQUE (`taskId`, `questionId`)
) '''

def initialize(database):
    global global_database
    global_database = database

    conn = get_connection()
    conn.execute(ddl_table_task)
    conn.execute(ddl_table_record_task)
    conn.execute(ddl_table_record_result_task)

    conn.execute(ddl_augmentate_task)
    conn.execute(ddl_augmentate_record_task)
    conn.execute(ddl_augmentate_record_result_task)

    conn.execute(ddl_validate_task)
    conn.execute(ddl_validate_record_task)
    conn.execute(ddl_validate_record_result_task)

    conn.execute(ddl_ability_table_task)
    conn.execute(ddl_ability_table_record_task)

    conn.execute(ddl_capacitate_task)
    conn.execute(ddl_capacitate_record_task)
    # conn.execute(ddl_capacitate_record_result_task)

    conn.execute(ddl_generate_task)
    conn.execute(ddl_generate_record_task)
    conn.execute(ddl_generate_record_result_task)
    conn.execute(ddl_offline_evaluate_task)
    conn.execute(ddl_offline_evaluate_record_task)
    conn.execute(ddl_offline_evaluate_record_result_task)
    conn.execute(ddl_off_agent_eva_task)
    conn.execute(ddl_off_agent_eva_record_task)

# ---- 用pymysql 操作数据库
def get_connection():
    # conn = pymysql.connect(host=global_host, port=global_port, db=global_db,
    #                        user=global_user, password=global_password, charset='utf8mb4', connect_timeout=30)

    conn = sqlite3.connect(global_database)
    return conn


# ---- 使用 with 的方式来优化代码
class UsingMysql(object):

    def __init__(self, commit=True, log_time=True, log_label='cost'):
        self._log_time = log_time
        self._commit = commit
        self._log_label = log_label

    def __enter__(self):

        # 如果需要记录时间
        if self._log_time is True:
            self._start = default_timer()

        # 在进入的时候自动获取连接和cursor
        conn = get_connection()
        conn.row_factory = sqlite3.Row
        # cursor = conn.cursor(pymysql.cursors.DictCursor)
        # conn.autocommit = False
        cursor = conn.cursor()

        self._conn = conn
        self._cursor = cursor
        return self

    def __exit__(self, *exc_info):
        # 提交事务
        if self._commit:
            self._conn.commit()
        # 在退出的时候自动关闭连接和cursor
        self._cursor.close()
        self._conn.close()

        if self._log_time is True:
            diff = default_timer() - self._start
            logger.info('-- {}: {} sec', self._log_label, diff)

    # ========= 一系列封装的业务方法
    # 返回 count
    def get_count(self, sql, params=None, count_key='count(ID)'):
        self.cursor.execute(sql, params)
        data = self.cursor.fetchone()
        if not data:
            return 0
        return data[count_key]

    def fetch_one(self, sql, params=None):
        if params is None:
            self.cursor.execute(sql)
        else:
            self.cursor.execute(sql, params)
        return self.cursor.fetchone()

    def fetch_all(self, sql, params=None):
        if params is None:
            self.cursor.execute(sql)
        else:
            self.cursor.execute(sql, params)
        return self.cursor.fetchall()

    def fetch_by_pk(self, sql, pk=None):
        if pk is None:
            self.cursor.execute(sql)
        else:
            self.cursor.execute(sql, (pk,))
        return self.cursor.fetchall()

    def update_by_pk(self, sql, params=None):
        if params is None:
            self.cursor.execute(sql)
        else:
            self.cursor.execute(sql, params)

    @property
    def cursor(self):
        return self._cursor
