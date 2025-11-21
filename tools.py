import inspect
import json
import traceback
from datetime import datetime
from typing import List, Dict, Optional, Generator,Any

from openai import OpenAI
import functools
import dotenv

from dao.sharegpt import ShareGPTStorage

from config import get_logger
logger = get_logger()

dotenv.load_dotenv()
storage = ShareGPTStorage()

def save_to_db(conversation_messages: List[Dict[str, Any]],
               system_prompt: Optional[str] = None,
               caller_function: Optional[str] = None,
               tool_call_info: Optional[list]=None) -> int:
    """
    将对话保存到数据库

    Args:
        conversation_messages: 对话消息列表
        system_prompt: 系统提示(可选)
        caller_function: 调用者函数名(可选)

    Returns:
        conversation_id: 保存的对话ID
    """
    # 构建完整的ShareGPT格式数据
    sharegpt_data = {
        "conversations": conversation_messages
    }

    # 添加可选字段
    if system_prompt:
        sharegpt_data["system"] = system_prompt

    # 添加元数据作为工具信息(可选)
    metadata = {
        "caller_function": caller_function,
        "recorded_at": datetime.now().isoformat()
    }
    sharegpt_data["tools"] = json.dumps(tool_call_info)

    # 保存到数据库
    try:
        conversation_id = storage.create_conversation(sharegpt_data)
        logger.info(f"Conversation saved to database with ID: {conversation_id}")
        return conversation_id
    except Exception as e:
        logger.error(f"Failed to save conversation: {str(e)}")
        return -1


def recorder(func):
    """
    装饰器：记录LLM调用并将对话保存为ShareGPT格式到数据库
    包含处理tool calls的逻辑
    """

    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        # 获取调用信息
        caller = inspect.stack()[2]
        caller_function = caller.function
        call_time = datetime.now().isoformat()

        # 提取消息内容
        messages = args[0] if args and isinstance(args[0], list) else kwargs.get('messages', [])
        system_prompt = None
        conversation_messages = []

        # Get tools desc
        tool_call_info = []
        if "tools" in kwargs:
            for i in kwargs["tools"]:
                if "type" in i and i["type"] == "function":
                    tool_call_info.append(i['function'])

        # 提取system prompt(如果存在)和构建对话消息
        for msg in messages:
            if msg.get('role') == 'system':
                system_prompt = msg.get('content', '')
            elif msg.get('role') == 'user':
                conversation_messages.append({
                    "from": "human",
                    "value": msg.get('content', '')
                })
            elif msg.get('role') == 'assistant':
                # 检查消息是否包含tool_calls
                assistant_msg = {"from": "gpt", "value": msg.get('content', '')}
                
                # 如果存在tool_calls，添加到消息中
                if 'tool_calls' in msg:
                    assistant_msg["tool_calls"] = msg.get('tool_calls')
                
                conversation_messages.append(assistant_msg)
            elif msg.get('role') == 'tool':
                # 处理工具响应消息
                conversation_messages.append({
                    "from": "tool",
                    "value": msg.get('content', ''),
                    "tool_call_id": msg.get('tool_call_id', '')
                })

        try:
            # 调用原始函数
            result = func(*args, **kwargs)

            # 处理流式响应
            if kwargs.get('stream', False) or (len(args) > 2 and args[2]):
                def stream_processing():
                    # 对于流式响应，需要收集完整的响应
                    if isinstance(result, Generator):
                        # 收集所有块
                        full_response = ""
                        tool_calls_data = []
                        chunks = []

                        for chunk in result:
                            yield chunk
                            chunks.append(chunk)

                            # 如果是字符串（简单内容），直接添加
                            if isinstance(chunk, str):
                                full_response += chunk
                            else:
                                # 处理可能包含tool_calls的响应块
                                if hasattr(chunk, 'choices') and chunk.choices:
                                    delta = chunk.choices[0].delta

                                    # 处理内容
                                    if hasattr(delta, 'content') and delta.content:
                                        full_response += delta.content

                                    # 处理工具调用
                                    if hasattr(delta, 'tool_calls') and delta.tool_calls:
                                        for tool_call in delta.tool_calls:
                                            # 根据tool_call的structure添加到tool_calls_data
                                            # 这里需要根据实际OpenAI API返回的结构进行调整
                                            if len(tool_calls_data) <= tool_call.index:
                                                tool_calls_data.append({
                                                    "id": tool_call.id,
                                                    "type": tool_call.type,
                                                    "function": {
                                                        "name": tool_call.function.name,
                                                        "arguments": tool_call.function.arguments
                                                    }
                                                })
                                            else:
                                                # 追加参数等信息
                                                if tool_call.function.arguments:
                                                    tool_calls_data[tool_call.index]["function"]["arguments"] += tool_call.function.arguments

                        # 添加AI响应到对话
                        assistant_response = {
                            "from": "gpt",
                            "value": full_response
                        }

                        # 如果有工具调用，添加到响应中
                        if tool_calls_data:
                            assistant_response["tool_calls"] = tool_calls_data

                        conversation_messages.append(assistant_response)

                        # 保存到数据库
                        save_to_db(conversation_messages, system_prompt, caller_function, tool_call_info)

                        # # 重新生成一个生成器返回原始的块
                        # def regenerate_chunks():
                        #     for chunk in chunks:
                        #         yield chunk
                        #
                        # return regenerate_chunks()
                return stream_processing()
            else:
                # 处理非流式响应
                if hasattr(result, 'choices') and result.choices:
                    choice = result.choices[0]
                    message = choice.message
                    response_content = message.content

                    # 添加AI响应到对话
                    assistant_response = {
                        "from": "gpt",
                        "value": response_content
                    }
                    
                    # 检查并添加工具调用信息
                    if hasattr(message, 'tool_calls') and message.tool_calls:
                        assistant_response["tool_calls"] = [
                            {
                                "id": tc.id,
                                "type": tc.type,
                                "function": {
                                    "name": tc.function.name,
                                    "arguments": tc.function.arguments
                                }
                            } for tc in message.tool_calls
                        ]
                    
                    conversation_messages.append(assistant_response)

                    # 保存到数据库
                    save_to_db(conversation_messages, system_prompt, caller_function, tool_call_info)

            return result

        except Exception as e:
            # 记录错误但不打断原始功能
            print(f"Error recording conversation: {str(e)}")
            traceback.print_exc()
            return func(*args, **kwargs)

    return wrapper


@recorder
def call_llm(messages: list, client: OpenAI = None, stream=False, **kwargs):
    if client is None:
        client = OpenAI()

    if stream:
        def generate():
            resp = client.chat.completions.create(model='gpt-4o',messages=messages, stream=True, **kwargs)
            for chunk in resp:
                yield chunk
        return generate()
    else:
        resp = client.chat.completions.create(model='gpt-4o', messages=messages, **kwargs)
        return resp
