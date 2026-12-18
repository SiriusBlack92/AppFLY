"""Telas sem conta (entrar, criar conta, recuperar senha) e as chamadas de conta."""

import components.flet_compat  # noqa: F401 — instala os aliases no import
from components import shell
from components.diagnostics_dialog import open_diagnostico
from config import PRIVACY_URL, TERMOS_URL
from screens.login_screen import LoginScreen
from screens.recover_screen import RecoverScreen
from screens.register_screen import RegisterScreen
from services import i18n, session_scope, ui
from services.api_client import APIError, api
from services.i18n import t

from fluxo.nomes import NOME_ENTRADA


def montar(ctx):
    """Monta as funções desta parte do app sobre o estado compartilhado `ctx`."""

    # ----------------------------------------------------------
    # Telas sem conta
    # ----------------------------------------------------------
    @ui.on_page(ctx.page)
    def abrir_diagnostico():
        """Diálogo do Diagnóstico: abre com ou sem conta, sem trocar de tela."""
        open_diagnostico(ctx.page)

    @ui.on_page(ctx.page)
    def show_login(mensagem=None):
        ctx.nav_stack.clear()
        ctx._set(
            LoginScreen(
                ctx.page,
                on_login=handle_login,
                on_register=show_register,
                on_recover=show_recover,
                on_privacidade=handle_privacidade,
                on_termos=handle_termos,
                mensagem=mensagem,
                email_inicial=ctx.storage.load_remembered_email(),
                on_diagnostico=ctx.abrir_diagnostico,
            ),
            NOME_ENTRADA,
            refazer=lambda: show_login(),
        )

    @ui.on_page(ctx.page)
    def show_register():
        ctx.nav_stack.clear()
        ctx._set(
            RegisterScreen(
                ctx.page,
                on_register=handle_register,
                on_voltar=ctx.show_login,
                on_privacidade=handle_privacidade,
                on_termos=handle_termos,
                email_inicial=ctx.storage.load_remembered_email(),
            ),
            t("Criar conta"),
            voltar=ctx.show_login,
            refazer=show_register,
        )

    @ui.on_page(ctx.page)
    def show_recover():
        ctx.nav_stack.clear()
        ctx._set(
            RecoverScreen(
                ctx.page,
                on_pedir=handle_pedir_codigo,
                on_redefinir=handle_redefinir,
                on_voltar=ctx.show_login,
                email_inicial=ctx.storage.load_remembered_email(),
            ),
            t("Recuperar senha"),
            voltar=ctx.show_login,
            refazer=show_recover,
        )

    # Os documentos do site, no idioma do app.
    def handle_privacidade():
        shell.abrir_url(ctx.page, i18n.pagina_no_idioma(PRIVACY_URL))

    def handle_termos():
        shell.abrir_url(ctx.page, i18n.pagina_no_idioma(TERMOS_URL))

    # ----------------------------------------------------------
    # Entrada, cadastro e recuperação (rodam na thread de rede)
    # ----------------------------------------------------------
    def _concluir_entrada(dados: dict, verificar_email: bool = False):
        user = dict(dados.get("user") or {})
        if not user.get("email"):
            raise APIError(t("O servidor não devolveu os dados da conta. Tente novamente."))
        ctx.storage.save_remembered_email(str(user["email"]).lower())
        token = session_scope.serialized(lambda: ctx._abrir_conta(user, dados.get("access"), dados.get("refresh")))()
        if verificar_email:
            ctx.ir_para("verify", limpar=True)
        else:
            ctx._entrar_pela_thread(token)

    def handle_login(email, senha):
        """Autentica no servidor e abre a conta (thread própria)."""
        dados = api.login(email.strip().lower(), senha)
        return _concluir_entrada(dados)

    def handle_register(nome, email, senha):
        dados = api.register(nome, email.strip().lower(), senha)
        return _concluir_entrada(dados, verificar_email=True)

    def handle_pedir_codigo(email):
        api.forgot_password(email.strip().lower())

    def handle_redefinir(email, codigo, nova):
        api.reset_password(email.strip().lower(), codigo, nova)

    def handle_verificar_email(codigo):
        api.verify_email(codigo)
        user = dict(ctx.estado.get("user") or {}, email_verified=True)
        ctx.estado["user"] = user
        ctx.storage.save_session(user, *api.get_tokens())
        shell.set_account_state(email_verificado=True)
        ctx._entrar_pela_thread(session_scope.snapshot())

    def handle_reenviar_codigo():
        api.resend_code()

    def handle_salvar_senha(atual, nova):
        api.change_password(atual, nova)

    # O que o resto do app chama desta parte.
    ctx.abrir_diagnostico = abrir_diagnostico
    ctx.handle_reenviar_codigo = handle_reenviar_codigo
    ctx.handle_salvar_senha = handle_salvar_senha
    ctx.handle_verificar_email = handle_verificar_email
    ctx.show_login = show_login
