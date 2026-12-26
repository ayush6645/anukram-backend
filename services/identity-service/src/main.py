from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI

from api import accounts
from api.check_request import check_request
from database import pool


@asynccontextmanager
async def lifespan(app: FastAPI):
    with pool:
        yield


# check_request runs before every address. The automatic docs pages would skip it, so they are off.
app = FastAPI(title="identity-service", lifespan=lifespan, dependencies=[Depends(check_request)], openapi_url=None)
app.include_router(accounts.router)
