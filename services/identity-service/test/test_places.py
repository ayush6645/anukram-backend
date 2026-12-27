from concurrent.futures import ThreadPoolExecutor

import pytest

from config import settings
from database import pool


@pytest.fixture
def one_place_left(monkeypatch):
    with pool.connection() as db:
        users = db.execute("select count(*) from identity.users").fetchone()["count"]
    monkeypatch.setattr(settings, "max_accounts", users + 1)


def test_of_many_sign_ups_at_once_only_one_gets_the_last_place(browser, asha, one_place_left):
    everyone = [asha | {"email": f"{number}.{asha['email']}"} for number in range(6)]

    try:
        with ThreadPoolExecutor(6) as threads:
            answers = list(threads.map(lambda details: browser.post("/sign-up", json=details).status_code, everyone))
    finally:
        with pool.connection() as db:
            db.execute("delete from identity.users where email like %s", ("%" + asha["email"],))

    assert sorted(answers) == [204, 403, 403, 403, 403, 403]


def test_when_all_places_are_taken_old_users_still_get_in(browser, asha, one_place_left):
    browser.post("/sign-up", json=asha)

    assert browser.post("/sign-in", json=asha).status_code == 204
