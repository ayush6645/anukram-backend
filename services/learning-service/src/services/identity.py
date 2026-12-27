import os
from uuid import UUID

from httpx2 import Client, Limits, get

from config import settings

ON_GOOGLE = "K_SERVICE" in os.environ  # Google Cloud sets it
PASS = "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/identity"

client = Client(
    base_url=settings.identity_url,
    headers={"X-Website-Key": settings.website_key.get_secret_value()},
    timeout=30,  # it may have to start first
    trust_env=False,  # the cookie never goes through a proxy
    limits=Limits(max_keepalive_connections=0),  # a kept connection may close just when we use it
)


def find_signed_in_user(cookie: str) -> UUID | None:
    """identity-service knows whose cookie this is. Trouble there is an error, never a yes."""
    # Always send the header, even empty. Without it, the client adds the last cookie it received.
    answer = client.get("/me", headers={"Cookie": cookie.encode("latin-1")} | our_pass())
    if answer.status_code == 401:
        return None
    return UUID(answer.raise_for_status().json()["user_id"])


def our_pass() -> dict[str, str]:
    """Google's proof of who we are. Google lets nobody reach identity-service without one."""
    if not ON_GOOGLE:
        return {}
    question = {"audience": settings.identity_url}
    answer = get(PASS, params=question, headers={"Metadata-Flavor": "Google"}, trust_env=False)
    return {"Authorization": f"Bearer {answer.raise_for_status().text}"}
