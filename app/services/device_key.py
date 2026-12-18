"""Chave AES por instalação: Android Keystore (extensão appfly_local_auth) ou Windows DPAPI.

Se a chave some (reinstalação que preservou arquivos, cofre corrompido) os
dados cifrados ficam ilegíveis. Como tudo volta do servidor no próximo
login, a pasta antiga é preservada à parte (nunca apagada) e o app segue
com uma chave nova, em vez de bloquear o criador fora do próprio plantel.
"""

import base64
import os
import time
from pathlib import Path

from services import crypto
from services.data_paths import DATA_DIR
from services.i18n import t


def _has_encrypted_data(root=None) -> bool:
    root = Path(root) if root is not None else DATA_DIR
    if not root.exists():
        return False
    for path in root.rglob("*"):
        if path.is_file() and path.suffix in (".json", ".enc"):
            with path.open("rb") as stream:
                prefix = stream.read(8)
            # Não cria uma chave nova sobre dados cifrados cuja chave foi perdida.
            if prefix.startswith(b"Rkx5") and base64.b64decode(prefix).startswith(crypto.MAGIC_V2):
                return True
    return False


def quarantine() -> Path:
    """Move a pasta de dados para o lado (preservada) e devolve a nova pasta."""
    antiga = DATA_DIR.resolve()
    destino = antiga.with_name(f"{antiga.name}-sem-chave-{int(time.time())}")
    antiga.parent.mkdir(parents=True, exist_ok=True)
    os.replace(antiga, destino)
    return destino


def _windows_key() -> bytes:
    import ctypes
    from ctypes import wintypes

    class Blob(ctypes.Structure):
        _fields_ = [("size", wintypes.DWORD), ("data", ctypes.POINTER(ctypes.c_ubyte))]

    def protect(data, decrypt=False):
        buffer = ctypes.create_string_buffer(data)
        source = Blob(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_ubyte)))
        result = Blob()
        dll = ctypes.WinDLL("crypt32", use_last_error=True)
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.LocalFree.argtypes = [ctypes.c_void_p]
        kernel.LocalFree.restype = ctypes.c_void_p
        fn = dll.CryptUnprotectData if decrypt else dll.CryptProtectData
        fn.argtypes = [
            ctypes.POINTER(Blob),
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_void_p,
            ctypes.c_void_p,
            wintypes.DWORD,
            ctypes.POINTER(Blob),
        ]
        fn.restype = wintypes.BOOL
        if not fn(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(result)):
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            return ctypes.string_at(result.data, result.size)
        finally:
            kernel.LocalFree(result.data)

    path = DATA_DIR / "device-key.dpapi"
    if path.exists():
        return protect(path.read_bytes(), decrypt=True)
    if _has_encrypted_data():
        raise RuntimeError(t("Chave do dispositivo ausente; dados preservados para recuperação."))
    key = os.urandom(32)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    # Criação exclusiva evita substituir uma chave já criada por outro processo.
    with path.open("xb") as stream:
        stream.write(protect(key))
        stream.flush()
        os.fsync(stream.fileno())
    return key


class _ChavePerdida(RuntimeError):
    pass


async def _android_key(page) -> bytes:
    if not (os.environ.get("ANDROID_ROOT") or str(page.platform).lower().endswith("ios")):
        raise LookupError
    from appfly_local_auth import AppflyLocalAuth

    service = AppflyLocalAuth()
    encoded = await service.storage_key(allow_create=not _has_encrypted_data())
    if not isinstance(encoded, str) or encoded.startswith("error:"):
        raise _ChavePerdida(t("Não foi possível acessar a chave protegida do aparelho."))
    return base64.b64decode(encoded, validate=True)


async def initialize(page):
    """Configura a chave do cofre; na pior hipótese recomeça com chave nova."""
    for tentativa in range(2):
        try:
            if os.environ.get("ANDROID_ROOT") or str(page.platform).lower().endswith("ios"):
                key = await _android_key(page)
            elif os.name == "nt":
                import asyncio

                key = await asyncio.to_thread(_windows_key)
            else:
                raise RuntimeError(t("Armazenamento seguro indisponível nesta plataforma."))
            crypto.configure_key(key)
            return
        except _ChavePerdida:
            if tentativa:
                raise
            print("[STORAGE] chave do aparelho perdida; dados antigos preservados", flush=True)
            quarantine()
        except RuntimeError as err:
            # Chave ausente no Windows com dados cifrados presentes.
            if tentativa or "Chave do dispositivo ausente" not in str(err):
                raise
            print("[STORAGE] chave do dispositivo ausente; dados antigos preservados", flush=True)
            quarantine()
