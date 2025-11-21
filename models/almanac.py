from typing import List, Optional

from pydantic import BaseModel

from models import Message


class AlmanacQuery(BaseModel):
    user_message: str
    history: List[Optional[Message]]=None
    stream: Optional[bool] = False