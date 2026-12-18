"""Abrir e fechar a conta neste aparelho e o arranque com sessão salva."""

import components.flet_compat  # noqa: F401 — instala os aliases no import
from components import shell
from screens.lock_screen import LockScreen
from services import app_state, biometria, session_scope, ui
from services.api_client import api
from services.i18n import t
from services.plantel_store import PlantelStore


def montar(ctx):
    """Monta as funções desta parte do app sobre o estado compartilhado `ctx`."""

    # ----------------------------------------------------------
    # Abrir e fechar a conta (sempre serializado, fora da thread da tela)
    # ----------------------------------------------------------
    def _guardar_tokens(access, refresh):
        """O refresh troca a cada uso: o par novo precisa ir para o arquivo
        na hora, senão a sessão morre quando o access expirar."""
        ctx.storage.save_tokens(access, refresh)

    def _abrir_conta(user: dict, access: str, refresh: str):
        user = dict(user, email=str(user.get("email") or "").lower())
        session_scope.activate(session_scope.owner_id(user["email"]))
        token = session_scope.snapshot()
        ctx.estado.update(user=user, token=token)
        api.set_tokens(access, refresh)
        ctx.storage.save_session(user, access, refresh)
        api.ao_renovar = session_scope.bind_task(_guardar_tokens)
        ctx._mostrar_nome(user.get("name") or "")
        shell.set_account_email(user["email"])
        shell.set_account_state(
            email_verificado=bool(user.get("email_verified")),
            bloqueio=ctx.storage.bloqueio_digital(),
            substituidos=0,
            recusados=0,
        )
        store = PlantelStore()
        store.carregar()
        ctx.estado["store"] = store
        app_state.reset()
        app_state.set_status(pending=store.pendentes())
        return token

    def _fechar_conta():
        """Fecha a conta neste aparelho. O plantel local fica guardado para
        a próxima entrada na mesma conta."""
        worker = ctx.estado.get("worker")
        if worker:
            worker.parar()
        ctx.estado.update(worker=None, store=None, token=None, user={}, bloqueado=False)
        api.ao_renovar = None
        api.clear_tokens()
        ctx.storage.clear_all()
        shell.set_account_email("")
        session_scope.invalidate()
        app_state.reset()
        ctx.nav_stack.clear()
        ctx.consulta_atual.update(ave=None, modo="TABELA")

    # ----------------------------------------------------------
    # Inicialização: sessão salva abre direto; senão, tela de entrada
    # ----------------------------------------------------------
    @ui.on_page(ctx.page)
    def _mostrar_bloqueio(token):
        ctx.estado["bloqueado"] = True
        ctx.nav_stack.clear()
        ctx._set(
            LockScreen(ctx.page, on_desbloquear=lambda: _desbloquear(token), on_usar_senha=lambda: ctx._sair()),
            t("Bloqueio"),
            refazer=lambda: _mostrar_bloqueio(token),
        )

    @ui.on_page(ctx.page)
    def _desbloquear(token):
        if session_scope.valid(token):
            ctx._entrar()

    def init_app():
        salva = ctx.storage.load_session()
        if not salva:
            ctx.show_login()
            return
        token = session_scope.serialized(lambda: ctx._abrir_conta(salva["user"], salva["access"], salva["refresh"]))()
        if ctx.storage.bloqueio_digital() and biometria.disponivel():
            ui.post(ctx.page, _mostrar_bloqueio, token, active=lambda: session_scope.valid(token))
        else:
            ui.post(ctx.page, _desbloquear, token, active=lambda: session_scope.valid(token))

    # O que o resto do app chama desta parte.
    ctx._abrir_conta = _abrir_conta
    ctx._fechar_conta = _fechar_conta
    ctx.init_app = init_app
