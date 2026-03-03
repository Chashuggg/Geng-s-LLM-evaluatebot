#!/usr/bin/python
# -*- coding: UTF-8 -*-
import asyncio
import json
import logging
import threading
import time
from typing import Union, List, Tuple, Any
import tiktoken
from langchain.callbacks import AsyncIteratorCallbackHandler
from langchain_community.chat_models import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage, AIMessage, BaseMessage
from loguru import logger
from sse_starlette.sse import ContentStream
from lib.llm.manager.common import singleton, wrap_done
# from lib.llm.manager.detector import sen
from lib.llm.manager.multi_turn_context import context
import langchain
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from functools import partial
from typing import Union, Optional, AsyncGenerator
from langchain.schema import BaseMessage


@singleton
class LlmManager:
    def get_llm_accessor(self, model, url, temperature, max_model_len, api_key="None", **kwargs):
        try:
            if api_key:
                chat_open_ai = ChatOpenAI(
                    model=model,
                    base_url=url,
                    openai_api_key=api_key,
                    temperature=temperature,
                    **kwargs,
                )
            else:
                chat_open_ai = ChatOpenAI(
                    model=model,
                    base_url=url,
                    openai_api_key="None",
                    max_retries=0,
                    temperature=temperature,
                    **kwargs
                )
            return LlmAccessor(chat_open_ai, max_model_len)
        except Exception as e:
            raise Exception("model not found. {}".format(model))


llm_manager = LlmManager()


class LlmResponse:
    def __init__(self,
                 streaming: bool = False,
                 response: Union[BaseMessage, ContentStream] = None,
                 first_token_time: Optional[float] = None):  # 新增首个token时间字段
        self._streaming = streaming
        self._response = response
        self._first_token_time = first_token_time  # 记录首个token到达时间（秒）

    @property
    def first_token_time(self) -> Optional[float]:
        """获取首个token到达时间（仅流式调用有效）"""
        return self._first_token_time

    @property
    def content(self) -> str:
        if self._streaming:
            # 流式响应已被拼接成完整字符串
            return self._response
        return self._response.content


def run_async_in_thread(coro):
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def default_history_provider():
    return context.get_chat_history()


def default_stream_response_formatter(response, response_id=None):
    if isinstance(response, dict):  # 直接处理字典
        text = json.dumps({
            "text": response,
            "message_id": response_id
        })
    else:  # 处理 AIMessage 等对象
        text = json.dumps({
            "text": {"content": str(response)},
            "message_id": response_id
        })
    return f'data:{text}\n'


async def completion_iterator(chat_open_ai, messages, streaming=False):
    callback = AsyncIteratorCallbackHandler()
    task = asyncio.create_task(wrap_done(
        chat_open_ai.agenerate(messages=messages, callbacks=[callback]),
        callback.done),
    )
    if streaming:
        is_first_token = True
        async for token in callback.aiter():
            logger.info(f"received:{token}")

            # 第一个token总是为一个半角空格，原因不明，暂时强制去掉
            if is_first_token:
                is_first_token = False
                if not token or len(token.strip()) == 0:
                    continue
            # 调用格式化工具对token进行格式化, 并推送向全局的response_handler
            response_token = token
            logger.info(f"****:{response_token}")

            yield response_token
    else:

        answer = ""
        async for token in callback.aiter():
            answer += token
        yield answer
    await task


class LlmAccessor:
    def __init__(self, raw_api: ChatOpenAI, max_model_len):
        self.llm = raw_api
        self._model_name = raw_api.model_name
        self.max_model_len = max_model_len

    @property
    def model_name(self):
        return self._model_name

    model = model_name

    def invoke(self, messages: Union[str, List[BaseMessage], List[List[BaseMessage]]],
               streaming: bool = False,
               history_provider=default_history_provider,
               **kwargs):
        input_messages = []
        try:
            input_messages = convert_iterable_message(
                self.model_name,
                messages,
                history_provider() if history_provider else None
            )
        except Exception as e:
            raise ValueError(f"消息转换失败: {str(e)}")

        input_messages = check_tokens_num(input_messages, self.llm.model_name, self.max_model_len)
        logger.info(f"Input messages: {input_messages}")

        if streaming:
            async def _collect_stream() -> Tuple[str, float]:
                """收集流式响应并记录首个token时间"""
                content = ""
                first_token_time = None
                start_time = time.time()
                received_any_token = False

                try:
                    # 直接使用 llm 的异步流式方法
                    async for chunk in self.llm.astream(input=input_messages):
                        # 记录接收到的chunk
                        logger.info(f"Received chunk type: {type(chunk)}, content: {chunk.content}")

                        if not received_any_token:
                            received_any_token = True
                            first_token_time = time.time() - start_time
                            logger.info(f"First token received at: {first_token_time:.4f}s")

                        # 直接使用chunk的内容
                        content += chunk.content
                except Exception as e:
                    logger.error(f"Error during streaming: {str(e)}")
                    raise

                if not received_any_token:
                    logger.warning("No tokens received during streaming")

                return content, first_token_time

            # 同步环境中运行异步收集
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
            try:
                content, first_token_time = loop.run_until_complete(_collect_stream())
                logger.info(f"Final content length: {len(content)}, first_token_time: {first_token_time}")

                # 创建包含内容的 HumanMessage
                from langchain.schema import HumanMessage
                response_message = HumanMessage(content=content)
                logger.info(f"response_message:{response_message},ftt:{first_token_time}")
                return LlmResponse(
                    streaming=False,
                    response=response_message,
                    first_token_time=first_token_time
                )
            except Exception as e:
                logger.error(f"Error in stream collection: {str(e)}")
                raise
            finally:
                loop.close()
        else:
            request_start = time.time()
            logger.info(f"Start sync call | model:{self.model_name}")

            def _sync_invoke():
                try:
                    return self.llm.invoke(
                        input=input_messages,
                        timeout=300,
                        **kwargs
                    )
                except Exception as e:
                    logger.error(f"LLM service error: {str(e)}")
                    raise

            try:
                with ThreadPoolExecutor(max_workers=1) as executor:
                    future = executor.submit(_sync_invoke)

                    response = future.result(timeout=300)
                    cost_time = time.time() - request_start
                    logger.success(f"Request success | cost:{cost_time:.1f}s")
                    return LlmResponse(streaming=False, response=response)

            except TimeoutError:
                future.cancel()
                logger.error("Timeout after 5 minutes")
                raise Exception("请求超时，未获得响应")

            except Exception as e:
                logger.error(f"Request failed | error:{type(e).__name__}")
                raise


def serialize_messages(message):
    if isinstance(message, SystemMessage):
        return {
            "role": "system",
            "content": message.content,
        }
    elif isinstance(message, HumanMessage):
        return {
            "role": "user",
            "content": message.content,
        }
    elif isinstance(message, AIMessage):
        return {
            "role": "ai",
            "content": message.content,
        }
    else:
        return json.dumps(message)


def check_tokens_num(messages, model_name, model_max_tokens):
    messages_tokens_num = count_total_message_tokens(messages, model_name)

    if messages_tokens_num > model_max_tokens:
        while (messages_tokens_num > model_max_tokens):
            messages_tokens_num -= count_total_message_tokens(messages[0], model_name)
            messages.pop(0)
        if len(messages) > 0:
            logger.info("经过预处理后，提问token长度为{}.".format(messages_tokens_num))
            return messages
        else:
            raise Exception("提问token长度超过{}.".format(model_max_tokens))
    else:
        logger.info("无需预处理，提问token长度为{}.".format(messages_tokens_num))
        return messages


def get_encoding(model):
    try:
        return tiktoken.encoding_for_model(model)
    except KeyError:
        return tiktoken.get_encoding("cl100k_base")


def get_tokens_per_message(model):
    if model == "gpt-3.5-turbo":
        tokens_per_message = (
            4  # every message follows <|start|>{role/name}\n{content}<|end|>\n
        )
    else:
        # TODO qwen-72b下应该是什么
        tokens_per_message = (
            4
        )
    return tokens_per_message


def count_total_message_tokens(messages, model):
    encoding = get_encoding(model)
    tokens_per_message = get_tokens_per_message(model)

    num_tokens = 0
    if isinstance(messages, SystemMessage) or isinstance(messages, HumanMessage):
        num_tokens += tokens_per_message
        content = messages.content
        for value in content:
            if isinstance(value, str):
                num_tokens += len(encoding.encode(value))
    else:
        for message in messages:
            if isinstance(message, SystemMessage) or isinstance(message, HumanMessage):
                num_tokens += tokens_per_message
                content = message.content
                for value in content:
                    if isinstance(value, str):
                        num_tokens += len(encoding.encode(value))
    num_tokens += 3  # every reply is primed with <|start|>assistant<|message|>
    return num_tokens


# def convert_iterable_message(messages, histories):
#     out_massages = []
#     out_massages.append(SystemMessage(content="请对每次用户的每个回答都进行think。"))
#     if histories:
#         for history in histories:
#             if 'content' in history and history['content']:
#                 h = convert_message_from_dict(history)
#                 out_massages.append(h)
#         # for history in histories:
#         #     content = history.get('content', "对不起，我不知道")  # 设置默认值
#         #     if content:  # 如果content不是空字符串或者None
#         #         h = convert_message_from_dict({**history, 'content': content})
#         #         out_massages.append(h)
#         #     else:
#         #         # 也可以选择在content为空时设置一个默认值，或进行其它处理
#         #         content = "对不起，我不知道"
#         #         h = convert_message_from_dict({**history, 'content': content})
#         #         out_massages.append(h)
#     # out_massages = None
#     if isinstance(messages, str):
#         out_massages.append(HumanMessage(content=messages))
#     elif isinstance(messages, dict):
#         out_massages.append(convert_message_from_dict(messages))
#     elif isinstance(messages, List):
#         if len(messages) == 0:
#             raise Exception("messages can not be empty.")
#         m = messages[0]
#         if isinstance(m, List):
#             for h in m:
#                 out_massages.append(h)
#         else:
#             for message in messages:
#                 if isinstance(message, BaseMessage):
#                     out_massages.append(message)
#                 elif isinstance(message, dict):
#                     out_massages.append(convert_message_from_dict(message))
#                 elif isinstance(message, str):
#                     out_massages.append(HumanMessage(content=message))
#                 else:
#                     raise Exception(f"messages format not supported. {type(messages)}")
#     return out_massages
def convert_iterable_message(model_name, messages, histories):
    # out_massages.append(SystemMessage(content="请对每次用户的每个回答都进行think。"))  # 确保至少有一条消息
    out_messages = []
    # 处理历史记录
    if histories:
        for history in histories:
            if isinstance(history, dict) and 'content' in history:
                out_messages.append(convert_message_from_dict(history))

    # 处理当前消息
    if isinstance(messages, str):
        out_messages.append(HumanMessage(content=messages))
    elif isinstance(messages, list):
        for msg in messages:
            if isinstance(msg, BaseMessage):
                out_messages.append(msg)
            elif isinstance(msg, dict):
                out_messages.append(convert_message_from_dict(msg))
            else:
                raise ValueError(f"不支持的消息类型: {type(msg)}")
    else:
        raise ValueError("messages 必须是字符串或消息列表")

    return out_messages  # 确保返回非空列表


# def convert_message_from_dict(dict_msg):
#     if 'role' in dict_msg:
#         role = dict_msg['role']
#         content = dict_msg['content']
#         if role == 'system':
#             return SystemMessage(content=content)
#         elif role == 'user':
#             return HumanMessage(content=content)
#         elif role == 'ai' or role == 'assistant':
#             return AIMessage(content=content)
#     return BaseMessage(content=dict_msg)
# def convert_message_from_dict(dict_msg):
#     if 'role' in dict_msg:
#         role = dict_msg['role']
#         content = dict_msg['content']
#         # return HumanMessage(content=content)
#         return BaseMessage(content=dict_msg)
#     return BaseMessage(content=dict_msg)

# def convert_message_from_dict(dict_msg):
#     if 'role' in dict_msg:
#         role = dict_msg['role']
#         content = dict_msg['content']
#         return HumanMessage(content=content)
#     return BaseMessage(content=dict_msg)
def convert_message_from_dict(dict_msg):
    role = dict_msg.get('role', 'user')
    content = dict_msg.get('content', '')

    if role == 'system':
        return SystemMessage(content=content)
    elif role == 'user':
        return HumanMessage(content=content)
    elif role in ('assistant', 'ai'):
        return AIMessage(content=content)
    else:
        return HumanMessage(content=content)  # 默认处理
