# ============================================================
# services/storage.py — Persistência de sessão no dispositivo
# ============================================================
# Grava a sessão (tokens e dados do usuário), o e-mail lembrado e a
# preferência de bloqueio em arquivos JSON CIFRADOS em repouso
# (services/crypto.py), no diretório de dados do app. A chave AES vive
# no Keystore (Android) ou no DPAPI (Windows).
# A SENHA nunca é guardada: quem já entrou abre o app direto (o app é
# offline-first) e a proteção de abertura é o bloqueio por digital.
import os
import threading

from services import protected_files as _files
from services.data_paths import DATA_DIR

SESSION_FILE = str(DATA_DIR / "session.json")
REMEMBERED_FILE = str(DATA_DIR / "email_lembrete.json")
BLOQUEIO_FILE = str(DATA_DIR / "bloqueio.json")

_lock = threading.RLock()


def _ler(caminho: str) -> dict:
    """Lê um arquivo cifrado. Arquivo ilegível (chave trocada, corrompido)
    conta como vazio: sessão e preferências se refazem com um novo login."""
    try:
        with _lock:
            return _files.read(caminho, {})
    except _files.StorageCorruption as err:
        print(f"[STORAGE] {os.path.basename(caminho)} ilegível: {err}", flush=True)
        return {}


def _apagar(caminho: str):
    try:
        os.remove(caminho)
    except FileNotFoundError:
        pass


class SessionStorage:
    """Gerencia o armazenamento local da sessão e das preferências de entrada."""

    def __init__(self, page=None):
        self._page = page

    # ----------------------------------------------------------
    # Sessão (tokens + dados do usuário)
    # ----------------------------------------------------------
    def save_session(self, user: dict, access: str, refresh: str):
        with _lock:
            _files.write(
                SESSION_FILE,
                {
                    "user": dict(user or {}),
                    "access_token": access or "",
                    "refresh_token": refresh or "",
                },
            )

    def load_session(self) -> dict | None:
        """Sessão salva neste aparelho: {"user", "access", "refresh"} ou None."""
        data = _ler(SESSION_FILE)
        user = data.get("user")
        if not isinstance(user, dict) or not user.get("email") or not data.get("refresh_token"):
            return None
        return {"user": dict(user), "access": data.get("access_token") or "", "refresh": data["refresh_token"]}

    def save_tokens(self, access: str, refresh: str):
        with _lock:
            data = _ler(SESSION_FILE)
            data["access_token"] = access or ""
            data["refresh_token"] = refresh or ""
            _files.write(SESSION_FILE, data)

    def clear_all(self):
        """Apaga a sessão. O e-mail lembrado e o plantel da conta ficam."""
        with _lock:
            _apagar(SESSION_FILE)

    # ----------------------------------------------------------
    # E-mail lembrado (pré-preenche a entrada)
    # ----------------------------------------------------------
    def save_remembered_email(self, email: str):
        with _lock:
            _files.write(REMEMBERED_FILE, {"email": email or ""})

    def load_remembered_email(self) -> str:
        return str(_ler(REMEMBERED_FILE).get("email") or "")

    # ----------------------------------------------------------
    # Bloqueio por digital ao abrir o app
    # ----------------------------------------------------------
    def bloqueio_digital(self) -> bool:
        return _ler(BLOQUEIO_FILE).get("ativo") is True

    def save_bloqueio(self, ativo: bool):
        with _lock:
            _files.write(BLOQUEIO_FILE, {"ativo": bool(ativo)})
