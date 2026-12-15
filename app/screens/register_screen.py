# ============================================================
# screens/register_screen.py — Criar conta
# ============================================================
# O main.py entrega:
#   • on_register(nome, email, senha) — cria a conta no servidor; em
#       erro devolve/levanta a mensagem, em sucesso troca de tela;
#   • on_voltar() — volta para a entrada;
#   • on_privacidade() — abre a Política de Privacidade.
# ============================================================
import re

import flet as ft
from components.form import BotaoPrimario, campo, cartao, limpar_erros, rodar_acao, tela_fluxo, titulo_cartao
from components.loading import snack_error
from config import COLOR_TEXT_LIGHT, COLOR_VIOLET

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def RegisterScreen(page: ft.Page, on_register, on_voltar, on_privacidade=None, email_inicial: str = "") -> ft.Container:
    f_nome = campo("Seu nome", icone=ft.Icons.PERSON_OUTLINE, capitalization=ft.TextCapitalization.WORDS)
    f_email = campo(
        "E-mail",
        icone=ft.Icons.MAIL_OUTLINED,
        inicial=email_inicial,
        keyboard_type=ft.KeyboardType.EMAIL,
        autocorrect=False,
    )
    f_senha = campo(
        "Senha",
        icone=ft.Icons.LOCK_OUTLINE,
        senha=True,
        dica="Pelo menos 8 caracteres; não use senha comum nem só números",
    )
    f_confirma = campo("Confirme a senha", icone=ft.Icons.LOCK_OUTLINE, senha=True)

    def _abrir_privacidade(e=None):
        if on_privacidade:
            on_privacidade()

    termos = ft.Checkbox(
        value=False,
        active_color=COLOR_VIOLET,
        label=ft.Row(
            [
                ft.Text("Li e aceito a ", size=13, color=COLOR_TEXT_LIGHT),
                ft.TextButton(
                    "Política de Privacidade",
                    style=ft.ButtonStyle(color=COLOR_VIOLET, padding=0),
                    on_click=_abrir_privacidade,
                ),
            ],
            spacing=0,
            wrap=True,
        ),
    )

    def _criar(e=None):
        nome = (f_nome.value or "").strip()
        email = (f_email.value or "").strip()
        senha = f_senha.value or ""
        confirma = f_confirma.value or ""
        limpar_erros(f_nome, f_email, f_senha, f_confirma)
        if not nome:
            f_nome.error = "Informe seu nome"
        if not email:
            f_email.error = "Informe seu e-mail"
        elif not _EMAIL.match(email):
            f_email.error = "E-mail inválido"
        if len(senha) < 8:
            f_senha.error = "Use pelo menos 8 caracteres"
        if senha != confirma:
            f_confirma.error = "As senhas não coincidem"
        if f_nome.error or f_email.error or f_senha.error or f_confirma.error:
            page.update()
            return
        if not termos.value:
            snack_error(page, "É preciso aceitar a Política de Privacidade para criar a conta.")
            return
        rodar_acao(
            page,
            botao,
            lambda: on_register(nome, email, senha),
            campos={"name": f_nome, "email": f_email, "password": f_senha},
        )

    botao = BotaoPrimario("Criar conta", _criar)
    f_confirma.on_submit = _criar

    return tela_fluxo(
        page,
        "Criar conta",
        "Seus dados em qualquer aparelho",
        cartao(
            *titulo_cartao("Dados do criador"),
            f_nome,
            f_email,
            f_senha,
            f_confirma,
            termos,
            botao.controle,
        ),
        on_voltar=on_voltar,
    )
