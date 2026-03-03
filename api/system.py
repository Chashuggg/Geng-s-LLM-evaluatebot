# coding=utf-8
import traceback

#from flask import jsonify, Blueprint
from loguru import logger
from fastapi import FastAPI, Request
from fastapi.params import Body


# api目录下

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

@app.get('/status')
def get_system_status():
    try:
        return success()
    except Exception as e:
        logger.error("error when get_system_status. {}", traceback.format_exc())
        return fail(500, str(e))

def success_with_data(data):

    return {"rtn": 0, "msg": "", "data": data}


def success():
    return {"rtn": 0, "msg": "", "data": {}}


def fail(code, msg):
    return {"rtn": 1, "code": code, "msg": msg, "data": {}}
