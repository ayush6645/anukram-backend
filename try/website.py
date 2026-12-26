"""The website, on one address with the three services, so that the sign-in cookie works."""

from pathlib import Path

from dotenv import dotenv_values
from httpx2 import AsyncClient, HTTPError
from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.requests import Request
from starlette.responses import FileResponse, Response
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles

ROOT = Path(__file__).parent.parent.parent
WEBSITE = ROOT / "anukram-web"
SERVICES = {"identity": "http://127.0.0.1:5301", "learning": "http://127.0.0.1:5302", "ai": "http://127.0.0.1:5303"}
WEBSITE_KEY = dotenv_values(ROOT / "anukram-backend" / "services" / "identity-service" / ".env")["WEBSITE_KEY"]
PASSED_ON = ("cookie", "origin", "content-type")


async def service(request: Request) -> Response:
    """Passes a request on. The service itself checks who sent it."""
    address = SERVICES.get(request.path_params["service"])
    if not address:
        return Response(status_code=404)
    headers = {name: request.headers[name] for name in PASSED_ON if name in request.headers}
    headers["x-website-key"] = WEBSITE_KEY
    headers["x-real-ip"] = request.client.host  # ours, never one that the visitor sent
    # A new client for each request, so that it never remembers a cookie of someone else.
    async with AsyncClient(base_url=address, timeout=600, trust_env=False) as client:
        try:
            answer = await client.request(
                request.method,
                f"/{request.path_params['path']}",
                params=request.query_params,
                headers=headers,
                content=await request.body(),
            )
        except HTTPError:
            return Response('{"detail": "This service is not running."}', 503, media_type="application/json")
    kept = {name: answer.headers[name] for name in ("content-type", "set-cookie") if name in answer.headers}
    return Response(answer.content, answer.status_code, kept)


class Website(StaticFiles):
    """The browser asks each time whether a file has changed, so that you always see the newest page."""

    async def get_response(self, path: str, scope: dict) -> Response:
        try:
            response = await super().get_response(path, scope)
        except HTTPException as error:
            if error.status_code != 404:
                raise
            response = FileResponse(WEBSITE / "not-found.html", 404)
        response.headers["Cache-Control"] = "no-cache"
        return response


app = Starlette(
    routes=[
        Route("/api/{service}/{path:path}", service, methods=["GET", "POST", "PUT", "PATCH", "DELETE"]),
        Mount("/design", StaticFiles(directory=ROOT / "design-screens", html=True, check_dir=False)),
        Mount("/", Website(directory=WEBSITE, html=True)),
    ]
)
