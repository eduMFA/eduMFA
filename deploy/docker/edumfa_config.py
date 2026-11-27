from ast import literal_eval
from os import getenv
from socket import gethostname
from typing import Any


def get_content_from_file(path: str) -> str:
    """Return the normalized content from a path.

    :param path: The path to read the file from.
    :return: The content of the file stripped of newlines.
    :raises FileNotFoundError: If the file at path can't be found.
    """
    with open(path) as fp:
        return fp.read().strip()


def _getenv(key: str, default: str | None) -> str:
    """
    Get an environment variable and raise an exception if it does not exist and
    no default is given.

    :param key: The environment variable to get.
    :param default: The value to return if the environment variable doesn't
        exist.
    :return: The environment variable's value or the default if given.
    :raises ValueError: If the variable is not set and there is no default
        value.
    """
    value = getenv(key, default)
    if value is None:
        raise ValueError(f"Environment variable '{key}' not set! Can't start...")
    else:
        return value


def get_var(key: str, default: str | None = None) -> str:
    """
    Decide whether to get the variable from the environment or a file,
    depending on if there is a environment variable with a _FILE-suffix
    which overrides the environment variable without it.

    :param key: The environment variable to get.
    :param default: The value to return if the environment variable doesn't
        exist.
    :return: The variable's value or the default if given.
    :raises ValueError: If the variable is not set and there is no default
        value.
    """
    path = getenv(f"{key}_FILE")
    if path:
        return get_content_from_file(path)
    return _getenv(key, default)


def str_to_dict(data: str, option: str) -> dict[str, Any]:
    """
    Parses a string into a dict.

    :param data: The string to convert to a dict.
    :param option: The eduMFA option this is parsing.
    :return: The string parsed as dict.
    :raises ValueError: If the content of the string is not a dict.
    """
    data = literal_eval(data)
    if not isinstance(data, dict):
        raise ValueError(f"{option!r} is not a Python dictionary.")
    return data


def str_to_int(data: str, option: str) -> int:
    """
    Parses a string into a non-negative int.

    :param data: The string to convert to a non-negative int.
    :param option: The eduMFA option this is parsing.
    :return: The string parsed as integer.
    :raises ValueError: If the content of the string is not an integer or
        negative.
    """
    try:
        value = int(data)
    except ValueError:
        raise ValueError(f"{option!r} is not an integer.")
    if value < 0:
        raise ValueError(f"{option!r} must be non-negative.")
    return value


def str_to_float(data: str, option: str) -> float:
    """
    Parses a string into a non-negative float.

    :param data: The string to convert to a non-negative float.
    :param option: The eduMFA option this is parsing.
    :return: The string parsed as float.
    :raises ValueError: If the content of the string is not a float or negative.
    """
    try:
        value = float(data)
    except ValueError:
        raise ValueError(f"{option!r} is not a float.")
    if value < 0:
        raise ValueError(f"{option!r} must be non-negative.")
    return value


SQLALCHEMY_DATABASE_URI = f"{get_var('DB_DRIVER')}://{get_var('DB_USER')}:{get_var('DB_PASSWORD')}@{get_var('DB_HOSTNAME')}/{get_var('DB_DATABASE')}"
SUPERUSER_REALM = get_var("SUPERUSER_REALM", "super,administrators").split(",")
SECRET_KEY = get_var("SECRET_KEY")
EDUMFA_PEPPER = get_var("EDUMFA_PEPPER")
EDUMFA_ENCFILE = get_var("EDUMFA_ENCFILE", "/etc/edumfa/enckey")
EDUMFA_AUDIT_KEY_PRIVATE = get_var(
    "EDUMFA_AUDIT_KEY_PRIVATE", "/etc/edumfa/private.pem"
)
EDUMFA_AUDIT_KEY_PUBLIC = get_var("EDUMFA_AUDIT_KEY_PUBLIC", "/etc/edumfa/public.pem")
EDUMFA_LOGCONFIG = get_var("EDUMFA_LOGCONFIG", "/opt/edumfa/logging.yml")
EDUMFA_UI_DEACTIVATED = get_var("EDUMFA_UI_DEACTIVATED", "False").lower() == "true"
EDUMFA_AUDIT_SQL_TRUNCATE = True
EDUMFA_NODE = gethostname()
if sqlalchemy_options := get_var("SQLALCHEMY_ENGINE_OPTIONS", ""):
    SQLALCHEMY_ENGINE_OPTIONS = str_to_dict(
        sqlalchemy_options, "SQLALCHEMY_ENGINE_OPTIONS"
    )
if sqlalchemy_options_audit := get_var("EDUMFA_AUDIT_SQL_OPTIONS", ""):
    EDUMFA_AUDIT_SQL_OPTIONS = str_to_dict(
        sqlalchemy_options_audit, "EDUMFA_AUDIT_SQL_OPTIONS"
    )
loop_timeout = get_var("EDUMFA_LDAP_POOLING_LOOP_TIMEOUT", "10")
EDUMFA_LDAP_POOLING_LOOP_TIMEOUT = str_to_int(
    loop_timeout, "EDUMFA_LDAP_POOLING_LOOP_TIMEOUT"
)
sleeptime = get_var("EDUMFA_LDAP_RESTARTABLE_SLEEPTIME", "2.0")
EDUMFA_LDAP_RESTARTABLE_SLEEPTIME = str_to_float(
    sleeptime, "EDUMFA_LDAP_RESTARTABLE_SLEEPTIME"
)
if edumfa_logo := get_var("EDUMFA_LOGO", ""):
    EDUMFA_LOGO = edumfa_logo
if edumfa_page_title := get_var("EDUMFA_PAGE_TITLE", ""):
    EDUMFA_PAGE_TITLE = edumfa_page_title
if edumfa_css := get_var("EDUMFA_CSS", ""):
    EDUMFA_CSS = edumfa_css
