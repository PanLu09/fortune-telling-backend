from fastapi import APIRouter, HTTPException
from starlette.responses import StreamingResponse

from models import PalmLineQuery
from services import PalmLine

from config import get_logger

logger = get_logger()

router = APIRouter()

svc = PalmLine()

@router.post("/palm-line/query")
async def palm_line_query(request: PalmLineQuery):
    if request.stream:
        resp = svc.query(
            im_base64=request.img,
            user_query=request.user_message,
            history=request.history,
            stream=request.stream,
        )
        return StreamingResponse(resp, media_type="application/json")
    else:
        resp = svc.query(
            im_base64=request.img,
            user_query=request.user_message,
            history=request.history,
        )
        return resp
