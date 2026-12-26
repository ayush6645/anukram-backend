from secrets import compare_digest

from fastapi import HTTPException, Request
from httpx2 import HTTPError

from config import settings
from services.identity import find_signed_in_user


def check_request(request: Request) -> None:
    """Every address is closed. identity-service says who is signed in."""
    if not compare_digest(request.headers.get("x-website-key", "").encode(), settings.website_key.get_secret_value().encode()):
        raise HTTPException(403, "This request did not come from our website.")
    if request.method != "GET" and request.headers.get("origin") != settings.website_url:
        raise HTTPException(403, "This request did not come from our website.")
    try:
        request.state.user_id = find_signed_in_user(request.headers.get("cookie", ""))
    except HTTPError:
        raise HTTPException(503, "We cannot check your sign-in right now. Try again in a moment.")
    if not request.state.user_id:
        raise HTTPException(401, "Sign in first.")
