from typing import Optional, List

from openai import BaseModel

from models import Message


class PalmLineConfig(BaseModel):
    model_path: str = "./assets/palm-line.pt"

class PalmLineQuery(BaseModel):
    img: Optional[str]=None  # base64 encoded image
    user_message: Optional[str] = None
    history: List[Optional[Message]]=None
    stream: Optional[bool] = False