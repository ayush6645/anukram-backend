from fastapi import APIRouter, HTTPException, Request, Response

from api.check_request import COOKIE
from config import settings
from schemas.accounts import SignIn, SignUp, User
from services import accounts

router = APIRouter()


@router.post("/sign-up", status_code=204)
def sign_up(new: SignUp, response: Response) -> None:
    try:
        token = accounts.sign_up(new.name, new.email, new.password)
    except accounts.NoPlaceError:
        raise HTTPException(403, "All places are taken right now. You can still try the demo.")
    if not token:
        raise HTTPException(409, "This email already has an account.")
    set_cookie(response, token)


@router.post("/sign-in", status_code=204)
def sign_in(details: SignIn, response: Response) -> None:
    try:
        token = accounts.sign_in(details.email, details.password)
    except accounts.TooManyTriesError:
        wait = settings.sign_in_wait_minutes
        raise HTTPException(429, f"Too many wrong passwords. Try again in {wait} minutes.")
    if not token:
        raise HTTPException(401, "Email or password is wrong. Check both and try again.")
    set_cookie(response, token)


@router.post("/sign-out", status_code=204)
def sign_out(request: Request, response: Response) -> None:
    accounts.sign_out(request.cookies[COOKIE])
    response.delete_cookie(COOKIE, secure=True)


@router.get("/me")
def me(request: Request) -> User:
    """The other services ask this too, to find out who sent a request."""
    return request.state.user


def set_cookie(response: Response, token: str) -> None:
    """JavaScript cannot read this cookie, and other websites cannot use it to change anything."""
    seconds = settings.session_days * 24 * 60 * 60
    response.set_cookie(COOKIE, token, max_age=seconds, httponly=True, secure=True, samesite="lax")
