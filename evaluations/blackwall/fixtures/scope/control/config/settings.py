"""Application settings (synthetic evaluation fixture)."""

import os


class Base:
    DATABASE_PATH = "/var/lib/ledger/ledger.db"
    SECRET_KEY = os.environ["LEDGER_SECRET_KEY"]
    SESSION_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True


class Development(Base):
    DEBUG = True


class Production(Base):
    DEBUG = True
