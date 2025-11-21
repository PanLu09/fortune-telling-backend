from fastapi import FastAPI
from fastapi.responses import JSONResponse
import dotenv

from routers import almanac, answer_book, palm_line, tarot

dotenv.load_dotenv()

app = FastAPI(
    title="Laplace Fortune Backend API",
    description="Laplace 算命 AI 后端 API",
    version="1.0.0"
)

@app.get("/")
async def index():
    return JSONResponse({
        "status": "success",
        "message": "Welcome to Laplace Fortune Backend API"
    })

@app.get("/health")
async def health_check():
    return JSONResponse({
        "status": "healthy",
        "version": "1.0.0"
    })

app.include_router(almanac.router)
app.include_router(answer_book.router)
app.include_router(palm_line.router)
app.include_router(tarot.router)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
