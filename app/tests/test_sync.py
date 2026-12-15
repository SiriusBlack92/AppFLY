# ============================================================
# tests/test_sync.py — motor da sincronização com dois "aparelhos"
# ------------------------------------------------------------
# Um servidor simulado (LWW por updated_at, seq e relógio, como o real)
# e dois aparelhos da mesma conta, cada um com seu arquivo cifrado.
# Uso: python tests/test_sync.py
# ============================================================
import os
import sys
import time
from datetime import UTC, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _isolated  # noqa: F401 — dados fictícios, rede bloqueada, sessão de teste
import _suitec
from _aparelho import Aparelho as _Aparelho
from _aparelho import limpar_aparelhos
from services import app_state, session_scope
from services.api_client import APIError, erro_autenticacao_definitivo

_verificacoes = 0


# Via(s) de tools/vias.py coberta(s) por cada bloco (lido por tools/testar_vias.py).
COBERTURA = {
    "test_aparelho_novo_recebe_tudo": ["S01"],
    "test_edicao_em_dois_aparelhos_prevalece_a_mais_recente": ["S04", "S05"],
    "test_exclusao_propaga_e_nao_ressuscita": ["S06"],
    "test_edicao_durante_o_envio_nao_se_perde": ["S13"],
    "test_relogio_adiantado_do_aparelho": ["S07"],
    "test_registro_recusado_fica_para_o_criador": ["S08"],
    "test_servidor_com_problema_nao_perde_nada": ["S10"],
    "test_sessao_encerrada_e_repassada": ["E15"],
    "test_contas_diferentes_nunca_dividem_o_arquivo": ["S12"],
}


def ok(condicao, mensagem):
    global _verificacoes
    _verificacoes += 1
    if not condicao:
        raise AssertionError(mensagem)


class Servidor:
    """O essencial do servidor real: prevalece o updated_at mais recente,
    relógio adiantado é recusado, cada mudança recebe um seq."""

    def __init__(self):
        self.registros = {}  # (entity, id) → registro
        self.log = []  # [(seq, registro)] na ordem
        self.seq = 0
        self.fora_do_ar = False
        self.indisponivel = False
        self.recusar = set()  # ids que o servidor recusa por campo inválido
        self.chamadas = []

    @property
    def hora(self):
        return datetime.now(UTC)

    def _hora(self):
        return {"server_time": self.hora.isoformat()}

    def _ate_banco(self):
        if self.fora_do_ar:
            raise APIError("Sem contato com o servidor.", is_network=True)
        if self.indisponivel:
            raise APIError("Erro interno.", 500)

    def push(self, lote):
        self._ate_banco()
        self.chamadas.append(("push", len(lote)))
        aplicados, stale, invalid = [], [], []
        for registro in lote:
            try:
                carimbo = datetime.fromisoformat(registro["updated_at"])
            except (KeyError, ValueError, TypeError):
                invalid.append({"id": registro.get("id"), "reason": "invalid_updated_at"})
                continue
            if registro["id"] in self.recusar:
                invalid.append({"id": registro["id"], "reason": "invalid_field"})
                continue
            if carimbo > self.hora + timedelta(minutes=5):
                invalid.append({"id": registro["id"], "reason": "clock_ahead"})
                continue
            chave = (registro["entity"], registro["id"])
            atual = self.registros.get(chave)
            if atual is not None and atual["updated_at"] > registro["updated_at"]:
                stale.append(dict(atual))
                continue
            self.seq += 1
            novo = {k: v for k, v in registro.items() if k != "seq"}
            self.registros[chave] = novo
            self.log.append((self.seq, dict(novo, seq=self.seq)))
            aplicados.append(registro["id"])
        return {"applied": aplicados, "stale": stale, "invalid": invalid, "next_seq": self.seq, **self._hora()}

    def pull(self, since, limite=500):
        self._ate_banco()
        self.chamadas.append(("pull", since))
        pagina = [dict(registro) for seq, registro in self.log if seq > since][:limite]
        return {
            "records": pagina,
            "next_seq": pagina[-1]["seq"] if pagina else since,
            "has_more": self.seq > (pagina[-1]["seq"] if pagina else since),
            **self._hora(),
        }

    def vivos(self, entity="bird"):
        return [r for (e, _), r in self.registros.items() if e == entity and not r.get("deleted")]


class Cliente:
    def __init__(self, servidor):
        self.servidor = servidor

    def push(self, lote):
        return self.servidor.push(lote)

    def pull(self, since, limite=500):
        return self.servidor.pull(since, limite)


class Aparelho(_Aparelho):
    """Um celular da conta, sincronizando contra o servidor simulado."""

    def sincronizar(self, servidor):
        return super().sincronizar(Cliente(servidor))


def par(conta="criador@teste.com"):
    """Dois aparelhos da mesma conta, cada um com seu arquivo."""
    return Aparelho("A", conta).abrir(), Aparelho("B", conta).abrir()


def test_aparelho_novo_recebe_tudo():
    servidor = Servidor()
    a, b = par()
    a.ave("CIC001", nome="Piolho")
    a.ave("CIC002", nome="Gasolina")
    resultado = a.sincronizar(servidor)
    ok(resultado.erro is None and resultado.enviados == 2, "dois registros enviados")
    ok(a.store.pendentes() == 0, "fila esvazia com o ACK")
    ok(a.store.cursor() == servidor.seq, "cursor fica no fim do servidor")

    resultado = b.sincronizar(servidor)
    ok(resultado.recebidos == 2 and resultado.mudou, "aparelho novo baixa tudo")
    ok(len(b.store.aves()) == 2, "aparelho novo tem o plantel")

    resultado = b.sincronizar(servidor)
    ok(resultado.recebidos == 0 and not resultado.mudou, "segunda leitura não repete nada")


def test_edicao_em_dois_aparelhos_prevalece_a_mais_recente():
    servidor = Servidor()
    a, b = par()
    ave = a.ave("CIC001", cor="Amarelo")
    a.sincronizar(servidor)
    b.sincronizar(servidor)

    # A fica sem sinal e edita; B edita depois, com sinal.
    a.editar(ave, cor="Verde")
    servidor.fora_do_ar = True
    ok(a.sincronizar(servidor).sem_rede and a.store.pendentes() == 1, "sem sinal: a edição de A fica na fila")
    ok(app_state.snapshot()["online"] is False, "aparelho se mostra offline")
    servidor.fora_do_ar = False
    # Passa do tick de ~15 ms do relógio do Windows para B ser mesmo posterior.
    time.sleep(0.05)
    b.editar(ave, cor="Azul")
    b.sincronizar(servidor)

    a.sincronizar(servidor)
    ok(a.store.ave(ave["id"])["cor"] == "Azul", "fica a alteração mais recente (de B)")
    ok(
        len(a.store.substituidos()) == 1 and a.store.substituidos()[0]["registro"]["cor"] == "Verde",
        "a versão de A fica guardada em Alterações substituídas",
    )
    ok(a.store.pendentes() == 0, "registro que perdeu sai da fila")
    ok(app_state.snapshot()["online"] is True, "voltou a ficar online")

    # O criador decide: restaura a versão dele, que vira a mais recente.
    with a.usando():
        a.store.restaurar_substituido(0)
        ok(
            a.store.ave(ave["id"])["cor"] == "Verde" and a.store.pendentes() == 1,
            "restaurar reaplica a versão como edição nova",
        )
        ok(a.store.substituidos() == [], "restaurada, a versão sai da lista")
    a.sincronizar(servidor)
    b.sincronizar(servidor)
    ok(b.store.ave(ave["id"])["cor"] == "Verde", "a restauração chega ao outro aparelho")

    # Outra rodada: A edita sem sinal, B edita depois; A abandona a própria versão.
    a.editar(ave, cor="Branco")
    time.sleep(0.05)
    b.editar(ave, cor="Preto")
    b.sincronizar(servidor)
    a.sincronizar(servidor)
    with a.usando():
        ok(a.store.ave(ave["id"])["cor"] == "Preto", "de novo prevalece a alteração mais recente")
        ok(len(a.store.substituidos()) == 1, "a versão de A ficou guardada")
        a.store.descartar_substituido(0)
        ok(a.store.substituidos() == [], "abandonar remove a versão guardada")
        ok(
            a.store.ave(ave["id"])["cor"] == "Preto" and a.store.pendentes() == 0,
            "abandonar não altera o registro que está valendo",
        )


def test_exclusao_propaga_e_nao_ressuscita():
    servidor = Servidor()
    a, b = par()
    ave = a.ave("CIC001")
    a.sincronizar(servidor)
    b.sincronizar(servidor)

    # Um terceiro aparelho fica muito tempo sem sincronizar.
    antigo = Aparelho("C", a.conta).abrir()
    antigo.sincronizar(servidor)

    with a.usando():
        a.store.excluir_ave(ave["id"])
    a.sincronizar(servidor)
    ok(servidor.registros[("bird", ave["id"])]["deleted"] is True, "servidor guarda a marca de exclusão")

    b.sincronizar(servidor)
    ok(b.store.ave(ave["id"]) is None, "exclusão chega ao outro aparelho")
    antigo.sincronizar(servidor)
    ok(antigo.store.ave(ave["id"]) is None, "aparelho que ficou atrás também recebe a exclusão")
    ok(len(servidor.vivos()) == 0, "nada ressuscita")


def test_edicao_durante_o_envio_nao_se_perde():
    servidor = Servidor()
    a, _b = par()
    ave = a.ave("CIC001", cor="Amarelo")
    with a.usando():
        lote = a.store.para_envio()
        # O criador edita de novo antes de a resposta do servidor chegar.
        a.store.salvar_ave(dict(a.store.ave(ave["id"]), cor="Verde"))
        a.store.confirmar_envio(lote, aplicados=[ave["id"]])
        ok(a.store.pendentes() == 1, "edição feita durante o envio continua na fila")
        ok(a.store.para_envio()[0]["cor"] == "Verde", "o que falta enviar é a versão mais nova")
    a.sincronizar(servidor)
    ok(a.store.pendentes() == 0 and servidor.vivos()[0]["cor"] == "Verde", "a edição mais nova chega ao servidor")


def test_relogio_adiantado_do_aparelho():
    servidor = Servidor()
    a, _b = par()
    with a.usando():
        a.store._dados["offset_relogio"] = 3600.0  # aparelho uma hora adiantado
    a.ave("CIC001")
    resultado = a.sincronizar(servidor)
    ok(
        resultado.erro is None and len(servidor.vivos()) == 1,
        "registro com horário no futuro é reenviado com o relógio corrigido",
    )
    ok(a.store.pendentes() == 0, "nada fica bloqueado")
    with a.usando():
        ok(abs(a.store._dados["offset_relogio"]) < 2, "relógio do aparelho foi corrigido pelo servidor")


def test_registro_recusado_fica_para_o_criador():
    servidor = Servidor()
    a, _b = par()
    ave = a.ave("CIC001")
    servidor.recusar.add(ave["id"])
    resultado = a.sincronizar(servidor)
    ok(a.store.pendentes() == 0, "registro recusado sai da fila (não fica tentando)")
    ok(resultado.bloqueados == 1, "resultado avisa que há recusado")
    with a.usando():
        recusados = a.store.recusados()
        ok(
            recusados[0]["chave"] == f"bird:{ave['id']}" and recusados[0]["motivo"] == "invalid_field",
            "recusado aparece com o motivo",
        )
        ok(a.store.ave(ave["id"]) is not None, "o registro continua salvo no aparelho")
        # Editar e salvar de novo devolve o registro à fila.
        a.editar(ave, cor="Verde")
        ok(a.store.pendentes() == 1 and a.store.recusados() == [], "salvar de novo devolve o registro à fila de envio")
        servidor.recusar.clear()
    a.sincronizar(servidor)
    ok(len(servidor.vivos()) == 1, "reenviado, é aceito")

    # Descartar um recusado que nunca chegou ao servidor.
    outra = a.ave("CIC002")
    servidor.recusar.add(outra["id"])
    a.sincronizar(servidor)
    with a.usando():
        a.store.descartar_recusado(f"bird:{outra['id']}")
        ok(a.store.ave(outra["id"]) is None and a.store.recusados() == [], "descartar apaga o registro do aparelho")


def test_servidor_com_problema_nao_perde_nada():
    servidor = Servidor()
    a, _b = par()
    a.ave("CIC001")
    a.ave("CIC002")
    servidor.indisponivel = True
    resultado = a.sincronizar(servidor)
    ok(
        resultado.erro is not None and resultado.erro.status_code == 500,
        "erro do servidor volta como erro de sincronização",
    )
    ok(a.store.pendentes() == 2, "a fila continua intacta")
    ok(
        app_state.snapshot()["online"] is True and app_state.snapshot()["pending"] == 2,
        "aparelho online (o problema é do servidor), 2 pendentes no aviso",
    )
    servidor.indisponivel = False
    a.sincronizar(servidor)
    ok(a.store.pendentes() == 0 and len(servidor.vivos()) == 2, "recuperado, tudo é enviado")


def test_sessao_encerrada_e_repassada():
    class SemSessao:
        def push(self, lote):
            raise APIError("Token is invalid", 401)

        def pull(self, since, limite=500):
            raise APIError("Token is invalid", 401)

    a, _b = par()
    a.ave("CIC001")
    try:
        a.sincronizar(SemSessao())
    except APIError as err:
        ok(erro_autenticacao_definitivo(err), "401 definitivo sobe para o app encerrar a conta")
    else:
        raise AssertionError("sessão encerrada foi engolida")
    ok(a.store.pendentes() == 1, "e os dados do aparelho continuam lá")


def test_contas_diferentes_nunca_dividem_o_arquivo():
    a, _b = par()
    a.ave("CIC001")
    outra = Aparelho("outro", "outra.pessoa@teste.com").abrir()
    try:
        with a.usando():
            session_scope.activate(session_scope.owner_id("outra.pessoa@teste.com"))
            a.store.aves()
    except session_scope.SessionChanged:
        ok(True, "plantel de uma conta recusa depois que a conta mudou")
    else:
        raise AssertionError("conta leu o plantel de outra")
    ok(outra.store.aves() == [], "a outra conta começa com o plantel vazio")


def main():
    # Cada bloco começa com os aparelhos "de fábrica".
    return _suitec.main(globals(), limpar=limpar_aparelhos)


if __name__ == "__main__":
    sys.exit(main())
