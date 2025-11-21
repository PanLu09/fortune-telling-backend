from fastapi import APIRouter, HTTPException
from starlette.responses import StreamingResponse

from models import AnswerBookQuery
from services import AnswerBook

from config import get_logger

logger = get_logger()

router = APIRouter()

svc = AnswerBook()

@router.get("/answer-book/get-answer")
async def get_answer_book():
    try:
        answer = svc.get_random_answer()
        return answer
    except Exception as e:
        logger.error(e)
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/answer-book/query")
async def answer_book_query(request: AnswerBookQuery):
    try:
        if request.random_answer is None:
            # 获取随机答案
            random_answer = svc.get_random_answer()
        else:
            random_answer = request.random_answer

        # 使用答案之书代理处理查询
        if request.stream:
            response = svc.query(request.user_message, random_answer, request.history, stream=request.stream)
            return StreamingResponse(response, media_type="application/json")
        else:
            response = svc.query(request.user_message, random_answer, request.history)
            return {"response": response}
    except Exception as e:
        logger.error(e)
        raise HTTPException(status_code=500, detail=str(e))