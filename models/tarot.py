from typing import List, Optional

from pydantic import BaseModel

from models import Message


class TarotQuery(BaseModel):
    text: str
    pms: str
    history: List[Optional[Message]]
    preset: Optional[str] = None
    stream: Optional[bool] = False