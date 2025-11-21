from typing import Optional, List

from pydantic import BaseModel

from models import Message


class AnswerBookConfig(BaseModel):
    db_path: str = "./assets/answers_source/book_answer_db.json"

class AnswerBookQuery(BaseModel):
    random_answer: Optional[str] = None
    user_message: str
    history: List[Optional[Message]]=None
    stream: Optional[bool] = False