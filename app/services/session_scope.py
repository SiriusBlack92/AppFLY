"""Identidade e geração de sessão; tarefas antigas não gravam na conta nova."""
import contextvars
import hashlib
import threading
from contextlib import contextmanager
from functools import wraps

lock = threading.RLock()
_active = (None, 0)
_task = contextvars.ContextVar("appfly_session", default=None)


class SessionChanged(RuntimeError):
    pass


def owner_id(identity):
    if not identity:
        raise ValueError("Identificador da conta ausente")
    return "user:" + hashlib.sha256(str(identity).strip().lower().encode()).hexdigest()


def activate(owner):
    global _active
    with lock:
        if owner != _active[0]:
            _active = (owner, _active[1] + 1)
        return _active


def invalidate():
    global _active
    with lock:
        _active = (None, _active[1] + 1)


def snapshot():
    return _task.get() or _active


def current_owner():
    return snapshot()[0]


def valid(token):
    return token == _active


def check():
    if not valid(snapshot()):
        raise SessionChanged("A sessão mudou; a tarefa anterior foi cancelada.")


@contextmanager
def scope(token=None):
    token = snapshot() if token is None else token
    marker = _task.set(token)
    try:
        check()
        yield token
        check()
    finally:
        _task.reset(marker)


def guarded(fn):
    @wraps(fn)
    def run(*args, **kwargs):
        token = snapshot()
        with lock, scope(token):
            return fn(*args, **kwargs)
    return run


def serialized(fn):
    @wraps(fn)
    def run(*args, **kwargs):
        with lock:
            return fn(*args, **kwargs)
    return run


def bind_task(fn):
    token = snapshot()
    @wraps(fn)
    def run(*args, **kwargs):
        try:
            with scope(token):
                return fn(*args, **kwargs)
        except SessionChanged:
            return None
    return run
