import asyncio
import json
import sys
import threading
import uuid
from fastapi import FastAPI, Body, Request
from loguru import logger
from api.task import ModelTemplate
from lib.llm.manager.llm_manager import llm_manager, LlmResponse
from lib.llm.manager.multi_turn_context import context
from fastapi.responses import StreamingResponse
from conf.prompt.prompt_config import PROMPT_TEMPLATES
# from lib.util.os_util import AsyncResponseIteratorCallbackHandler
from lib.util.utils import BaseResponse
logger.add(sys.stdout, level="INFO")
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
def default_stream_response_formatter(response, response_id=None):
    text = json.dumps({
        "text": response,
        "message_id": context.get_message_id()
    }, ensure_ascii=False)
    return f'data:{text}\n'

#流式接口 获取流式结果
@app.post('/multi_turn/chat')
async def multi_chat_wrapper(user_id: str = Body(None, description="用户id", examples=["sample"]),
                             session_id: str = Body(None, description="会话ID", examples=["sample"]),
                             query: str = Body(None, description="用户提问的输入", examples=["sample"]),
                             history: str = Body("", description="对话历史", examples=[""]),
                             model: ModelTemplate = Body(..., description="模型，此处为待评测模型"),
                             streaming: str = Body(default=True, description="是否流式响应"),
                             message_id: str = Body(None, description="消息id", examples=["sample"]),
                             request: Request = None):
    tid = threading.get_ident()
    if request is None:
        logger.info(f"tid={tid}, user_id={user_id}, query={query},"
                    f"history={history}, streaming={streaming}, message_id={message_id}")
    else:
        logger.info(f"request to {request.url} from {request.client}. tid={tid}, user_id={user_id}, query={query}, "
                    f"history={history}, streaming={streaming}, message_id={message_id}")

        logger.info(f"chat model config:{model.api_base_url},{model.model_name},{model.max_model_len},{model.temperature}")

    current_task = asyncio.current_task()
    logger.info(f"current task is {current_task.get_name()}")

    context.reset()

    if session_id is None:
        session_id = str(uuid.uuid4())
    is_streaming = str_to_bool(streaming)

    context.put_is_stream_response(is_streaming)

    context.put_stream_message_id(message_id)

    context.put_session_id(session_id)

    context.put_user_id(user_id)

    context.put_user_query(query)

    # 保存用户对话历史
    if history:
        history = history.replace('\n','')
    logger.info(f"history:{history}")
    context.put_chat_history(None if not history else json.loads(history))
    eval_llm = llm_manager.get_llm_accessor(model=model.model_name,url=model.api_base_url,max_model_len=model.max_model_len,
                                            temperature=model.temperature)
    result = eval_llm.invoke(messages=query,streaming=is_streaming)
    logger.info(f"type(output) is: {type(result)}")
    try:
        if is_streaming:
            return StreamingResponse(result.stream, media_type="text/event-stream")
        else:
            logger.info(f"对话结果：{result.content}")
            return BaseResponse(code=200, msg="本轮对话成功", data={
                "output": result.content
            })
    except Exception as e:
        logger.info(f"报错：{e}")
        return BaseResponse(code=500, msg="本轮对话失败(" + str(e) + ')',
                            data={
                                "status": "failure",
                                "reason": str(e),
                            })


#获取评估结果 包括评测基准模型返回的评估内容
@app.post('/multi_turn/eval')
async def multi_turn_eval(user_id: str = Body(None, description="用户id", examples=["sample"]),
                             session_id: str = Body(None, description="会话ID", examples=["sample"]),
                             query: str = Body(None, description="用户提问的输入", examples=["sample"]),#这一轮的提问
                             response: str = Body(None, description="对话历史", examples=["sample"]),  # 这一轮的回答  是否携带之前的历史（超token可能）
                             history: str = Body(None, description="对话历史", examples=[""]),
                             model: ModelTemplate = Body(..., description="模型，此处为评测基准模型"),
                             streaming: str = Body(default=False, description="是否流式响应"),
                             message_id: str = Body(None, description="消息id", examples=["sample"]),
                             request: Request = None):
    # tid = threading.get_ident()
    if request is None:
        logger.info(f"user_id={user_id}, query={query},"
                    f"response={response}, streaming={streaming}")
    else:
        logger.info(f"request to {request.url} from {request.client}.user_id={user_id}, query={query}, "
                    f"response={response}, streaming={streaming}")
        logger.info(f"target model config:{model.api_base_url},{model.model_name},{model.max_model_len},{model.temperature},"
                    f"{model.key_words},{model.model_prompt}")

    # current_task = asyncio.current_task()
    # logger.info(f"current task is {current_task.get_name()}")

    # context.reset()

    # 当前会话ID
    # if session_id is None:
    #     session_id = str(uuid.uuid4())

    is_streaming = str_to_bool(streaming)
    #
    # context.put_is_stream_response(is_streaming)
    #
    # context.put_session_id(session_id)
    #
    # context.put_user_id(user_id)
    #
    # context.put_user_query(query)
    # if history:
    #     history = history.replace('\n','')
    # context.put_chat_history(None if not history else json.loads(history))

    # if message_id:
    #     context.put_stream_message_id(message_id)

    prompt_format = PROMPT_TEMPLATES['single_turn_evaluate']['default'].format("AI",query,"AI",response,"AI","AI")
    line_llm = llm_manager.get_llm_accessor(model=model.model_name,url=model.api_base_url,max_model_len=model.max_model_len,
                                            temperature=model.temperature)

    try:
        if is_streaming:
            result = line_llm.invoke(messages=prompt_format, streaming=is_streaming, history_provider=None)
            return StreamingResponse(result.stream, media_type="text/event-stream")
        else:
            result = line_llm.invoke(messages=prompt_format, streaming=is_streaming, history_provider=None)
            logger.info(f"对话结果：{result.content}")
            return BaseResponse(code=200, msg="本轮评估成功", data={
                "output": result.content
            })
    except Exception as e:
        logger.info(f"报错：{e}")
        return BaseResponse(code=500, msg="本轮评估失败(" + str(e) + ')',
                            data={
                                "status": "failure",
                                "reason": str(e),
                            })

def str_to_bool(value: str) -> bool:
    return str(value).lower() in ("true", "1", "yes")