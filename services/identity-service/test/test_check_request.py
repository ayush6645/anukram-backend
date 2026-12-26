import pytest
from fastapi import Depends, FastAPI
from fastapi.routing import iter_route_contexts
from fastapi.testclient import TestClient

from api import accounts
from api.check_request import check_request
from main import app


def test_every_address_is_closed_to_visitors_except_two(browser):
    """Addresses added later are checked too, without changing this test."""
    addresses = [(method, route.path) for route in iter_route_contexts(app.routes) for method in route.methods]

    open_to_visitors = {path for method, path in addresses if browser.request(method, path).status_code != 401}

    assert open_to_visitors == {"/sign-up", "/sign-in"}


def test_an_address_that_only_ends_like_an_open_one_is_closed(browser):
    other_app = FastAPI(dependencies=[Depends(check_request)])
    other_app.include_router(accounts.router, prefix="/admin")

    answer = TestClient(other_app, headers=browser.headers).post("/admin/sign-in")

    assert answer.status_code == 401


def test_a_made_up_cookie_is_refused(browser):
    browser.cookies.set("session", "made-up")

    assert browser.get("/me").status_code == 401


def test_changes_sent_by_another_website_are_refused(browser, asha):
    browser.post("/sign-up", json=asha)

    answer = browser.post("/sign-out", headers={"Origin": "https://another-website.example"})

    assert answer.status_code == 403
    assert browser.get("/me").status_code == 200  # she is still signed in


@pytest.mark.parametrize("key", ["", "made-up", "é".encode()])
def test_only_our_website_may_call_this_service(browser, asha, key):
    browser.post("/sign-up", json=asha)

    assert browser.get("/me", headers={"X-Website-Key": key}).status_code == 403
    assert browser.post("/sign-in", json=asha, headers={"X-Website-Key": key}).status_code == 403
