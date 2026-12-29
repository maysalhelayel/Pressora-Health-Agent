"""One-use, expiring in-memory destinations for the optional loopback UI."""
from secrets import token_urlsafe
from threading import Lock
from time import monotonic

_lock = Lock()
_pending = {}


def register(callback):
    key = token_urlsafe(32)
    with _lock:
        _pending[key] = (monotonic()+90,callback)
    return key


def take(key):
    with _lock:
        item = _pending.pop(key,None)
    if item and item[0] >= monotonic():
        return item[1]

