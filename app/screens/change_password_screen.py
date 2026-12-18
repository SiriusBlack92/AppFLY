# ============================================================
# screens/change_password_screen.py — Alterar senha
# ============================================================
#   • on_salvar(senha_atual, nova_senha) — troca no servidor; as outras
#       sessões (outros aparelhos) são desconectadas, esta continua.
# ============================================================
import flet as ft
from components.form import BotaoPrimario, aviso, campo, cartao, limpar_erros, rodar_acao, tela_fluxo, titulo_cartao
from components.loading import snack_success
from services.i18n import t


def ChangePasswordScreen(page: ft.Page, on_salvar, on_voltar) -> ft.Container:
    f_atual = campo(t("Senha atual"), icone=ft.Icons.LOCK_OUTLINE, senha=True)
    f_nova = campo(
        t("Nova senha"),
        icone=ft.Icons.LOCK_OUTLINE,
        senha=True,
        dica=t("Pelo menos 8 caracteres; não use senha comum nem só números"),
    )
    f_confirma = campo(t("Confirme a nova senha"), icone=ft.Icons.LOCK_OUTLINE, senha=True)

    def _salvar(e=None):
        limpar_erros(f_atual, f_nova, f_confirma)
        atual = f_atual.value or ""
        senha, confirma = f_nova.value or "", f_confirma.value or ""
        if not atual:
            f_atual.error = t("Informe sua senha atual")
        if len(senha) < 8:
            f_nova.error = t("Use pelo menos 8 caracteres")
        if senha != confirma:
            f_confirma.error = t("As senhas não coincidem")
        if f_atual.error or f_nova.error or f_confirma.error:
            page.update()
            return

        def _pronto(_):
            snack_success(page, t("Senha alterada."))
            on_voltar()

        rodar_acao(
            page,
            botao,
            lambda: on_salvar(atual, senha),
            campos={"old_password": f_atual, "new_password": f_nova},
            ao_sucesso=_pronto,
        )

    botao = BotaoPrimario(t("Alterar senha"), _salvar)
    f_confirma.on_submit = _salvar

    return tela_fluxo(
        page,
        t("Alterar senha"),
        t("Mantenha sua conta segura"),
        cartao(*titulo_cartao(t("Escolha a senha nova")), f_atual, f_nova, f_confirma, botao.controle),
        aviso(
            t(
                "Ao alterar, os outros aparelhos com esta conta serão desconectados e precisarão entrar de novo. Este "
                "aparelho continua conectado.",
            ),
            icone=ft.Icons.INFO_OUTLINE,
        ),
        on_voltar=on_voltar,
    )
