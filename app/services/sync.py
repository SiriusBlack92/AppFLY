# ============================================================
# services/sync.py — Motor da sincronização (envia, depois recebe)
# ============================================================
# Não toca na interface: recebe o plantel local e um cliente de API
# (o verdadeiro ou uma simulação nos testes) e devolve um Resultado.
# O SyncWorker chama; falhas de sessão (401/403 definitivos) são
# repassadas para o chamador encerrar a conta.
from services import app_state, diagnostico, session_scope
from services.api_client import APIError, api, erro_autenticacao_definitivo
from services.i18n import t
from services.plantel_store import ENVIO_LOTE

LIMITE_PAGINA = 500
# Tetos de segurança: um laço que não avança nunca fica girando.
MAX_LOTES = 50
MAX_PAGINAS = 2000


class Resultado:
    """O que aconteceu numa execução."""

    def __init__(self):
        self.mudou = False  # a tela precisa repintar (algo entrou ou mudou)
        self.enviados = 0
        self.recebidos = 0
        self.erro = None  # APIError de rede/servidor (nunca de sessão)
        self.bloqueados = 0  # registros que o servidor recusou

    @property
    def sem_rede(self) -> bool:
        return bool(self.erro and self.erro.is_network)


def _relogio(store, resposta: dict):
    """Toda resposta traz a hora do servidor: corrige o relógio do aparelho
    para os próximos carimbos de alteração."""
    hora = resposta.get("server_time") if isinstance(resposta, dict) else None
    if hora:
        try:
            store.definir_offset(hora)
        except (ValueError, TypeError) as err:
            print(f"[SYNC] server_time ignorado: {err}", flush=True)


def _pendentes_seguro(store) -> int:
    try:
        return store.pendentes()
    except Exception:
        # Estamos dentro do tratamento de outro erro; o contador da memória
        # (mesmo aproximado) basta para o chip, sem registrar de novo.
        return app_state.snapshot()["pending"]


def sincronizar(store, cliente=None) -> Resultado:
    """Envia o que mudou no aparelho e baixa o que mudou no servidor."""
    cliente = cliente or api
    resultado = Resultado()
    online_antes = app_state.snapshot()["online"]
    try:
        app_state.set_status(pending=store.pendentes())

        # ---- envio: lotes até a fila esvaziar
        for _ in range(MAX_LOTES):
            lote = store.para_envio(ENVIO_LOTE)
            if not lote:
                break
            resposta = cliente.push(lote)
            _relogio(store, resposta)
            aplicados = resposta.get("applied") or []
            resultado.enviados += len(aplicados)
            if store.confirmar_envio(lote, aplicados, resposta.get("stale") or [], resposta.get("invalid") or []):
                resultado.mudou = True
            if not (aplicados or resposta.get("stale") or resposta.get("invalid")):
                # O servidor não processou nada deste lote: não insiste agora.
                # (Cada recusa ou re-carimbo tira o registro da fila ou só
                # acontece uma vez, então o laço sempre termina sozinho.)
                break

        # ---- recebimento: a partir do último ponto lido
        cursor = store.cursor()
        for _ in range(MAX_PAGINAS):
            resposta = cliente.pull(cursor, LIMITE_PAGINA)
            _relogio(store, resposta)
            registros = resposta.get("records") or []
            resultado.recebidos += len(registros)
            if store.aplicar_recebidos(registros):
                resultado.mudou = True
            cursor = int(resposta.get("next_seq") or cursor)
            store.definir_cursor(cursor)
            if not resposta.get("has_more"):
                break

        store.marcar_sincronizado()
        app_state.set_status(online=True, pending=store.pendentes())
        resultado.bloqueados = len(store.bloqueados())
    except session_scope.SessionChanged:
        raise  # a conta mudou no meio: nada a reportar à conta nova
    except Exception as err:
        if erro_autenticacao_definitivo(err):
            raise  # o chamador encerra a sessão
        # Erro do servidor ou de programação (não falta de rede): fica no
        # Diagnóstico já aqui, com o rastro completo.
        diagnostico.erro(err, "sincronização")
        if not isinstance(err, APIError):
            # Erro inesperado (arquivo, programação): vira um erro de sync
            # visível, sem derrubar a thread do app.
            err = APIError(t("Falha na sincronização: {a0}: {err}", a0=type(err).__name__, err=err))
        resultado.erro = err
        # Sem rede = offline. Erro do servidor (5xx, lote recusado): o
        # aparelho está online, é o servidor que não atendeu agora.
        app_state.set_status(online=not err.is_network, pending=_pendentes_seguro(store))
    if app_state.snapshot()["online"] != online_antes:
        # Ficou sem internet (ou voltou): o chip Online/Offline do cabeçalho
        # precisa repintar, mesmo sem o criador ter pedido a sincronização.
        app_state.notify("status")
    if resultado.mudou:
        app_state.notify("sync")
    return resultado
