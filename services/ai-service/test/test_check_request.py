import pytest
from fastapi.routing import iter_route_contexts
from httpx2 import Client, ConnectError, MockTransport, Request, Response

from main import app
from services import identity


@pytest.mark.parametrize("cookie", [{}, {"Cookie": "session=made-up"}, {"Cookie": "session=é".encode()}])
def test_every_address_is_closed_to_visitors(browser, asha, cookie):
    """Addresses added later are checked too, without changing this test."""
    assert asha.post("/plans", json={}).status_code == 422  # signed in; her cookie must not help the next visitor
    addresses = [(method, route.path) for route in iter_route_contexts(app.routes) for method in route.methods]

    answers = {browser.request(method, path, headers=cookie).status_code for method, path in addresses}

    assert answers == {401}


def test_changes_sent_by_another_website_are_refused(asha):
    answer = asha.post("/plans", headers={"Origin": "https://another-website.example"})

    assert answer.status_code == 403


def no_answer(request):
    raise ConnectError("identity-service is not running")


@pytest.mark.parametrize("trouble", [no_answer, lambda request: Response(500)])
def test_when_identity_service_is_in_trouble_nobody_gets_in(asha, monkeypatch, trouble):
    monkeypatch.setattr(identity, "client", Client(base_url="http://identity", transport=MockTransport(trouble)))

    assert asha.post("/plans", json={}).status_code == 503


@pytest.mark.parametrize("key", ["", "made-up", "é".encode()])
def test_only_our_website_may_call_this_service(asha, key):
    assert asha.post("/plans", json={}, headers={"X-Website-Key": key}).status_code == 403


def test_on_google_cloud_we_show_our_pass(asha, monkeypatch):
    """Google lets only our own services reach identity-service."""
    seen = []
    ask = lambda request: seen.append(request.headers.get("authorization")) or Response(401)
    monkeypatch.setattr(identity, "client", Client(base_url="http://identity", transport=MockTransport(ask)))
    monkeypatch.setattr(identity, "ON_GOOGLE", True)
    monkeypatch.setattr(identity, "get", lambda *_, **__: Response(200, text="our-pass", request=Request("GET", "http://google")))

    asha.post("/plans", json={})

    assert seen == ["Bearer our-pass"]
