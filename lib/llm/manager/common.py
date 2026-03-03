#!/usr/bin/python
# -*- coding: UTF-8 -*-
import asyncio
import logging
from typing import Awaitable
from loguru import logger
def singleton(cls):
    instances = {}

    def wrapper(*args, **kwargs):
        if cls not in instances:
            instances[cls] = cls(*args, **kwargs)
        return instances[cls]

    return wrapper

async def wrap_done(fn: Awaitable, event: asyncio.Event, retries=3):
    try:

        await fn
        return True
    except Exception as e:
        logging.exception(e)
        # TODO: handle exception
        msg = f"Caught exception: {e}"
        logger.error(f'{e.__class__.__name__}: {msg}',
                     exc_info=e)
        return False
    finally:
        # Signal the aiter to stop.
        event.set()

# async def wrap_done(fn: Awaitable, event: asyncio.Event):
#     try:
#         logger.info("oooooooooooo")
#         await fn
#         return True
#     except Exception as e:
#         logger.exception(e)
#         # TODO: handle exception
#         msg = f"Caught exception: {e}"
#         logger.error(f'{e.__class__.__name__}: {msg}',
#                      exc_info=e)
#         return False
#     finally:
#         logger.info("dssssssss")
#
#         # Signal the aiter to stop.
#         event.set()