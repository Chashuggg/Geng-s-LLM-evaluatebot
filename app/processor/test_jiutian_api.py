from langchain.chat_models import ChatOpenAI
import time
start_time = time.time()
query = 'Hi'
# query = {'role': 'system', 'content': 'Hi'}
client= ChatOpenAI(
        model_name="qwen:7b",
        openai_api_base="http://117.134.14.236:40000/v1/",
        openai_api_key="EMPTY",
        streaming=True,
        temperature=0.0
)
response=client.invoke(query)
print(response.content)
end_time = time.time()

execution_time = end_time - start_time
print("代码执行时间为：", execution_time, "秒")