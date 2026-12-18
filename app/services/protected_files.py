"""JSON cifrado, substituição atômica e corrupção sem descarte silencioso."""

import json
import os
from pathlib import Path

from services import crypto
from services.i18n import t


class StorageCorruption(RuntimeError):
    pass


def read(path, default):
    path = Path(path)
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return default
    try:
        if crypto.e_cifrado(text):
            text = crypto.decifrar_texto(text)
            if text is None:
                raise ValueError("integridade")
        value = json.loads(text)
        if not isinstance(value, type(default)):
            raise ValueError("formato")
        return value
    except (ValueError, TypeError) as err:
        # O original permanece intocado. Nenhuma escrita pode substituí-lo
        # sem passar pela mesma leitura/validação sob o lock do consumidor.
        raise StorageCorruption(
            t("Dados locais não puderam ser verificados. Preserve os arquivos e contate o suporte.")
        ) from err


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    blob = crypto.cifrar_texto(json.dumps(value, ensure_ascii=False))
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as stream:
        crypto.restringir_arquivo(str(tmp))
        stream.write(blob)
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(tmp, path)
    crypto.restringir_arquivo(str(path))
