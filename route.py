# coding=utf-8
import argparse
import os

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
# from flask import Flask
# from flask_cors import *
from loguru import logger
from fastapi import HTTPException

from api import task, system, tool, ability_valid, multi_turn_dialogue, off_agent_eva
from app import config
from app.startup import startup

# app = Flask(__name__)
# CORS(app, supports_credentials=True)
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
# 配置 CORS 中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 允许所有域名进行跨域请求
    allow_credentials=True,  # 允许跨域请求携带 Cookie 等凭证
    allow_methods=["*"],  # 允许所有方法（GET, POST, PUT, DELETE 等）
    allow_headers=["*"],  # 允许所有请求头
)

# 挂载静态资源目录
base_dir = os.path.join(os.path.dirname(__file__), "dist")
static_dir = os.path.join(base_dir, "static")
style_dir = os.path.join(base_dir, "style")
iconfont_dir = os.path.join(base_dir, "iconfont")

if os.path.exists(static_dir):
    app.mount("/static", StaticFiles(directory=static_dir), name="static")
if os.path.exists(style_dir):
    app.mount("/style", StaticFiles(directory=style_dir), name="style")
if os.path.exists(iconfont_dir):
    app.mount("/iconfont", StaticFiles(directory=iconfont_dir), name="iconfont")

# 根路径返回 index.html
@app.get("/")
def read_index():
    index_path = os.path.join(os.path.dirname(__file__), "dist", "index.html")
    if os.path.exists(index_path):
        return FileResponse(index_path)
    else:
        raise HTTPException(status_code=404, detail="index.html 不存在")

if __name__ == '__main__':
    # app.run(host, port, debug, options)
    # 默认值：host="127.0.0.1", port=5000, debug=False
    # 参数解析
    # 加载工程配置文件

    # 参数解析
    parser = argparse.ArgumentParser()
    parser.add_argument('-m', type=str, default='debug', help='input run mode')
    parser.add_argument('-n', type=str, default='thbrain-service-grape', help='input app name')
    args = parser.parse_args()

    # 启动模式( debug:本地调试; release:生产环境 ）
    app_mode = args.m
    # APP Home
    app_home = os.path.dirname(__file__)

    # 加载log配置文件
    config.load_log_config(app_home, app_mode)

    # 加载工程配置文件
    logger.info("application startup with {} mode", app_mode)
    config.load(app_home, app_mode)
    app_config = config.get_config()
    logger.info("application configs is {}", app_config)

    try:
        # 启动处理
        startup()

        # 加载路由
        app.mount("/api/task", task.app)
        app.mount("/api/system", system.app)
        app.mount("/api/tool", tool.app)
        app.mount("/api/ability", ability_valid.app)
        app.mount("/api/multi_turn_dialogue", multi_turn_dialogue.app)
        app.mount("/api/off_agent_eva", off_agent_eva.app)
        # 启动服务
        serviceAddress = app_config['service']
        url = f"http://{serviceAddress['address']}:{serviceAddress['port']}/"
        print(f"Web页面已启动，请访问：{url}")
        logger.info(f"Web页面已启动，请访问：{url}")

        uvicorn.run(app, host=serviceAddress['address'], port=serviceAddress['port'])

    except Exception as e:
        print(str(e))
        logger.error("application start error: {}", str(e))
