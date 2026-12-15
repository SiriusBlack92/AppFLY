"""Importar ANTES dos serviços: arquivos fictícios e rede bloqueada por padrão."""

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
_test_root = ROOT / ".test-output"
_test_root.mkdir(exist_ok=True)
_directory = tempfile.TemporaryDirectory(prefix="case-", dir=_test_root)
assert Path(_directory.name).resolve().parent == _test_root.resolve()
os.environ["APPFLY_DATA_DIR"] = _directory.name
sys.stdout.reconfigure(encoding="utf-8")

import requests  # noqa: E402


def _no_network(*args, **kwargs):
    raise AssertionError("Rede real bloqueada nos testes; use uma resposta simulada.")


requests.sessions.Session.request = _no_network
from services import crypto, session_scope  # noqa: E402

crypto.configure_key(os.urandom(32))
session_scope.activate(session_scope.owner_id("test-account"))
