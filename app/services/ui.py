"""Entrega mutações de controles ao loop da página, nunca à thread de rede."""
import asyncio
from functools import wraps
from services import session_scope


def install(page):
    page._appfly_ui_loop = asyncio.get_running_loop()


def post(page, callback, *args, active=None):
    token = session_scope.snapshot()

    def invoke():
        if session_scope.valid(token) and (active is None or active()):
            return callback(*args)

    loop = getattr(page, "_appfly_ui_loop", None)
    if loop is None:  # páginas simuladas dos testes de construção
        return invoke()
    return loop.call_soon_threadsafe(invoke)


def on_page(page, active=None):
    def decorate(callback):
        @wraps(callback)
        def run(*args, **kwargs):
            loop = getattr(page, "_appfly_ui_loop", None)
            try:
                local = asyncio.get_running_loop()
            except RuntimeError:
                local = None
            if loop is None or local is loop:
                if active is None or active():
                    return callback(*args, **kwargs)
                return None
            return post(page, lambda: callback(*args, **kwargs), active=active)
        return run
    return decorate


async def fetch(active, callback, *args, **kwargs):
    """HTTP em executor; resultado de tela/conta antiga não volta à interface."""
    token = session_scope.snapshot()
    if not active():
        raise asyncio.CancelledError
    try:
        result = await asyncio.to_thread(session_scope.bind_task(callback), *args, **kwargs)
    except Exception:
        if not active() or not session_scope.valid(token):
            raise asyncio.CancelledError
        raise
    if not active() or not session_scope.valid(token):
        raise asyncio.CancelledError
    return result


def run_async(page, callback, active):
    token = session_scope.snapshot()

    async def job():
        if session_scope.valid(token) and active():
            with session_scope.scope(token):
                await callback()

    return page.run_task(job)
