"""Página, estado compartilhado e a troca de tela (`_set`)."""

import components.flet_compat  # noqa: F401 — instala os aliases no import
import flet as ft
from components import shell
from config import (
    APP_NAME,
    COLOR_BG,
    COLOR_PRIMARY,
)
from services import diagnostico, i18n, session_scope, ui
from services.storage import SessionStorage


def montar(ctx):
    """Monta as funções desta parte do app sobre o estado compartilhado `ctx`."""
    ui.install(ctx.page)
    # ----------------------------------------------------------
    # Configuração da página (mobile-first)
    # ----------------------------------------------------------
    ctx.page.title = APP_NAME
    ctx.page.theme_mode = ft.ThemeMode.LIGHT
    ctx.page.bgcolor = COLOR_BG
    ctx.page.padding = 0
    ctx.page.spacing = 0

    ctx.page.theme = ft.Theme(
        color_scheme_seed=COLOR_PRIMARY,
        use_material3=True,
        font_family="Roboto",
    )

    # Componentes nativos (calendário, seleção de texto) no idioma do app.
    idioma, pais = i18n.locale_de(i18n.idioma_ativo())
    ctx.page.locale_configuration = ft.LocaleConfiguration(
        supported_locales=[ft.Locale(*i18n.locale_de(dados[0])) for dados in i18n.IDIOMAS],
        current_locale=ft.Locale(idioma, pais),
    )

    ctx.page.window.width = 390
    ctx.page.window.height = 844
    ctx.page.scroll = None

    # ----------------------------------------------------------
    # Estado global
    # ----------------------------------------------------------
    ctx.storage = SessionStorage(ctx.page)
    # A conta aberta agora. `token` é a geração da sessão: tarefas de uma
    # conta que já fechou não tocam a conta seguinte. `voltar` é o que o
    # botão Voltar do sistema faz na tela aberta (None: o app sai de cena).
    ctx.estado = {"user": {}, "store": None, "worker": None, "token": None, "bloqueado": False, "voltar": None}
    # Pilha de navegação: [(chave, argumentos)]; a última é a tela atual.
    ctx.nav_stack = []
    # O que a Consulta está mostrando. Ao voltar da ficha de um ancestral,
    # o criador encontra o mesmo pedigree (a pilha só guarda a chave da aba).
    ctx.consulta_atual = {"ave": None, "modo": "TABELA"}
    # chave → função que monta a tela (registradas mais abaixo).
    ctx.telas = {}

    main_container = ft.Container(expand=True)
    ctx.page.add(main_container)

    # Um toque cujo erro ninguém tratou: o Flet mostra o próprio aviso de
    # erro; aqui o erro fica registrado com a tela e a ação daquele momento.
    try:
        sessao_flet = ctx.page.session
        if not getattr(sessao_flet, "_appfly_diagnostico", False):
            _erro_do_flet = sessao_flet.error

            def _error_com_registro(mensagem, _depois=_erro_do_flet):
                diagnostico.texto(mensagem, "toque")
                _depois(mensagem)

            sessao_flet.error = _error_com_registro
            sessao_flet._appfly_diagnostico = True
    except Exception:
        pass  # página sem sessão (testes): o erro segue o caminho normal

    # ----------------------------------------------------------
    # Helpers
    # ----------------------------------------------------------
    def _na_sessao(token, fn):
        """Versão de fn que só roda se a conta for a mesma de quando a
        tela foi montada (senão levanta SessionChanged e nada acontece)."""

        def run(*args, **kwargs):
            with session_scope.scope(token):
                return fn(*args, **kwargs)

        return run

    def _plantel():
        return ctx.estado.get("store")

    def _email_verificado() -> bool:
        return bool((ctx.estado.get("user") or {}).get("email_verified"))

    def _mostrar_nome(nome: str):
        email = (ctx.estado.get("user") or {}).get("email") or ""
        shell.set_session(nome or (email.split("@")[0] if email else ""))

    # Marcador de “o Voltar desta tela é o da pilha” (o que a seta faz).
    _DA_PILHA = object()

    @ui.on_page(ctx.page)
    def _set(content, nome: str = None, voltar=_DA_PILHA, refazer=None):
        session_scope.check()
        old = getattr(ctx.page, "_appfly_screen_cleanup", None)
        if old:
            old()
        ctx.page._appfly_screen_cleanup = getattr(content, "cancel_load", None)
        # Coluna centralizada com largura de celular: evita o app esticar
        # em telas de desktop e mantém as proporções do layout mobile.
        largura = min(420, (ctx.page.width or 420))
        main_container.content = ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=0,
            controls=[ft.Container(width=largura, expand=True, content=content)],
        )
        ctx.page.update()
        # O nome da tela aberta agora: é o "onde" do diagnóstico.
        ctx.page._appfly_tela = nome or type(content).__name__
        diagnostico.tela(ctx.page._appfly_tela)
        print(f"[NAV] tela: {ctx.page._appfly_tela}", flush=True)
        # O que o botão Voltar do sistema faz daqui: o mesmo que a seta do
        # cabeçalho (a pilha diz), salvo se a tela indicou outro caminho.
        if voltar is _DA_PILHA:
            voltar = ctx._para_onde_voltar(ctx.nav_stack[-1][0] if ctx.nav_stack else None)
        ctx.estado["voltar"] = voltar
        # Como montar esta tela de novo quando ela não vem da pilha (entrada, bloqueio por
        # digital): é o que a troca de idioma chama para a tela aberta mudar de língua.
        ctx.estado["refazer_tela"] = refazer

    # Diálogo de confirmação do app inteiro: components/form.confirmar_acao
    # (o main só repassa; a mesma função serve ao formulário de ave).

    # O que o resto do app chama desta parte.
    ctx._email_verificado = _email_verificado
    ctx._mostrar_nome = _mostrar_nome
    ctx._na_sessao = _na_sessao
    ctx._plantel = _plantel
    ctx._set = _set
