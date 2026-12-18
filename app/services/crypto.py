"""AES-256-GCM com chave aleatória protegida pelo dispositivo.

A chave vem do cofre nativo (services/device_key.py) e nunca é
persistida em claro. Cada gravação usa um nonce novo.
"""

import base64
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from services.i18n import t

MAGIC_V2 = b"FLY2"
_device_key = None


def configure_key(key: bytes):
    """Recebe chave aleatória do cofre nativo; nunca a persiste em claro."""
    global _device_key
    if len(key) != 32:
        raise ValueError(t("Chave de armazenamento inválida"))
    _device_key = bytes(key)


def _key():
    if _device_key is None:
        raise RuntimeError(t("O armazenamento seguro ainda não foi inicializado."))
    return _device_key


def cifrar_bytes(dados: bytes) -> bytes:
    nonce = os.urandom(12)
    return MAGIC_V2 + nonce + AESGCM(_key()).encrypt(nonce, dados, MAGIC_V2)


def decifrar_bytes(blob: bytes) -> bytes | None:
    """None se não for envelope válido/íntegro (nunca levanta)."""
    try:
        if not blob.startswith(MAGIC_V2):
            return None
        return AESGCM(_key()).decrypt(blob[4:16], blob[16:], MAGIC_V2)
    except Exception:
        return None  # envelope de outra versão ou adulterado: dado ilegível, não é falha nova


def cifrar_texto(texto: str) -> str:
    """Envelope em UMA linha base64 (para arquivo texto)."""
    return base64.b64encode(cifrar_bytes(texto.encode("utf-8"))).decode("ascii")


def decifrar_texto(linha: str) -> str | None:
    try:
        claro = decifrar_bytes(base64.b64decode(linha.strip()))
        return claro.decode("utf-8") if claro is not None else None
    except Exception:
        return None  # linha que não é base64 não é envelope nosso


def e_cifrado(conteudo: str) -> bool:
    """True se o conteúdo do arquivo parece envelope nosso."""
    try:
        return base64.b64decode(conteudo.strip()).startswith(MAGIC_V2)
    except Exception:
        return False  # só interessa: é base64? o conteúdo em si vem depois


def restringir_arquivo(path: str):
    """Best-effort: só o dono lê (Linux/Android)."""
    try:
        os.chmod(path, 0o600)
    except Exception:
        pass  # Windows e alguns sistemas de arquivo não têm chmod: ignora
