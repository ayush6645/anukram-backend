import pytest

from database import pool


def test_after_sign_up_the_user_is_signed_in(browser, asha):
    assert browser.post("/sign-up", json=asha).status_code == 204

    me = browser.get("/me").json()
    assert set(me) == {"user_id", "name", "email"}
    assert (me["name"], me["email"]) == (asha["name"], asha["email"])


def test_an_email_can_have_only_one_account(browser, asha):
    browser.post("/sign-up", json=asha)

    answer = browser.post("/sign-up", json=asha | {"email": asha["email"].lower()})

    assert (answer.status_code, answer.json()["detail"]) == (409, "This email already has an account.")


@pytest.mark.parametrize("wrong", [{"password": "9 letters"}, {"email": "no-email"}, {"name": "  "}])
def test_sign_up_refuses_wrong_details(browser, asha, wrong):
    assert browser.post("/sign-up", json=asha | wrong).status_code == 422


def test_sign_in_ignores_capital_letters_in_the_email(browser, asha):
    browser.post("/sign-up", json=asha)
    browser.cookies.clear()

    assert browser.post("/sign-in", json=asha | {"email": asha["email"].upper()}).status_code == 204
    assert browser.get("/me").status_code == 200


@pytest.mark.parametrize("wrong", ["password", "email"])
def test_wrong_password_and_unknown_email_get_the_same_answer(browser, asha, wrong):
    browser.post("/sign-up", json=asha)
    browser.cookies.clear()

    answer = browser.post("/sign-in", json=asha | {wrong: "x" + asha[wrong]})

    assert answer.status_code == 401
    assert answer.json()["detail"] == "Email or password is wrong. Check both and try again."
    assert browser.get("/me").status_code == 401


def test_a_copied_cookie_stops_working_after_sign_out(browser, asha):
    browser.post("/sign-up", json=asha)
    copied = browser.cookies["session"]

    assert browser.post("/sign-out").status_code == 204
    assert "session" not in browser.cookies

    browser.cookies.set("session", copied)
    assert browser.get("/me").status_code == 401


def test_the_cookie_is_protected_in_the_browser(browser, asha):
    cookie = browser.post("/sign-up", json=asha).headers["set-cookie"]

    assert all(rule in cookie for rule in ("HttpOnly", "Secure", "SameSite=lax"))


def test_the_database_keeps_no_password_and_no_cookie(browser, asha):
    browser.post("/sign-up", json=asha)

    with pool.connection() as db:
        saved = db.execute(
            "select password_hash, token_hash from identity.users u join identity.sessions s on s.user_id = u.id"
            " where email = %s",
            (asha["email"],),
        ).fetchone()

    assert asha["password"] not in saved["password_hash"]
    assert browser.cookies["session"] not in saved["token_hash"]
