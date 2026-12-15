# ============================================================
# screens/verify_email_screen.py — Confirmar o e-mail
# ============================================================
# Depois de criar a conta: código de 6 dígitos enviado por e-mail.
#   • on_confirmar(codigo) — confirma no servidor (erro → mensagem);
#   • on_reenviar() — pede um código novo;
#   • on_depois() — deixa para outro momento e segue para o app.
# ============================================================
import flet as ft

from components.form import (BotaoPrimario, aviso, campo_codigo, cartao,
                             limpar_erros, rodar_acao, tela_fluxo,
                             titulo_cartao)
from components.loading import snack_success
from config import COLOR_VIOLET


def VerifyEmailScreen(page: ft.Page, email: str, on_confirmar, on_reenviar,
                      on_depois) -> ft.Container:
    f_codigo = campo_codigo()

    def _confirmar(e=None):
        limpar_erros(f_codigo)
        codigo = (f_codigo.value or "").strip()
        if len(codigo) != 6:
            f_codigo.error = "Informe os 6 dígitos do código"
            page.update()
            return
        rodar_acao(page, botao, lambda: on_confirmar(codigo), campos={"code": f_codigo})

    # O reenvio tem o seu próprio estado de "em andamento": não pode usar
    # o botão de confirmar (ele mostraria "Aguarde..." por outro motivo).
    reenviando = [False]

    def _reenviar(e=None):
        if reenviando[0]:
            return
        reenviando[0] = True

        def _fim(_resultado=None):
            reenviando[0] = False

        def _pronto(_):
            _fim()
            snack_success(page, "Enviamos um novo código para o seu e-mail.")

        rodar_acao(page, None, on_reenviar, ao_sucesso=_pronto, ao_erro=_fim)

    botao = BotaoPrimario("Confirmar e-mail", _confirmar)
    f_codigo.on_submit = _confirmar

    depois = ft.TextButton("Agora não", style=ft.ButtonStyle(color=COLOR_VIOLET),
                           on_click=lambda e: on_depois())

    return tela_fluxo(
        page, "Verificar e-mail", email,
        aviso(f"Enviamos um código de 6 dígitos para {email}. Ele vale 15 minutos. "
              "Sem ele você não consegue recuperar a senha se esquecer.",
              icone=ft.Icons.MARK_EMAIL_UNREAD_OUTLINED),
        ft.Container(height=4),
        cartao(*titulo_cartao("Informe o código"), f_codigo, botao.controle),
        ft.TextButton("Reenviar código", style=ft.ButtonStyle(color=COLOR_VIOLET),
                      on_click=_reenviar),
        depois,
    )
