"""A sincronização em segundo plano e o que fazer quando a sessão expira."""

import components.flet_compat  # noqa: F401 — instala os aliases no import
import flet as ft
from components import shell
from components.loading import snack_error, snack_info, snack_success
from services import app_state, diagnostico, session_scope, ui
from services.api_client import erro_autenticacao_definitivo
from services.i18n import t
from services.sync import sincronizar
from services.sync_worker import SyncWorker


def montar(ctx):
    """Monta as funções desta parte do app sobre o estado compartilhado `ctx`."""

    # ----------------------------------------------------------
    # Sincronização
    # ----------------------------------------------------------
    def _atualizar_menu():
        store = ctx._plantel()
        if store is None:
            return
        try:
            shell.set_account_state(substituidos=len(store.substituidos()), recusados=len(store.bloqueados()))
        except session_scope.SessionChanged:
            pass
        shell.refresh_status()

    def _fim_da_sincronizacao(resultado, manual):
        """Chamado na thread do worker: leva o resultado para a tela."""
        token = ctx.estado["token"]

        def _na_tela():
            ctx._atualizar_menu()
            if isinstance(resultado, Exception):
                if erro_autenticacao_definitivo(resultado):
                    ctx._sessao_expirada()
                else:
                    # Erro que não era de sessão nem de rede: fica registrado.
                    diagnostico.erro(resultado, "sincronização")
                    if manual:
                        snack_error(ctx.page, resultado.message)
                return
            if not manual:
                return
            if resultado.erro:
                snack_error(ctx.page, resultado.erro.message)
            elif resultado.bloqueados:
                snack_info(
                    ctx.page,
                    t(
                        "Sincronizado, mas {a0} registro(s) não foram aceitos. Veja em Conta.",
                        a0=resultado.bloqueados,
                    ),
                )
            else:
                snack_success(ctx.page, t("Tudo sincronizado."))

        ui.post(ctx.page, _na_tela, active=lambda: session_scope.valid(token))

    def _ligar_worker():
        store = ctx._plantel()
        worker = ctx.estado.get("worker")
        if worker and worker.ativo:
            return worker
        acao = session_scope.bind_task(lambda: sincronizar(store))
        worker = SyncWorker(
            acao, ao_terminar=_fim_da_sincronizacao, em_uso=lambda: bool(getattr(ctx.page, "app_visible", True))
        )
        ctx.estado["worker"] = worker
        worker.iniciar()
        # O chip Online/Offline do cabeçalho repinta quando a conectividade
        # muda — inclusive quando a sincronização em segundo plano percebe.
        app_state.subscribe(lambda tipo: shell.refresh_status() if tipo == "status" else None)
        return worker

    def _sincronizar_agora():
        """Menu Conta → Sincronizar agora: o resultado aparece como aviso."""
        worker = ctx.estado.get("worker")
        if not worker or not worker.pedir(manual=True):
            snack_info(ctx.page, t("A sincronização começa sozinha em instantes."))

    def _entrar():
        """Abre o painel (conta já desbloqueada) e liga a sincronização."""
        ctx.estado["bloqueado"] = False
        worker = _ligar_worker()
        ctx.show_home()
        worker.pedir(atraso=1.0)

    def _entrar_pela_thread(token):
        def _abrir():
            ctx._entrar()

        ui.post(ctx.page, _abrir, active=lambda: session_scope.valid(token))

    def _sessao_expirada():
        """O servidor encerrou a sessão (senha redefinida em outro aparelho,
        conta excluída, muito tempo sem entrar). Os dados deste aparelho
        ficam; basta entrar de novo."""
        ctx._sair(t("A sessão foi encerrada. Entre novamente para continuar usando este aparelho."))

    def _ao_mudar_foco(e):
        # Voltando para o app: confere o servidor em seguida.
        if e.state == ft.AppLifecycleState.RESUME and ctx.estado.get("worker") and not ctx.estado["bloqueado"]:
            ctx.estado["worker"].pedir(atraso=0.5)

    ctx.page.on_app_lifecycle_state_change = _ao_mudar_foco

    def _ao_desconectar(e=None):
        """A sessão desta página terminou (janela fechada, sessão expirada):
        a sincronização em segundo plano desta conta para com ela."""
        worker = ctx.estado.get("worker")
        if worker:
            worker.parar()

    ctx.page.on_disconnect = _ao_desconectar
    ctx.page.on_close = _ao_desconectar

    # O que o resto do app chama desta parte.
    ctx._atualizar_menu = _atualizar_menu
    ctx._entrar = _entrar
    ctx._entrar_pela_thread = _entrar_pela_thread
    ctx._sessao_expirada = _sessao_expirada
    ctx._sincronizar_agora = _sincronizar_agora
