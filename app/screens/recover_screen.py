# ============================================================
# screens/recover_screen.py — Recuperar senha
# ============================================================
# Dois passos na mesma tela: pedir o código por e-mail e, com ele,
# escolher a senha nova.
#   • on_pedir(email) — envia o código;
#   • on_redefinir(email, codigo, nova_senha) — troca a senha;
#   • on_voltar() — volta para a entrada.
# O servidor responde do mesmo jeito existindo ou não conta com o
# e-mail informado (para não revelar cadastros).
# ============================================================
import flet as ft
from components.form import (
    BotaoPrimario,
    aviso,
    campo,
    campo_codigo,
    cartao,
    limpar_erros,
    rodar_acao,
    tela_fluxo,
    titulo_cartao,
)
from components.loading import snack_success
from config import COLOR_WHITE
from services.i18n import t


def RecoverScreen(page: ft.Page, on_pedir, on_redefinir, on_voltar, email_inicial: str = "") -> ft.Container:
    f_email = campo(
        t("E-mail"),
        icone=ft.Icons.MAIL_OUTLINED,
        inicial=email_inicial,
        keyboard_type=ft.KeyboardType.EMAIL,
        autocorrect=False,
    )
    f_codigo = campo_codigo()
    f_nova = campo(
        t("Nova senha"),
        icone=ft.Icons.LOCK_OUTLINE,
        senha=True,
        dica=t("Pelo menos 8 caracteres; não use senha comum nem só números"),
    )
    f_confirma = campo(t("Confirme a nova senha"), icone=ft.Icons.LOCK_OUTLINE, senha=True)

    passo_envio = ft.Column(spacing=16)
    passo_codigo = ft.Column(spacing=16, visible=False)
    titulo_codigo = titulo_cartao(t("Código e senha nova"))

    def _mostrar_codigo():
        passo_envio.visible = False
        passo_codigo.visible = True
        page.update()

    def _pedir(e=None):
        limpar_erros(f_email)
        email = (f_email.value or "").strip()
        if not email:
            f_email.error = t("Informe seu e-mail")
            page.update()
            return

        def _enviado(_):
            _mostrar_codigo()
            aviso_envio.visible = True
            page.update()

        rodar_acao(page, botao_pedir, lambda: on_pedir(email), campos={"email": f_email}, ao_sucesso=_enviado)

    def _redefinir(e=None):
        limpar_erros(f_codigo, f_nova, f_confirma)
        email = (f_email.value or "").strip()
        codigo = (f_codigo.value or "").strip()
        senha, confirma = f_nova.value or "", f_confirma.value or ""
        if len(codigo) != 6:
            f_codigo.error = t("Informe os 6 dígitos do código")
        if len(senha) < 8:
            f_nova.error = t("Use pelo menos 8 caracteres")
        if senha != confirma:
            f_confirma.error = t("As senhas não coincidem")
        if f_codigo.error or f_nova.error or f_confirma.error:
            page.update()
            return

        def _pronto(_):
            snack_success(page, t("Senha redefinida. Entre com a nova senha."))
            on_voltar()

        rodar_acao(
            page,
            botao_salvar,
            lambda: on_redefinir(email, codigo, senha),
            campos={"code": f_codigo, "new_password": f_nova},
            ao_sucesso=_pronto,
        )

    botao_pedir = BotaoPrimario(t("Enviar código"), _pedir)
    botao_salvar = BotaoPrimario(t("Redefinir senha"), _redefinir)
    f_email.on_submit = _pedir
    f_confirma.on_submit = _redefinir

    aviso_envio = aviso(
        t(
            "Se existir uma conta com este e-mail, enviamos um código. Ele vale 15 minutos. Confira também a "
            "pasta de spam.",
        ),
        icone=ft.Icons.MARK_EMAIL_UNREAD_OUTLINED,
    )
    passo_envio.controls = [*titulo_cartao(t("Qual é o seu e-mail?")), f_email, botao_pedir.controle]
    passo_codigo.controls = [*titulo_codigo, f_codigo, f_nova, f_confirma, botao_salvar.controle]

    # Fora do cartão, sobre o fundo escuro: o destaque é o cinza claro.
    trocar = ft.TextButton(
        t("Usar outro e-mail"), style=ft.ButtonStyle(color=COLOR_WHITE), on_click=lambda e: on_voltar()
    )

    return tela_fluxo(
        page,
        t("Recuperar senha"),
        t("Receba um código no seu e-mail"),
        cartao(passo_envio, passo_codigo, espacamento=16),
        aviso_envio,
        trocar,
        on_voltar=on_voltar,
        seletor_idioma=True,
    )
