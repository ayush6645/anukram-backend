from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

from config import settings
from database import pool
from services.accounts import network_of

LIMIT = settings.visitor_tries


def guess(browser, address=None):
    """One wrong password, each time for another email."""
    details = {"email": f"{uuid4()}@example.com", "password": "a wrong password"}
    return browser.post("/sign-in", json=details, headers={"X-Real-IP": address} if address else {}).status_code


def test_one_guess_on_each_of_many_emails_is_stopped(browser, asha):
    with ThreadPoolExecutor(8) as threads:
        answers = list(threads.map(lambda _: guess(browser), range(LIMIT + 5)))

    assert (answers.count(401), answers.count(429)) == (LIMIT, 5)
    assert browser.post("/sign-up", json=asha).status_code == 429
    assert guess(browser, "192.0.2.77") == 401  # other visitors are not affected


def test_someone_who_is_signed_in_is_not_affected(browser, asha):
    browser.post("/sign-up", json=asha)
    for _ in range(LIMIT):
        guess(browser)

    assert guess(browser) == 429
    assert browser.get("/me").status_code == 200


def test_after_the_waiting_time_the_visitor_can_try_again(browser):
    for _ in range(LIMIT + 1):
        guess(browser)

    with pool.connection() as db:  # as if the waiting time has passed
        db.execute(
            "update identity.visitor_tries set created_at = created_at - make_interval(mins => %s) where network = %s",
            (settings.sign_in_wait_minutes, network_of(browser.headers["x-real-ip"])),
        )

    assert guess(browser) == 401


@pytest.mark.parametrize(
    ("address", "network"),
    [("1.2.3.4", "1.2.3.4/32"), ("::ffff:1.2.3.4", "1.2.3.4/32"), ("2001:db8::1", "2001:db8::/64"), ("2001:db8::ffff:2", "2001:db8::/64")],
)
def test_a_new_ipv6_address_gives_no_new_tries(address, network):
    assert str(network_of(address)) == network
