import datetime
import random

from tools import call_llm

PROMPT = {
    "system": f"""现在是{datetime.datetime.now().strftime("%Y-%m-%d")}，你是一位神秘的"答案之书"解析师。
        
你的工作是根据用户的问题和从"答案之书"中随机抽取的一条简短回答，结合两者进行深度解读。每个答案都包含中英文，暗含命运的启示。

请遵循以下解读格式：

**神秘答案**: [这里展示从答案之书中抽取的回答]

**解读概要**:
- 简明扼要地解释答案对用户问题的启示
- 提供这个答案暗示的关键方向或建议

**详细解析**:
1. 答案的象征意义
2. 答案如何与用户当前处境相关
3. 答案所指引的可能行动方向
4. 潜在的警示或需要注意的方面

**实践建议**:
- 3-5条具体可行的建议，帮助用户将答案运用到实际情况中

用智慧且富有哲理的语言解读答案，让用户从中获得启发。既要显得神秘深奥，又要务实有用。

当用户进行追问时，请基于之前的解读结果，结合用户的具体问题，提供更深入的分析和建议。""",

    "follow_up": """
请基于之前的"答案之书"解读，回答用户的具体问题。回答时请：
1. 直接针对用户的问题
2. 结合之前解读的神秘答案及其含义
3. 提供具体的建议和指导
4. 保持神秘性和实用性
""",

    "first_query": """
请根据以上用户问题和"答案之书"的神秘回答，按照你的解读格式进行分析。特别注意：
1. 答案的象征意义和隐喻
2. 答案与用户问题的关联性
3. 答案所暗示的行动方向和建议
4. 答案的整体启示
"""
}
import os
import json
from config import get_logger, load_config
logger = get_logger()


class AnswerBook:
    def __init__(self, cfg=load_config()):
        self.cfg = cfg
        self.book_answers = self._load_book_answers()
        self.system_prompt = PROMPT['system']


    def _load_book_answers(self):
        """Load the book answers from JSON file using the config path"""
        try:
            # Get the path from configuration
            cfg = load_config()
            json_path = cfg.answer_book.db_path
            
            with open(json_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            logger.error(f"Error loading book answers database from {json_path}: {e}")
            # Return a minimal set if file is not found
            return [
                {"id": 1, "en": "YOU WILL NOT BE DISAPPOINTED", "zh": "你不会失望的"},
                {"id": 2, "en": "SHOW YOUR APPRECIATION", "zh": "展示你的感激之情"},
                {"id": 3, "en": "YOUR ACTIONS WILL IMPROVE THINGS", "zh": "你的行动将改善事物"}
            ]

    def get_random_answer(self):
        """Get a random answer from the book"""
        return random.choice(self.book_answers)

    def query(self, user_question, random_answer, history=None, stream=False):
        """
        Process the user question with the random answer

        Args:
            user_question: The user's question as a string
            random_answer: The randomly selected answer from the book
            history: Optional chat history as a list of message dictionaries

        Returns:
            String response from the AI assistant
        """
        total_query = ""
        
        # Format the random answer if it's a dictionary
        if type(random_answer) is not str:
            formatted_answer = f"{random_answer['zh']} ({random_answer['en']})"
        else:
            formatted_answer = random_answer
            
        # Handle first-time query vs follow-up
        if history is None or len(history) <= 1:
            # First-time query with a new answer
            total_query = f"""用户问题: {user_question}

答案之书的回答: {formatted_answer}

{PROMPT["first_query"]}"""
        else:
            # Follow-up question
            total_query = f"""用户追问: {user_question}

{PROMPT["follow_up"]}"""
            
        # Prepare the message structure
        if history:
            messages = [
                {"role": "system", "content": PROMPT["system"]}
            ]
            # Skip the old system message if present
            for msg in history[1:]:
                messages.append({"role": msg.role, "content": msg.content})
        else:
            messages = [{"role": "system", "content": PROMPT["system"]}]

        # Add the current query
        messages.append({"role": "user", "content": total_query})
        
        # Process with LLM
        if stream:
            def generate_stream():
                resp = call_llm(messages, stream=True)
                for i in resp:
                    yield json.dumps({"response": i.choices[0].delta.content})
            return generate_stream()
        else:
            response = call_llm(messages)
            return response.choices[0].message.content