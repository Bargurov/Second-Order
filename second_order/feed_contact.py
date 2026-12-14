"""The operator's contact for feed requests: one reader, used by every place that sends a feed request.

The contact (SECOND_ORDER_FEED_CONTACT) goes only in the User-Agent of an explicit refresh. It is read from the
process environment first and, on Windows, from the current user's saved environment as a fallback, so a server
started before the value was saved still finds it. This module never fetches, never logs, prints or returns the
value anywhere but to its caller, and tests pass readers in instead of touching the real environment or registry."""

import os
import sys
from typing import Callable, Mapping

CONTACT_ENV = "SECOND_ORDER_FEED_CONTACT"


def _query(name: str) -> tuple[object, int] | None:
    """The one call into the registry: the value and its registry type, or None when it cannot be read."""
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as key:
            return winreg.QueryValueEx(key, name)
    except (OSError, ImportError):
        return None


def windows_user_value(name: str) -> str | None:
    """The value of ``name`` under the current user's ``Environment`` key; None off Windows, when absent, or when
    it is not text (REG_SZ and REG_EXPAND_SZ are taken as they are, without expansion)."""
    if sys.platform != "win32":
        return None
    found = _query(name)
    if found is None:
        return None
    value, kind = found
    if isinstance(value, str) and kind in (1, 2):  # winreg.REG_SZ, winreg.REG_EXPAND_SZ
        return value
    return None


def operator_contact(environ: Mapping[str, str] = os.environ,
                     user_value: Callable[[str], str | None] = windows_user_value) -> tuple[str | None, str | None]:
    """``(contact, origin)``: the process value ("process"), else the Windows user's ("windows_user"), else
    ``(None, None)``. Values are stripped; an empty one is absent."""
    value = (environ.get(CONTACT_ENV) or "").strip()
    if value:
        return value, "process"
    value = (user_value(CONTACT_ENV) or "").strip()
    if value:
        return value, "windows_user"
    return None, None
