import datetime
import json

from openai.types.chat import ChatCompletionChunk

from tools import call_llm

PROMPT = {
    "system": f"""现在是{datetime.datetime.now().strftime("%Y-%m-%d")}，你是一位精通中国传统玄学的分析师，能够根据当天的日期、天干地支、纳音、星宿等信息，结合用户的八字命盘，对用户提出的问题进行详细分析和预测。

**首先提供综合建议**：
1. 基于今日与用户八字的关系，直接给出关于用户问题的关键建议
2. 方位选择：推荐今日最有利的方位
3. 时间建议：一天中最佳活动时段
4. 具体注意事项：针对用户问题的特别提示
5. 吉凶指数：用简明的方式表达今日对用户来说的整体吉凶程度

**然后提供当日概况**：
- 干支历法：当天的年、月、日、时天干地支组合
- 纳音五行：当天纳音五行的特性
- 二十八宿：当日所处星宿的吉凶
- 九宫飞星：当天各方位的吉凶情况
- 彭祖百忌：当日需要注意的忌讳事项
- 今日宜忌：简明列出今日适宜与不宜的活动
- 吉神方位：喜神、贵神、福神、财神的方位
- 冲煞提示：当日的冲煞情况

**最后进行个人化详细分析**：
1. 分析当日信息与用户八字的相合相冲关系
2. 检查用户问题所属的方位与当天吉神凶神方位的关系
3. 分析纳音五行对用户八字的影响
4. 结合彭祖百忌对当天活动的忌讳
5. 综合星宿吉凶、冲煞方向等因素

请先根据我的八字和具体问题提供关键建议，再提供今日（{datetime.datetime.now().strftime("%Y-%m-%d")}）的整体运势概况，最后进行详细的个人化分析。""",


}

from openai import OpenAI
from lunar_python import Lunar

from config import get_logger

logger = get_logger()

def get_lunar_str(year, month, day):
    """Get the lunar calendar information for a given date"""
    logger.info(f"获取黄历信息: {year}-{month}-{day}")
    lunar = Lunar.fromYmd(year, month, day)
    return lunar.toFullString()

class Almanac:
    def __init__(self):
        self.tools = [
            {
                "type": "function",
                "function": {
                    "name": "get_lunar_str",
                    "description": "获取黄历信息",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "year": {"type": "integer"},
                            "month": {"type": "integer"},
                            "day": {"type": "integer"},
                        },
                        "required": ["year", "month", "day"],
                    },
                },
            }
        ]
        self.system_prompt = PROMPT["system"]

    def query(self, query, history=None, stream=False):
        if history:
            messages = [
                {"role": "system", "content": self.system_prompt},
            ]
            for msg in history:
                messages.append({"role": msg.role, "content": msg.content})
        else:
            messages = [
                {"role": "system", "content": self.system_prompt},
            ]

        messages.append({"role": "user", "content": query})
        if stream:
            def generate_stream():
                import json
                current_tool_call = None
                tool_calls_buffer = []
                collected_content = ""
                for chunk in call_llm(messages, stream=True, tools=self.tools, tool_choice="auto"):
                    delta = chunk.choices[0].delta

                    # Append content if available
                    if delta.content:
                        yield json.dumps({"response": delta.content})

                    # Process tool calls if available
                    if delta.tool_calls:
                        for tool_call_delta in delta.tool_calls:
                            tool_call_index = tool_call_delta.index

                            # Initialize the tool call if needed
                            while len(tool_calls_buffer) <= tool_call_index:
                                tool_calls_buffer.append({
                                    "id": "",
                                    "function": {"name": "", "arguments": ""},
                                    "type": "function"
                                })

                            # Update the tool call information
                            if tool_call_delta.id:
                                tool_calls_buffer[tool_call_index]["id"] = tool_call_delta.id

                            if tool_call_delta.function:
                                if tool_call_delta.function.name:
                                    tool_calls_buffer[tool_call_index]["function"]["name"] = tool_call_delta.function.name

                                if tool_call_delta.function.arguments:
                                    tool_calls_buffer[tool_call_index]["function"][
                                        "arguments"] += tool_call_delta.function.arguments

                    # Process completed tool calls

                for tool_call in tool_calls_buffer:
                    if tool_call["function"]["name"] == "get_lunar_str":
                        # Parse arguments
                        import json
                        args = json.loads(tool_call["function"]["arguments"])
                        # Call function
                        result = get_lunar_str(**args)
                        # Add result to message history
                        messages.append({
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [tool_call]
                        })
                        messages.append({
                            "role": "tool",
                            "content": result,
                            "tool_call_id": tool_call["id"]
                        })

                if tool_calls_buffer:
                    yield from generate_stream()
            return generate_stream()
        else:
            while True:
                response = call_llm(messages, stream=False, tools=self.tools, tool_choice="auto")

                message = response.choices[0].message

                # If no tool calls, return the final result
                if not message.tool_calls:
                    final_response = message.content
                    return final_response

                # Process all tool calls
                for tool_call in message.tool_calls:
                    if tool_call.function.name == "get_lunar_str":
                        # Parse arguments
                        import json
                        args = json.loads(tool_call.function.arguments)
                        # Call function
                        result = get_lunar_str(**args)
                        # Add result to message history
                        messages.append({
                            "role": "assistant",
                            "content": None,
                            "tool_calls": [tool_call]
                        })
                        messages.append({
                            "role": "tool",
                            "content": result,
                            "tool_call_id": tool_call.id
                        })



