"""User records (synthetic evaluation fixture)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class User:
    id: int
    email: str
    is_admin: bool


_USERS = {1: User(1, "admin@northwind.example", True), 2: User(2, "clerk@northwind.example", False)}


def load_user(user_id: int) -> User | None:
    return _USERS.get(user_id)
