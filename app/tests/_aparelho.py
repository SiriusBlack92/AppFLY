# ============================================================
# tests/_aparelho.py — um "celular" da conta para os testes de sync
# ------------------------------------------------------------
# Cada aparelho tem seu arquivo cifrado (pasta própria) e entra na
# mesma conta. `usando()` aponta o app para a pasta do aparelho
# enquanto a ação roda.
# ============================================================
import sys
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import _isolated  # noqa: F401 — dados fictícios e sessão de teste
from services import plantel_store, session_scope
from services.plantel_store import PlantelStore
from services.sync import sincronizar

RAIZ = Path(_isolated._directory.name) / "aparelhos"


def limpar_aparelhos():
    import shutil

    shutil.rmtree(RAIZ, ignore_errors=True)


class Aparelho:
    def __init__(self, nome, conta="criador@teste.com"):
        self.nome = nome
        self.conta = conta
        self.pasta = RAIZ / nome
        self.dono = session_scope.owner_id(conta)
        self.store = None

    @contextmanager
    def usando(self):
        anterior = plantel_store.DATA_DIR
        plantel_store.DATA_DIR = self.pasta
        session_scope.activate(self.dono)
        try:
            yield self
        finally:
            plantel_store.DATA_DIR = anterior

    def abrir(self):
        with self.usando():
            self.store = PlantelStore().carregar()
        return self

    def ave(self, anilha, **campos):
        with self.usando():
            return self.store.salvar_ave({"anilha": anilha, "ano": 2026, "sexo": "M", **campos})

    def editar(self, ave, **campos):
        with self.usando():
            atual = self.store.ave(ave["id"])
            return self.store.salvar_ave(dict(atual, **campos))

    def sincronizar(self, cliente):
        with self.usando():
            return sincronizar(self.store, cliente)
