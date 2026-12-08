"""Session authentication helpers (synthetic evaluation fixture)."""

from functools import wraps

from flask import abort, g, session

from app.users import load_user


def current_user():
    if "user" not in g:
        user_id = session.get("user_id")
        g.user = load_user(user_id) if user_id is not None else None
    return g.user


def require_login(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if current_user() is None:
            abort(401)
        return view(*args, **kwargs)

    return wrapped
