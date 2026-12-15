"""Memória de sessão do app: conectividade e estado da sincronização.

Telas registram ouvintes para serem avisadas quando os dados mudam
(alteração local ou sincronização) e repintarem sem recarregar.
"""

import threading

_lock = threading.Lock()

_state = {
    "online": True,  # última conectividade conhecida (worker atualiza)
    "pending": 0,  # alterações locais ainda não enviadas
    "last_sync_at": None,  # epoch da última sincronização concluída
}
_listeners = []


def snapshot() -> dict:
    with _lock:
        return dict(_state)


def set_status(online=None, pending=None, last_sync_at=None):
    with _lock:
        if online is not None:
            _state["online"] = online
        if pending is not None:
            _state["pending"] = pending
        if last_sync_at is not None:
            _state["last_sync_at"] = last_sync_at


def subscribe(callback):
    """Registra callback; devolve função para cancelar o registro."""
    with _lock:
        _listeners.append(callback)

    def _cancel():
        with _lock:
            if callback in _listeners:
                _listeners.remove(callback)

    return _cancel


def notify(kind: str = "data"):
    """Avisa as telas (da thread que chama; cada tela reagenda para o loop)."""
    with _lock:
        alvo = list(_listeners)
    for callback in alvo:
        try:
            callback(kind)
        except Exception as err:
            # Um ouvinte quebrado não pode derrubar o aviso aos demais, mas
            # é falha inesperada: fica no Diagnóstico para o suporte.
            from services import diagnostico

            diagnostico.erro(err, "avisar as telas")


def reset():
    with _lock:
        _state.update(online=True, pending=0, last_sync_at=None)
        _listeners.clear()
