# coding=utf-8
import json
import os
import time
import traceback

import requests
from loguru import logger
from fastapi import FastAPI, Request
from fastapi.params import Body
from typing import List, Dict, Any, Union

from pydantic import BaseModel, Field

from algorithm.extract_data import process_extraction_rules

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


class ParamFormat(BaseModel):  # 请求体参数
    define_symbol: str  # 用户API接口入参名称
    true_symbol: str
    value: Any
    type: str = Field("auto", description="参数类型 (auto, str, int, float, bool, json, list, dict)")


@app.post('/question/extract')
async def extract_questions(request: Request = None,
                            path: str = Body(embed=True, description="文件路径"),
                            ):
    config_path = path + os.sep + "config.json"
    question_path = path + os.sep + "question.json"
    try:
        with open(config_path, 'r', encoding='utf-8') as f:
            extract_rules = json.load(f)

        with open(question_path, 'r', encoding='utf-8') as f:
            all_questions = json.load(f)
        extracted_questions = process_extraction_rules(extract_rules, all_questions)
        return extracted_questions
    except Exception as e:
        logger.error("error when extract data . {}", traceback.format_exc())
        return fail(500, str(e))


def fail(code, msg):
    return {"rtn": 1, "code": code, "msg": msg, "data": {}}


def parse_json_to_params(json_str: str) -> List[ParamFormat]:
    try:
        data = json.loads(json_str)
        flat_data = flatten_json(data)

        params = []
        for path, value in flat_data.items():
            params.append(ParamFormat(
                define_symbol=path,
                true_symbol=path,
                value=value,
                type=_infer_type(value)
            ))
        return params
    except json.JSONDecodeError as e:
        logger.error(f"JSON解析错误: {str(e)}")
        raise ValueError("无效的JSON格式") from e
    except Exception as e:
        logger.error(f"参数解析错误: {str(e)}")
        raise RuntimeError("参数解析失败") from e


def _infer_type(value: Any) -> str:
    """推断值的类型"""
    if isinstance(value, str):
        return "str"
    elif isinstance(value, bool):
        return "bool"
    elif isinstance(value, int):
        return "int"
    elif isinstance(value, float):
        return "float"
    elif isinstance(value, (list, dict)):
        return "json"
    return "auto"


def flatten_json(data: Union[Dict, List], parent_key: str = '', separator: str = '.') -> Dict[str, Any]:
    items = {}

    if isinstance(data, dict):
        for k, v in data.items():
            new_key = f"{parent_key}{separator}{k}" if parent_key else k
            if isinstance(v, (dict, list)):
                items.update(flatten_json(v, new_key, separator))
            else:
                items[new_key] = v
    elif isinstance(data, list):
        for i, item in enumerate(data):
            new_key = f"{parent_key}{separator}{i}" if parent_key else str(i)
            if isinstance(item, (dict, list)):
                items.update(flatten_json(item, new_key, separator))
            else:
                items[new_key] = item
    else:
        items[parent_key] = data

    return items


# user_json = '''
# {
#     "model": "qwen:7b",
#     "temperature": 0.7,
#     "messages": [
#         {"role": "system", "content": "You are a helpful assistant"},
#         {"role": "user", "content": "Hello!"}
#     ]
# }
# '''


@app.post('/params/extract')
async def extract_params(request: Request = None,
                         input_json: str = Body(embed=True, description="请求体json内容"),
                         ):
    logger.info(f"input_json:{input_json}")
    request_params = parse_json_to_params(input_json)
    # print(request_params)

    return request_params


def set_nested_value(container: Union[Dict, List], path: str, real_path: str, value: Any, prompt=None):
    if not prompt:
        actual_value = value
    else:
        actual_value = prompt if path != real_path else value

    keys = path.split('.')
    current = container

    for i, key in enumerate(keys[:-1]):
        if key.isdigit():
            index = int(key)
            if not isinstance(current, list):
                raise TypeError(f"Expected list at '{'.'.join(keys[:i + 1])}' but got {type(current)}")
            if index >= len(current):
                current.extend([None] * (index - len(current) + 1))
            if current[index] is None:
                current[index] = [] if keys[i + 1].isdigit() else {}
            current = current[index]

        else:
            if not isinstance(current, dict):
                raise TypeError(f"Expected dict at '{'.'.join(keys[:i + 1])}' but got {type(current)}")
            if key not in current:
                current[key] = [] if keys[i + 1].isdigit() else {}
            current = current[key]

    last_key = keys[-1]
    if isinstance(current, list) and last_key.isdigit():
        index = int(last_key)
        if index >= len(current):
            current.extend([None] * (index - len(current) + 1))
        current[index] = actual_value
    elif isinstance(current, dict):
        current[last_key] = actual_value
    else:
        raise TypeError(f"Unsupported container type at path '{path}': {type(current)}")


def get_nested_value(container: Union[Dict, List], path: str) -> Any:
    keys = path.split('.')
    current = container
    for key in keys:
        if isinstance(current, list) and key.isdigit():
            index = int(key)
            if index >= len(current):
                raise IndexError(f"Index {index} out of range at path '{path}'")
            current = current[index]
        elif isinstance(current, dict):
            if key not in current:
                raise KeyError(f"Key '{key}' not found at path '{path}'")
            current = current[key]
        else:
            raise TypeError(f"Unsupported type at path '{path}': {type(current)}")
    return current


def prepare_payload(request_params: List[dict], prompt=None) -> Dict:
    payload = {}
    type_converters = {
        "int": int,
        "float": float,
        "bool": lambda x: str(x).lower() == "true",
        "json": json.loads,
        "str": str
    }
    logger.info(f"req:{request_params}")
    for param in request_params:
        logger.info(f"param:{param}")
        try:
            value = param['value']
            if param['type'] != "auto" and param['type'] in type_converters:
                value = type_converters[param['type']](value)

            target_path = param['define_symbol']
            real_path = param['true_symbol']

            set_nested_value(payload, target_path, real_path, value, prompt)

        except (TypeError, ValueError, IndexError) as e:
            logger.error(f"Error processing param {param['define_symbol']}: {str(e)}")
            raise RuntimeError(f"Invalid parameter format: {param['define_symbol']}") from e

    logger.debug(f"Constructed payload: {json.dumps(payload, indent=2)}")
    return payload


def extract_response(resp_data: dict, target_field: str, type=None) -> Any:
    if not target_field:
        return resp_data
    if not type:
        try:
            response = get_nested_value(resp_data, target_field)
            return {
                "data": response,
                "code": 200
            }
        except Exception as e:
            return {
                "data": str(e),
                "code": 429
            }
    else:
        response = get_nested_value(resp_data, target_field)
        return response


def send_request(headers: dict, url: str, payload: Dict) -> Any:
    logger.info(f"headers:{headers},url:{url},payload:{payload}")
    start_time = time.time()
    response = requests.post(
        url=url,
        headers=headers,
        json=payload,
        timeout=30
    )
    # response.raise_for_status()
    # logger.info(f"Status code: {response.status_code}")
    resp_data, first_token_latency = process_sse_response(response, start_time)
    return resp_data, first_token_latency


def process_sse_response(response, start_time: float):
    first_token_received = False
    first_token_latency = 0.0
    chunks = []
    final_json = None

    for line in response.iter_lines():
        line = line.decode('utf-8').strip()
        # logger.info(f"current line:{line}")

        if not first_token_received and line.startswith('data: ') and line != 'data: [DONE]':
            first_token_latency = time.time() - start_time
            first_token_received = True
            logger.info(f"First token received at: {first_token_latency:.3f} seconds")

        if not line:
            continue

        if line.startswith('data: '):
            data = line[6:].strip()
            if data == '[DONE]':
                break

            try:
                obj = json.loads(data)
                # 保存最后一个有效的数据块作为基础结构
                if obj.get('choices') and len(obj['choices']) > 0:
                    final_json = obj

                # 提取并拼接content内容
                choices = obj.get('choices', [])
                for choice in choices:
                    delta = choice.get('delta', {})
                    if 'content' in delta:
                        chunks.append(delta['content'])

            except json.JSONDecodeError:
                continue

    # 构建最终结果
    if final_json:
        # 更新content为完整拼接的内容
        full_content = ''.join(chunks)

        # 处理编码问题
        try:
            full_content = full_content.encode('latin1').decode('utf-8')
        except (UnicodeEncodeError, UnicodeDecodeError):
            pass

        # 更新到最终的JSON结构中
        if (final_json.get('choices') and
                len(final_json['choices']) > 0 and
                'delta' in final_json['choices'][0]):
            final_json['choices'][0]['delta']['content'] = full_content

        return final_json, first_token_latency
    else:
        return response.json(), None


@app.post('/url/connect')
async def connect_api(request: Request = None,
                      header_params: dict = Body(embed=True, description="请求头字典内容"),
                      api_base_url: str = Body(embed=True, description="请求url"),
                      request_params: List[dict] = Body(embed=True, description="请求头字典内容"),
                      ):
    logger.info(f"request_params:{request_params}")
    payload = prepare_payload(request_params)
    logger.info(f"payload:{payload}")
    try:
        # api_base_url = api_base_url.replace("127.0.0.1", "0.0.0.0")
        resp_data = send_request(headers=header_params, url=api_base_url, payload=payload)
        return {
            "data": resp_data[0],
            "code": 200
        }
    except Exception as e:
        return {
            "data": str(e),
            "code": 429
        }

# request_params = parse_json_to_params(user_json)
# request_params[5].true_symbol="prompt"
# print(request_params)
# payload = prepare_payload(request_params, entry)
# print(payload)
# header_params = {'Content-Type': 'application/json'}
# res = send_request_and_extract(headers=header_params, url="http://117.134.14.236:40000/v1/chat/completions",
#                                payload=payload, target_field='choices.0.message.content')
# print(f"final_res:{res}")
