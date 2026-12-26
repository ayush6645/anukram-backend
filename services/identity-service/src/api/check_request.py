from secrets import compare_digest

from fastapi import HTTPException, Request

from config import settings
from services import accounts

COOKIE = "session"
OPEN_TO_VISITORS = {"/sign-up", "/sign-in"}


def check_request(request: Request) -> None:
    """Every address is closed, except the short list above."""
    if not compare_digest(request.headers.get("x-website-key", "").encode(), settings.website_key.get_secret_value().encode()):
        raise HTTPException(403, "This request did not come from our website.")
    if request.method != "GET" and request.headers.get("origin") != settings.website_url:
        raise HTTPException(403, "This request did not come from our website.")
    if request.scope["path"] in OPEN_TO_VISITORS:
        if not accounts.may_try(visitor_address(request)):
            wait = settings.sign_in_wait_minutes
            raise HTTPException(429, f"Too many tries from your connection. Try again in {wait} minutes.")
        return
    request.state.user = accounts.find_signed_in_user(request.cookies.get(COOKIE, ""))
    if not request.state.user:
        raise HTTPException(401, "Sign in first.")


def visitor_address(request: Request) -> str:
    """Our website sets X-Real-IP itself, and never passes on one from the visitor."""
    return request.headers.get("x-real-ip") or request.client.host
