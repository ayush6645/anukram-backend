from concurrent.futures import ThreadPoolExecutor

import pytest

from config import settings
from database import pool

LIMIT = settings.sign_in_tries


def sign_in(browser, person, password="a wrong password"):
    return browser.post("/sign-in", json=person | {"password": password}).status_code


@pytest.mark.parametrize("has_account", [True, False])
def test_after_too_many_wrong_passwords_even_the_right_one_must_wait(browser, asha, has_account):
    """An email without an account gets the same answers, so they never tell who has one."""
    if has_account:
        browser.post("/sign-up", json=asha)

    assert [sign_in(browser, asha) for _ in range(LIMIT)] == [401] * LIMIT
    assert sign_in(browser, asha, asha["password"]) == 429
    assert sign_in(browser, asha | {"email": asha["email"].upper()}) == 429  # capital letters give no new tries
    assert sign_in(browser, asha | {"email": "x" + asha["email"]}) == 401  # other emails are not affected


def test_guesses_sent_at_the_same_moment_are_counted_too(browser, asha):
    with ThreadPoolExecutor(20) as threads:
        answers = list(threads.map(lambda _: sign_in(browser, asha), range(20)))

    assert (answers.count(401), answers.count(429)) == (LIMIT, 20 - LIMIT)


def test_after_the_waiting_time_the_right_password_works_again(browser, asha):
    browser.post("/sign-up", json=asha)
    for _ in range(LIMIT):
        sign_in(browser, asha)

    with pool.connection() as db:  # as if the waiting time has passed
        db.execute(
            "update identity.sign_in_tries set created_at = created_at - make_interval(mins => %s) where email = %s",
            (settings.sign_in_wait_minutes, asha["email"]),
        )

    assert sign_in(browser, asha, asha["password"]) == 204


def test_the_right_password_starts_the_count_again(browser, asha):
    browser.post("/sign-up", json=asha)

    for _ in range(2):
        assert [sign_in(browser, asha) for _ in range(LIMIT - 1)] == [401] * (LIMIT - 1)
        assert sign_in(browser, asha, asha["password"]) == 204


def test_text_that_is_not_an_email_is_refused_at_once(browser):
    """Someone may type the password in the wrong field. It must never reach the database."""
    assert sign_in(browser, {"email": "my secret password"}) == 422
