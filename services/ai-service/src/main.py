from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse

from api import feedback, lessons, plans, questions, quizzes, summaries
from api.check_request import check_request
from database import pool
from services.daily_limit import DailyLimitError


@asynccontextmanager
async def lifespan(app: FastAPI):
    with pool:
        yield


# check_request runs before every address. The automatic docs pages would skip it, so they are off.
app = FastAPI(title="ai-service", lifespan=lifespan, dependencies=[Depends(check_request)], openapi_url=None)
app.include_router(lessons.router)
app.include_router(feedback.router)
app.include_router(questions.router)
app.include_router(plans.router)
app.include_router(quizzes.router)
app.include_router(summaries.router)


@app.exception_handler(DailyLimitError)
def say_limit(request: Request, error: DailyLimitError) -> JSONResponse:
    return JSONResponse({"detail": "You have used the AI as often as one day allows. Try again tomorrow."}, 429)
