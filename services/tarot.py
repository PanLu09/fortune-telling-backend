import json
from typing import Optional

from openai import OpenAI

from config import get_logger
from tools import call_llm

logger = get_logger()

PROMPT = {
    "default": "现在你是塔罗牌大师",
}

# 塔罗牌映射
TAROT_CARDS = {
    "0": "愚者", "1": "魔术师", "2": "女祭司", "3": "皇后", "4": "皇帝",
    "5": "教皇", "6": "恋人", "7": "战车", "8": "力量", "9": "隐士",
    "10": "命运之轮", "11": "正义", "12": "倒吊人", "13": "死神",
    "14": "节制", "15": "恶魔", "16": "塔", "17": "星星", "18": "月亮",
    "19": "太阳", "20": "审判", "21": "世界"
}

class Tarot:
    def __init__(self, cfg=None) -> None:
        # self.client = OpenAI()
        pass

    def query(self, text: str, pms: str, history: Optional[list] = None, preset=None, stream=False):
        if preset:
            if preset in PROMPT:
                role_prompt = PROMPT[preset]
            else:
                role_prompt = PROMPT["default"]
        else:
            role_prompt = PROMPT["default"]

        if history:
            messages = [
                {"role": "user", "content": text}
            ]
            for msg in history[1:]:
                messages.append({"role": msg.role, "content": msg.content})
        else:
            messages = [
                {
                    "role": "system",
                    "content": f"{role_prompt}，根据我所选的牌去根据问题去解析，使用的是22张大阿尔克那牌，{TAROT_CARDS}，下面我将以数组的形式给你卡牌，其中isReversed代表是否为逆位，no为从 0 到 21 对应的22张大阿尔克那牌，你在解析的时候，需要把0-21用22张大阿尔克那牌对应的名称回答，你只需要解释卡牌的含义及解析，最后结尾用百分比表示问题的概率，不用回答多余的话"
                },
                {
                    "role": "user",
                    "content": f"卡牌数组是：{pms}，问题是：'{text}？'，请帮我解析"
                }
            ]
        try:
            if stream:
                def generate_stream():
                    resp = call_llm(messages, stream=True)
                    for i in resp:
                        yield json.dumps({"response": i.choices[0].delta.content})
                return generate_stream()
            else:
                resp = call_llm(messages=messages)
                return resp.choices[0].message.content

        except Exception as e:
            logger.error(e)