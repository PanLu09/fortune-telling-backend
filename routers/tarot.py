from fastapi import APIRouter, HTTPException
from starlette.responses import StreamingResponse

from models import TarotQuery
from services import Tarot

from config import get_logger

logger = get_logger()

router = APIRouter()

svc = Tarot()

@router.post("/tarot/query")
async def tarot_query(request: TarotQuery):
    if request.stream:
        resp = svc.query(
            text=request.text,
            pms=request.pms,
            history=request.history,
            preset=request.preset,
            stream=request.stream,
        )
        return StreamingResponse(resp, media_type="application/json")
    else:
        resp = svc.query(
            text=request.text,
            pms=request.pms,
            history=request.history,
            preset=request.preset,
        )
        return {"response": resp}