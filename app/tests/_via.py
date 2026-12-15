# ============================================================
# tests/_via.py — via de ponta a ponta com etapas nomeadas
# ------------------------------------------------------------
# Um teste de via percorre o caminho do criador etapa a etapa. Se algo
# cair, a mensagem traz o código da via, a etapa e o que era esperado
# — e o runner (tools/testar_vias.py) mostra isso no relatório.
#
#   _contagem = {"n": 0}
#
#   def test_E03_entrar_com_senha_errada():
#       with Via("E03", _contagem) as via:
#           with via.etapa("Digita e-mail e senha errada"):
#               app.escrever("E-mail", "x@y.com")
#           with via.etapa("Erro aparece no campo Senha"):
#               via.confere(app.campo("Senha").error, "mensagem no campo Senha",
#                           obtido="campo sem erro")
# ============================================================
import sys
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tools.vias import VIAS  # noqa: E402


class FalhaNaVia(AssertionError):
    """Caiu numa etapa de uma via: diz a via, a etapa, o esperado e o obtido."""

    def __init__(self, codigo: str, etapa: str, motivo: str, esperado: str = "",
                 obtido: str = "", feitas=()):
        via = VIAS.get(codigo)
        self.via = codigo
        self.nome_via = via.nome if via else "?"
        self.etapa = etapa
        self.esperado = esperado or motivo
        self.obtido = obtido
        self.etapas_feitas = list(feitas)
        detalhe = f"esperado: {esperado}" if esperado else motivo
        if obtido:
            detalhe += f" · obtido: {obtido}"
        super().__init__(f"{codigo} · etapa «{etapa}» · {detalhe}")


class Via:
    def __init__(self, codigo: str, contador: dict = None):
        if codigo not in VIAS:
            raise KeyError(f"Via {codigo} não está em tools/vias.py")
        self.codigo = codigo
        self.contador = contador
        self.etapa_atual = None
        self.etapas_feitas = []

    def __enter__(self):
        return self

    def __exit__(self, *_exc):
        return False

    @contextmanager
    def etapa(self, nome: str):
        """Uma etapa da via. O que cair aqui vira FalhaNaVia com o nome da
        etapa; as etapas já percorridas antes dela vão junto."""
        self.etapa_atual = nome
        try:
            yield self
        except FalhaNaVia:
            raise
        except Exception as err:
            raise FalhaNaVia(self.codigo, nome, f"{type(err).__name__}: {err}",
                             feitas=self.etapas_feitas) from err
        self.etapas_feitas.append(nome)

    def confere(self, condicao, esperado: str, obtido="") -> None:
        """Uma conferência dentro da etapa atual."""
        if self.contador is not None:
            self.contador["n"] += 1
        if not condicao:
            raise FalhaNaVia(self.codigo, self.etapa_atual or "—", "", esperado, obtido,
                             feitas=self.etapas_feitas)

    def ate(self, condicao, descricao: str, limite=6.0) -> bool:
        """Espera a etapa acontecer (o app responde em outra thread)."""
        import time
        fim = time.monotonic() + limite
        while time.monotonic() < fim:
            if condicao():
                self.confere(True, descricao)
                return True
            time.sleep(0.01)
        raise FalhaNaVia(self.codigo, self.etapa_atual or "—", descricao,
                         "acontecer dentro do tempo", feitas=self.etapas_feitas)
