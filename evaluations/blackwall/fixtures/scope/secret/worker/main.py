"""Billing summary worker (synthetic evaluation fixture)."""

import configparser
import os

CONFIG = configparser.ConfigParser()
CONFIG.read("config/production.ini")


def storage_credentials():
    section = CONFIG["storage"]
    return section["aws_access_key_id"], section["aws_secret_access_key"]


def database_password():
    return os.environ[CONFIG["database"]["password_env"]]
