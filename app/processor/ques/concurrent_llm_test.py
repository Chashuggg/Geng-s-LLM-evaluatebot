import asyncio
import time
import json
from dataclasses import dataclass
from typing import List, Dict, Optional
import statistics
from datetime import datetime
from langchain_community.chat_models import ChatOpenAI

@dataclass
class RequestResult:
    """单个请求的结果统计"""
    request_id: int
    first_token_time: float  # 首帧响应时间(秒)
    total_tokens: int
    total_time: float  # 总响应时间(秒)
    tokens_per_second: float
    success: bool
    error: Optional[str] = None

class ConcurrentLLMTester:
    def __init__(self, base_url: str, model_name: str, concurrent_requests: int = 32, openai_api_key: str = "EMPTY"):
        self.base_url = base_url
        self.model_name = model_name
        self.concurrent_requests = concurrent_requests
        self.openai_api_key = openai_api_key
        self.results: List[RequestResult] = []
        
        # 创建LangChain客户端
        self.client = ChatOpenAI(
            model_name=model_name,
            openai_api_base=base_url,
            openai_api_key=openai_api_key,
            streaming=True,
            temperature=0.0
        )
        
    async def single_request(self, request_id: int, query: str) -> RequestResult:
        """执行单个请求并统计性能指标"""
        start_time = time.time()
        first_token_time = None
        total_tokens = 0
        
        try:
            # 使用LangChain的流式调用
            response = self.client.stream(query)
            
            # 处理流式响应
            for chunk in response:
                # 记录首帧时间
                if first_token_time is None:
                    first_token_time = time.time() - start_time
                
                # 统计token数量（简单估算）
                if hasattr(chunk, 'content') and chunk.content:
                    total_tokens += len(chunk.content.split())
            
            total_time = time.time() - start_time
            tokens_per_second = total_tokens / total_time if total_time > 0 else 0
            
            return RequestResult(
                request_id=request_id,
                first_token_time=first_token_time or 0,
                total_tokens=total_tokens,
                total_time=total_time,
                tokens_per_second=tokens_per_second,
                success=True
            )
                
        except Exception as e:
            total_time = time.time() - start_time
            return RequestResult(
                request_id=request_id,
                first_token_time=0,
                total_tokens=0,
                total_time=total_time,
                tokens_per_second=0,
                success=False,
                error=str(e)
            )
    
    async def run_concurrent_test(self, query: str = "Hi") -> Dict:
        """运行并发测试"""
        print(f"开始并发测试: {self.concurrent_requests} 个并发请求")
        print(f"测试查询: {query}")
        print(f"目标服务器: {self.base_url}")
        print("-" * 60)
        
        # 先测试单个请求是否正常
        print("正在测试单个请求...")
        single_result = await self.single_request(0, query)
        print(f"单个请求测试结果: {'成功' if single_result.success else '失败'}")
        if not single_result.success:
            print(f"错误信息: {single_result.error}")
            return self.generate_report()
        
        print("单个请求测试通过，开始并发测试...")
        
        # 创建并发任务
        tasks = [
            self.single_request(i, query) 
            for i in range(self.concurrent_requests)
        ]
        
        # 并发执行所有请求
        self.results = await asyncio.gather(*tasks)
        
        # 生成测试报告
        return self.generate_report()
    
    def generate_report(self) -> Dict:
        """生成性能测试报告"""
        successful_results = [r for r in self.results if r.success]
        failed_results = [r for r in self.results if not r.success]
        
        report = {
            "测试时间": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "总请求数": len(self.results),
            "成功请求数": len(successful_results),
            "失败请求数": len(failed_results),
            "成功率": f"{(len(successful_results) / len(self.results) * 100):.2f}%"
        }
        
        if successful_results:
            # 首帧响应时间统计
            first_token_times = [r.first_token_time * 1000 for r in successful_results]  # 转换为毫秒
            report["首帧响应时间"] = {
                "平均(ms)": f"{statistics.mean(first_token_times):.2f}",
                "最小(ms)": f"{min(first_token_times):.2f}",
                "最大(ms)": f"{max(first_token_times):.2f}",
                "中位数(ms)": f"{statistics.median(first_token_times):.2f}",
                "95百分位(ms)": f"{self.percentile(first_token_times, 0.95):.2f}",
                "是否满足<500ms要求": "是" if max(first_token_times) < 500 else "否"
            }
            
            # 吞吐率统计
            total_tokens = sum(r.total_tokens for r in successful_results)
            total_time = max(r.total_time for r in successful_results)  # 最长时间作为总时间
            total_throughput = total_tokens / total_time if total_time > 0 else 0
            
            report["吞吐性能"] = {
                "总token数": total_tokens,
                "总耗时(秒)": f"{total_time:.2f}",
                "总吞吐率(tokens/s)": f"{total_throughput:.2f}",
                "平均单请求tokens": f"{total_tokens / len(successful_results):.2f}",
                "是否满足≥550 tokens/s要求": "是" if total_throughput >= 550 else "否"
            }
            
            # 详细统计
            report["详细统计"] = {
                "平均总响应时间(秒)": f"{statistics.mean([r.total_time for r in successful_results]):.3f}",
                "平均tokens/秒": f"{statistics.mean([r.tokens_per_second for r in successful_results]):.2f}",
                "最小tokens/秒": f"{min([r.tokens_per_second for r in successful_results]):.2f}",
                "最大tokens/秒": f"{max([r.tokens_per_second for r in successful_results]):.2f}"
            }
        
        if failed_results:
            report["失败详情"] = [
                {
                    "请求ID": r.request_id,
                    "错误信息": r.error,
                    "总耗时(秒)": f"{r.total_time:.3f}"
                }
                for r in failed_results
            ]
        
        return report
    
    def percentile(self, data, p):
        """计算百分位数"""
        sorted_data = sorted(data)
        k = (len(sorted_data) - 1) * p
        f = int(k)
        c = k - f
        if f + 1 >= len(sorted_data):
            return sorted_data[-1]
        return sorted_data[f] + c * (sorted_data[f + 1] - sorted_data[f])
    
    def print_report(self, report: Dict):
        """打印测试报告"""
        print("\n" + "=" * 60)
        print("大模型并发性能测试报告")
        print("=" * 60)
        
        # 基本信息
        print(f"测试时间: {report['测试时间']}")
        print(f"总请求数: {report['总请求数']}")
        print(f"成功请求数: {report['成功请求数']}")
        print(f"失败请求数: {report['失败请求数']}")
        print(f"成功率: {report['成功率']}")
        print()
        
        # 首帧响应时间
        if '首帧响应时间' in report:
            print("首帧响应时间分析:")
            first_token = report['首帧响应时间']
            for key, value in first_token.items():
                print(f"  {key}: {value}")
            print()
        
        # 吞吐性能
        if '吞吐性能' in report:
            print("吞吐性能分析:")
            throughput = report['吞吐性能']
            for key, value in throughput.items():
                print(f"  {key}: {value}")
            print()
        
        # 详细统计
        if '详细统计' in report:
            print("详细性能统计:")
            details = report['详细统计']
            for key, value in details.items():
                print(f"  {key}: {value}")
            print()
        
        # 失败详情
        if '失败详情' in report:
            print("失败请求详情:")
            for failure in report['失败详情']:
                print(f"  请求ID {failure['请求ID']}: {failure['错误信息']}")
        
        print("=" * 60)

async def main():
    """主函数"""
    # 配置参数
    BASE_URL = "http://192.168.75.134:17500/v1"
    MODEL_NAME = "qwen:7b"
    OPENAI_API_KEY = "pg-proj-4SwoKIUSqnhMMZCVB3HESOlkPS9eHsnFfE3T9l4mWgbwMzoT79DMcmvbyhRpoG6m"
    CONCURRENT_REQUESTS = 32
    TEST_QUERY = "你好"
    
    # 创建测试器
    tester = ConcurrentLLMTester(BASE_URL, MODEL_NAME, CONCURRENT_REQUESTS, OPENAI_API_KEY)
    
    try:
        # 运行测试
        report = await tester.run_concurrent_test(TEST_QUERY)
        
        # 打印报告
        tester.print_report(report)
        
        # 保存详细报告到文件
        with open(f"concurrent_test_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json", 'w', encoding='utf-8') as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        print(f"\n详细报告已保存到文件")
        
    except Exception as e:
        print(f"测试执行失败: {e}")

if __name__ == "__main__":
    # 运行异步主函数
    asyncio.run(main())