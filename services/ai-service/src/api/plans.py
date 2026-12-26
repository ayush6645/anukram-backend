import logging

from fastapi import APIRouter, HTTPException, Request
from httpx2 import HTTPError

from schemas.plans import Plan, Wish
from services import plans

router = APIRouter(prefix="/plans")
log = logging.getLogger("uvicorn.error")


@router.post("")
def write(wish: Wish, request: Request) -> Plan:
    """Only writes it. learning-service saves it, after the user has checked it."""
    try:
        plan = plans.write(request.state.user_id, wish)
    except (HTTPError, ValueError) as error:
        log.warning("The AI could not write a plan: %s", error)
        raise HTTPException(503, "The AI cannot write a plan right now. Try again in a minute.")
    if not plan:
        raise HTTPException(422, "We cannot make a plan for this topic. Try other words.")
    return plan
