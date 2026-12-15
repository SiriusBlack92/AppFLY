# ============================================================
# tests/test_worker.py — sincronização em segundo plano
# ------------------------------------------------------------
# Sem rede: a ação é uma função qualquer. O que se garante:
#   • pedidos que chegam juntos viram UMA execução;
#   • pedido manual ("Sincronizar agora") devolve o resultado;
#   • falta de rede volta a tentar sozinho, com espera crescente,
#     sem encher a tela de avisos;
#   • sessão encerrada (401) chega ao app para ele tratar.
# Uso: python tests/test_worker.py
# ============================================================
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _isolated  # noqa: F401 — dados fictícios, rede bloqueada, sessão de teste
import _suitec
from services.api_client import APIError, erro_autenticacao_definitivo
from services.sync import Resultado
from services.sync_worker import SyncWorker

_verificacoes = 0


# Via(s) de tools/vias.py coberta(s) por cada bloco (lido por tools/testar_vias.py).
COBERTURA = {
    "test_pedidos_juntos_viram_uma_execucao": ["S03"],
    "test_pedido_manual_devolve_o_resultado": ["S09"],
    "test_sem_rede_tenta_de_novo_com_espera_crescente": ["S03", "S09"],
    "test_sessao_encerrada_chega_ao_app": ["E15"],
    "test_conferencia_periodica_so_com_app_em_uso": ["S02", "S11"],
    "test_parar_e_pedir_sem_iniciar": ["S03"],
}


def ok(condicao, mensagem):
    global _verificacoes
    _verificacoes += 1
    if not condicao:
        raise AssertionError(mensagem)


class Rapido(SyncWorker):
    """Mesmo worker, com tempos curtos para o teste."""

    ESPERA_DEBOUNCE = 0.02
    ESPERA_REDE_INICIAL = 0.06
    ESPERA_REDE_MAXIMA = 0.2
    INTERVALO_ATIVO = 0.05


def esperar(condicao, limite=4.0):
    fim = time.monotonic() + limite
    while time.monotonic() < fim:
        if condicao():
            return True
        time.sleep(0.005)
    return False


def encerrar(worker):
    worker.parar()
    worker._thread.join(3)
    ok(not worker.ativo, "thread do worker encerrada")


def test_pedidos_juntos_viram_uma_execucao():
    execucoes = []
    worker = Rapido(lambda: execucoes.append(1) or Resultado())
    worker.iniciar()
    for _ in range(6):
        ok(worker.pedir(atraso=0.03), "pedido aceito")
    ok(esperar(lambda: len(execucoes) >= 1), "executa depois da espera curta")
    time.sleep(0.15)
    encerrar(worker)
    ok(1 <= len(execucoes) <= 2, f"6 pedidos seguidos viraram {len(execucoes)} execução(ões)")


def test_pedido_manual_devolve_o_resultado():
    eventos = []
    worker = Rapido(lambda: Resultado(), ao_terminar=lambda res, manual: eventos.append(manual))
    worker.iniciar()
    worker.pedir(manual=True)
    ok(
        esperar(lambda: len(eventos) == 1) and eventos == [True],
        "pedido do criador devolve o resultado marcado como manual",
    )
    encerrar(worker)


def test_sem_rede_tenta_de_novo_com_espera_crescente():
    tentativas, avisos = [], []

    def acao():
        tentativas.append(time.monotonic())
        return _sem_rede()

    worker = Rapido(acao, ao_terminar=lambda res, manual: avisos.append(res))
    worker.iniciar()
    worker.pedir(atraso=0)
    ok(esperar(lambda: len(tentativas) >= 3), "volta a tentar sozinho depois de ficar sem rede")
    encerrar(worker)
    intervalos = [b - a for a, b in zip(tentativas, tentativas[1:], strict=False)]
    ok(
        0.05 <= intervalos[0] < 0.3 and intervalos[1] >= intervalos[0] - 0.01,
        f"espera cresce entre tentativas ({intervalos[0]:.3f}s, {intervalos[1]:.3f}s)",
    )
    ok(avisos == [], "falha de rede automática não enche a tela de avisos")

    # Pedido manual durante a queda: o resultado (erro) aparece para o criador.
    tentativas.clear()
    avisos.clear()
    worker = Rapido(acao, ao_terminar=lambda res, manual: avisos.append((manual, res.sem_rede)))
    worker.iniciar()
    worker.pedir(manual=True)
    ok(
        esperar(lambda: len(avisos) == 1) and avisos[0] == (True, True),
        "pedido manual sem rede devolve o erro para a tela",
    )
    encerrar(worker)


def _sem_rede():
    resultado = Resultado()
    resultado.erro = APIError("Sem contato com o servidor.", is_network=True)
    return resultado


def test_sessao_encerrada_chega_ao_app():
    eventos = []

    def acao():
        raise APIError("Token is invalid", 401)

    worker = Rapido(acao, ao_terminar=lambda res, manual: eventos.append(res))
    worker.iniciar()
    worker.pedir(atraso=0)
    ok(esperar(lambda: len(eventos) == 1), "exceção da ação é entregue")
    ok(erro_autenticacao_definitivo(eventos[0]), "e o app reconhece como sessão encerrada")
    encerrar(worker)


def test_conferencia_periodica_so_com_app_em_uso():
    execucoes = []
    worker = Rapido(lambda: execucoes.append(1) or Resultado(), em_uso=lambda: True)
    worker.iniciar()
    ok(esperar(lambda: len(execucoes) >= 3), "com o app em uso, confere o servidor de tempos em tempos")
    encerrar(worker)

    execucoes.clear()
    worker = Rapido(lambda: execucoes.append(1) or Resultado(), em_uso=lambda: False)
    worker.iniciar()
    time.sleep(0.3)
    ok(execucoes == [], "com o app em segundo plano e nada pendente, não gasta bateria nem dados")
    worker.pedir(atraso=0)
    ok(esperar(lambda: execucoes == [1]), "mas atende quando o app volta (pedido na retomada)")
    encerrar(worker)


def test_parar_e_pedir_sem_iniciar():
    execucoes = []
    worker = Rapido(lambda: execucoes.append(1) or Resultado())
    ok(worker.pedir() is False and not worker.ativo, "antes de iniciar não aceita pedidos")
    worker.iniciar()
    worker.iniciar()
    vivas = [t for t in threading.enumerate() if t.name == "appfly-sync"]
    ok(len(vivas) == 1, "iniciar duas vezes não cria thread duplicada")
    worker.parar()
    worker._thread.join(3)
    worker.pedir(atraso=0)
    time.sleep(0.1)
    ok(not worker.ativo and execucoes == [], "depois de parar, não executa mais")
    ok(worker.pedir() is False, "nem aceita novos pedidos")


def main():
    return _suitec.main(globals())


if __name__ == "__main__":
    sys.exit(main())
