from lib.llm.manager.llm_manager import llm_manager
evaluate_llm = llm_manager.get_llm_accessor(model="deepseek-r1:1.5b",
                                            url="http://10.18.0.8:40000/v1/",
                                            temperature=0.0,
                                            max_model_len=8000)
response = evaluate_llm.invoke("你好", streaming=False).content
print(response)  # 应返回正常内容

#超时测试
# 模拟长时间阻塞（例如在 llm.invoke 中添加 time.sleep(130)）
response = evaluate_llm.invoke("你好", streaming=False).content
print(response)  # 应返回 "请求超时，未获得响应"