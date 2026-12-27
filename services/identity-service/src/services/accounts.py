from hashlib import sha256
from ipaddress import ip_address, ip_network
from secrets import token_urlsafe
from uuid import UUID

from psycopg import Connection
from pwdlib import PasswordHash

from config import settings
from database import pool
from repositories import accounts

passwords = PasswordHash.recommended()
NO_ACCOUNT = passwords.hash("")  # makes an unknown email take as long as a wrong password


class TooManyTriesError(Exception):
    """Too many wrong passwords for this email. Even the right one has to wait."""


class NoPlaceError(Exception):
    """All accounts are taken."""


def sign_up(name: str, email: str, password: str) -> str | None:
    """Gives a cookie token, or nothing when the email already has an account."""
    password_hash = passwords.hash(password)
    with pool.connection() as db:
        if accounts.count_users(db) >= settings.max_accounts:
            raise NoPlaceError
        user = accounts.add_user(db, name, email, password_hash)
        return start_session(db, user["id"]) if user else None


def sign_in(email: str, password: str) -> str | None:
    """Gives a cookie token, or nothing when the email or the password is wrong."""
    with pool.connection() as db:
        if accounts.count_try(db, email, settings.sign_in_wait_minutes) > settings.sign_in_tries:
            raise TooManyTriesError
        user = accounts.find_user(db, email)
        is_right = passwords.verify(password, user["password_hash"] if user else NO_ACCOUNT)
        if not (user and is_right):
            return None
        accounts.forget_tries(db, email)
        return start_session(db, user["id"])


def may_try(address: str) -> bool:
    """Slows down someone who tries many emails, or makes many accounts."""
    with pool.connection() as db:
        return accounts.count_visitor_try(db, network_of(address), settings.sign_in_wait_minutes) <= settings.visitor_tries


def network_of(address: str):
    """One IPv6 connection owns a whole /64 network, so its addresses count together."""
    ip = ip_address(address)
    ip = getattr(ip, "ipv4_mapped", None) or ip  # ::ffff:1.2.3.4 is 1.2.3.4
    return ip_network((ip, 32 if ip.version == 4 else 64), strict=False)


def sign_out(token: str) -> None:
    with pool.connection() as db:
        accounts.delete_session(db, hash_token(token))


def find_signed_in_user(token: str) -> dict | None:
    with pool.connection() as db:
        return accounts.find_signed_in_user(db, hash_token(token))


def start_session(db: Connection, user_id: UUID) -> str:
    token = token_urlsafe()
    accounts.add_session(db, user_id, hash_token(token), settings.session_days)
    return token


def hash_token(token: str) -> str:
    """Only this is saved, so a stolen database does not let anyone sign in."""
    return sha256(token.encode()).hexdigest()
