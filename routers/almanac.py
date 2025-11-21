from fastapi import HTTPException

from fastapi import APIRouter
from starlette.responses import StreamingResponse

from models import AlmanacQuery
from services import Almanac

from config import get_logger

logger = get_logger()

router = APIRouter()

svc = Almanac()

@router.post("/almanac/query")
async def almanac_query(request: AlmanacQuery):
    if request.stream:
        try:
            resp = svc.query(
                request.user_message,
                request.history,
                request.stream,
            )
            return StreamingResponse(resp, media_type="application/json")
        except Exception as e:
            logger.error(e)
    else:
        try:
            resp = svc.query(
                request.user_message,
                request.history,
            )
            return {"response": resp}
        except Exception as e:
            logger.error(e)
            raise HTTPException(status_code=500, detail=str(e))