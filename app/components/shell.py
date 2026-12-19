# ============================================================
# components/shell.py — Cabeçalho e barra de navegação compartilhados
# ============================================================
# Todas as telas usam: linha superior fixa (inicial do criador +
# saudação + status de sincronização) e barra de navegação inferior
# (Painel / Aves / Reprodução / Consulta / Conta).
# O main.py registra os callbacks de navegação uma única vez.
import time

import flet as ft
from config import (
    COLOR_ERROR,
    COLOR_PRETO,
    COLOR_SNACK_ERROR,
    COLOR_SUCCESS,
    COLOR_SURFACE,
    COLOR_SURFACE_LIGHT,
    COLOR_TEXT_LIGHT,
    COLOR_TEXT_ON_DARK,
    COLOR_TEXT_ON_DARK_SOFT,
    COLOR_WHITE,
    COOKIES_URL,
    PRIVACY_URL,
    TERMOS_URL,
)
from services import i18n, ui
from services.i18n import t

from components import idioma

# preenchido pelo main.py
DISPLAY_NAME = {"nome": ""}
_EMAIL = ""
_nav = {"on_painel": None, "on_aves": None, "on_reproducao": None, "on_consulta": None, "on_logout": None}
_conta = {
    "perfil": None,
    "sincronizar": None,
    "senha": None,
    "excluir": None,
    "verificar": None,
    "substituidos": None,
    "recusados": None,
    "bloqueio": None,
    "diagnostico": None,
}
# Situação da conta que muda o menu: e-mail ainda não confirmado, bloqueio
# por digital ligado, quantidades de versões substituídas e de registros
# recusados pelo servidor (as duas últimas só aparecem quando existem).
_extra = {"email_verificado": True, "bloqueio": False, "substituidos": 0, "recusados": 0}

# Chip de status da tela ATIVA (o app_header registra a cada montagem;
# o worker de sincronização atualiza quando Online/Offline muda).
_status_chip = {"dot": None, "text": None, "page": None}


def status_text(online: bool, pend: int = 0) -> str:
    if pend:
        base = t("Online") if online else t("Offline")
        return t("{base} · {pend} pendente(s)", base=base, pend=pend)
    return t("Online") if online else t("Offline")


def refresh_status():
    """Repinta o chip Online/Offline da tela aberta agora."""
    from services import app_state

    page = _status_chip["page"]
    if page is not None:
        ui.post(page, _refresh_status, app_state.snapshot())


def _refresh_status(status):
    dot, text = _status_chip["dot"], _status_chip["text"]
    if dot is None or text is None:
        return
    try:
        dot.bgcolor = COLOR_SUCCESS if status["online"] else COLOR_ERROR
        text.value = status_text(status["online"], status["pending"])
        dot.update()
        text.update()
    except Exception:
        pass  # chip de tela antiga, já desmontada: nada mais a repintar


def set_session(nome: str):
    DISPLAY_NAME["nome"] = nome.split()[0] if nome else ""


def set_nav_callbacks(on_painel, on_aves, on_reproducao, on_consulta, on_logout):
    _nav["on_painel"] = on_painel
    _nav["on_aves"] = on_aves
    _nav["on_reproducao"] = on_reproducao
    _nav["on_consulta"] = on_consulta
    _nav["on_logout"] = on_logout


def set_account_callbacks(
    perfil=None,
    sincronizar=None,
    senha=None,
    excluir=None,
    verificar=None,
    substituidos=None,
    recusados=None,
    bloqueio=None,
    diagnostico=None,
):
    _conta["perfil"] = perfil
    _conta["sincronizar"] = sincronizar
    _conta["senha"] = senha
    _conta["excluir"] = excluir
    _conta["verificar"] = verificar
    _conta["substituidos"] = substituidos
    _conta["recusados"] = recusados
    _conta["bloqueio"] = bloqueio
    _conta["diagnostico"] = diagnostico


def set_account_state(email_verificado=None, bloqueio=None, substituidos=None, recusados=None):
    """Atualiza a situação da conta mostrada no menu Conta."""
    if email_verificado is not None:
        _extra["email_verificado"] = bool(email_verificado)
    if bloqueio is not None:
        _extra["bloqueio"] = bool(bloqueio)
    if substituidos is not None:
        _extra["substituidos"] = int(substituidos)
    if recusados is not None:
        _extra["recusados"] = int(recusados)


def _nome_do_criador() -> str:
    """O primeiro nome da sessão; sem nome carregado, “Criador”."""
    return DISPLAY_NAME["nome"] or t("Criador")


def _avatar_box() -> ft.Container:
    """Quadrado branco com a inicial do criador (não há foto de conta)."""
    return ft.Container(
        width=36,
        height=36,
        border_radius=10,
        # Sobre o preto do cabeçalho o destaque é o branco: é ele quem marca a inicial.
        bgcolor=COLOR_WHITE,
        content=ft.Text(
            (DISPLAY_NAME["nome"] or "C")[:1].upper(), size=17, weight=ft.FontWeight.BOLD, color=COLOR_PRETO
        ),
        alignment=ft.alignment.center,
    )


def app_header(page: ft.Page, subtitle_content=None, on_voltar=None):
    """Cabeçalho padrão: inicial + saudação + status na primeira linha;
    a segunda linha (subtitle_content) é específica de cada tela.
    Com on_voltar, a inicial dá lugar à seta de voltar: é uma tela de aba
    (Consulta) aberta por cima de outra (ficha da ave)."""
    from services import app_state

    status = app_state.snapshot()

    status_dot = ft.Container(
        width=8, height=8, border_radius=4, bgcolor=COLOR_SUCCESS if status["online"] else COLOR_ERROR
    )
    status_label = ft.Text(
        status_text(status["online"], status["pending"]),
        size=12,
        weight=ft.FontWeight.W_600,
        color=COLOR_TEXT_ON_DARK_SOFT,
    )

    # registra para o worker repintar quando a conectividade mudar
    _status_chip["page"] = page
    _status_chip["dot"] = status_dot
    _status_chip["text"] = status_label

    avatar_box = _avatar_box()
    if on_voltar:
        avatar_box = ft.Container(
            width=40,
            height=40,
            border_radius=12,
            ink=True,
            on_click=lambda e: on_voltar(),
            content=ft.Icon(ft.Icons.ARROW_BACK, color=COLOR_WHITE, size=22),
            alignment=ft.alignment.center,
        )

    linha_topo = ft.Row(
        controls=[
            avatar_box,
            ft.Row(
                controls=[
                    ft.Text(
                        t("Olá, {a0}", a0=_nome_do_criador()), size=17, weight=ft.FontWeight.BOLD, color=COLOR_WHITE
                    ),
                    ft.Row(controls=[status_dot, status_label], spacing=6),
                ],
                spacing=10,
            ),
        ],
        spacing=12,
    )

    col = ft.Column(spacing=12, controls=[linha_topo])
    if subtitle_content is not None:
        col.controls.append(subtitle_content)

    return ft.Container(
        bgcolor=COLOR_SURFACE,
        padding=ft.padding.only(left=20, right=20, top=36, bottom=16),
        content=col,
    ), avatar_box


def section_header(page: ft.Page, title: str, subtitle: str = "", on_back=None):
    """Cabeçalho das telas empilhadas (cadastro, ficha): seta de voltar +
    título, no mesmo preto do cabeçalho padrão."""
    titulo = ft.Column(
        controls=[
            ft.Text(
                title,
                size=18,
                weight=ft.FontWeight.BOLD,
                color=COLOR_WHITE,
                max_lines=1,
                overflow=ft.TextOverflow.ELLIPSIS,
            ),
        ]
        + (
            [ft.Text(subtitle, size=12, color="#A1A1AA", max_lines=1, overflow=ft.TextOverflow.ELLIPSIS)]
            if subtitle
            else []
        ),
        spacing=1,
        expand=True,
    )
    return ft.Container(
        bgcolor=COLOR_SURFACE,
        padding=ft.padding.only(left=8, right=20, top=36, bottom=16),
        content=ft.Row(
            controls=[
                ft.Container(
                    width=40,
                    height=40,
                    border_radius=12,
                    ink=True,
                    on_click=lambda e: on_back() if on_back else None,
                    content=ft.Icon(ft.Icons.ARROW_BACK, color=COLOR_WHITE, size=22),
                    alignment=ft.alignment.center,
                ),
                titulo,
            ],
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )


# ----------------------------------------------------------
# Links externos
# ----------------------------------------------------------


def abrir_url(page, url):
    """Entrega o destino ao aplicativo externo e oferece alternativa em falhas."""
    if not isinstance(url, str) or not url.startswith(("https://", "http://")):
        page.open(ft.SnackBar(content=ft.Text(t("Este link não está disponível."))))
        return

    def falha():
        async def copiar(e):
            try:
                await ft.Clipboard().set(url)
                page.open(ft.SnackBar(content=ft.Text(t("Link copiado."))))
            except Exception as err:
                # Sem área de transferência o criador copia à mão (o diálogo
                # mostra o endereço), mas o suporte fica sabendo do porquê.
                from services import diagnostico

                diagnostico.erro(err, "copiar o link")
                page.open(ft.SnackBar(content=ft.Text(t("Selecione o endereço abaixo para copiar."))))

        page.open(
            ft.AlertDialog(
                title=ft.Text(t("Não foi possível abrir o link")),
                content=ft.Column(
                    [
                        ft.Text(t("Copie o endereço e abra no navegador.")),
                        ft.Text(url, selectable=True, size=12),
                    ],
                    tight=True,
                ),
                actions=[ft.TextButton(t("Copiar link"), on_click=copiar)],
            )
        )

    async def _abrir():
        try:
            await ft.UrlLauncher().launch_url(url, mode=ft.LaunchMode.EXTERNAL_APPLICATION)
        except Exception as err:
            print(f"[LINK] abertura externa: {type(err).__name__}", flush=True)
            falha()

    try:
        page.run_task(_abrir)
    except Exception as err:
        print(f"[LINK] agendamento: {type(err).__name__}", flush=True)
        falha()


# ----------------------------------------------------------
# Conta (diálogo compartilhado)
# ----------------------------------------------------------

_conta_holder = {"dlg": None}


def _conta_item(icon, texto, cor, on_click):
    return ft.Container(
        ink=True,
        border_radius=10,
        padding=ft.padding.symmetric(horizontal=12, vertical=11),
        on_click=on_click,
        content=ft.Row(
            [
                ft.Icon(icon, size=19, color=cor),
                ft.Text(texto, size=14, color=COLOR_TEXT_ON_DARK, weight=ft.FontWeight.W_600),
            ],
            spacing=12,
        ),
    )


def _status_line() -> ft.Text:
    from services import app_state

    st = app_state.snapshot()
    texto = status_text(st["online"], st["pending"])
    if st["last_sync_at"]:
        hora = time.strftime(i18n.formato_de_hora_curta(), time.localtime(st["last_sync_at"]))
        texto += t(" · sincronizado {hora}", hora=hora)
    return ft.Text(texto, size=12, color=COLOR_TEXT_ON_DARK_SOFT)


def _linha_bloqueio() -> ft.Container:
    """Liga/desliga pedir a digital ao abrir o app."""
    chave = ft.Switch(
        value=_extra["bloqueio"],
        # No diálogo preto o preto sumiria: trilho branco, com o polegar preto.
        active_color=COLOR_PRETO,
        active_track_color=COLOR_WHITE,
        scale=0.85,
        on_change=lambda e: _conta["bloqueio"](bool(e.control.value)),
    )
    return ft.Container(
        padding=ft.padding.symmetric(horizontal=12, vertical=6),
        content=ft.Row(
            [
                ft.Icon(ft.Icons.FINGERPRINT, size=19, color="#D4D4D8"),
                ft.Text(
                    t(
                        "Pedir digital ao abrir",
                    ),
                    size=14,
                    color=COLOR_TEXT_ON_DARK,
                    weight=ft.FontWeight.W_600,
                    expand=True,
                ),
                chave,
            ],
            spacing=12,
        ),
    )


def open_account(page: ft.Page):
    """Modal Conta: perfil, sincronização, senha, privacidade, exclusão e sair."""
    from services import biometria

    def close():
        if _conta_holder["dlg"]:
            page.close(_conta_holder["dlg"])

    def _disparar(acao):
        def _run(e):
            close()
            if _conta[acao]:
                _conta[acao]()

        return _run

    def _escolher_idioma(codigo):
        # Fecha o menu e troca: quem registrou o que fazer depois da troca (main.py) remonta a tela.
        close()
        idioma.trocar_idioma(page, codigo)

    divisor = ft.Divider(height=1, color=COLOR_SURFACE_LIGHT)
    menu = [
        ft.Text(shell_email(), size=12.5, color="#D4D4D8", max_lines=1, overflow=ft.TextOverflow.ELLIPSIS),
        _status_line(),
        ft.Container(height=6),
        idioma.bandeiras_do_idioma(_escolher_idioma),
        ft.Container(height=4),
    ]
    if not _extra["email_verificado"] and _conta["verificar"]:
        menu.append(
            _conta_item(ft.Icons.MARK_EMAIL_UNREAD_OUTLINED, t("Verificar e-mail"), "#FCD34D", _disparar("verificar"))
        )
    menu.append(_conta_item(ft.Icons.ACCOUNT_CIRCLE, t("Perfil do criador"), "#D4D4D8", _disparar("perfil")))
    menu.append(_conta_item(ft.Icons.SYNC, t("Sincronizar agora"), "#D4D4D8", _disparar("sincronizar")))
    if _extra["substituidos"] and _conta["substituidos"]:
        menu.append(
            _conta_item(
                ft.Icons.HISTORY,
                t("Alterações substituídas ({a0})", a0=_extra["substituidos"]),
                "#FCD34D",
                _disparar("substituidos"),
            )
        )
    if _extra["recusados"] and _conta["recusados"]:
        menu.append(
            _conta_item(
                ft.Icons.SYNC_PROBLEM,
                t("Registros não aceitos ({a0})", a0=_extra["recusados"]),
                "#FCA5A5",
                _disparar("recusados"),
            )
        )
    menu += [
        divisor,
        _conta_item(ft.Icons.KEY, t("Alterar senha"), "#D4D4D8", _disparar("senha")),
    ]
    if _conta["diagnostico"]:
        from services import diagnostico

        registrados = len(diagnostico.erros())
        rotulo = t("Diagnóstico ({registrados} erro(s))", registrados=registrados) if registrados else t("Diagnóstico")
        menu.append(_conta_item(ft.Icons.BUG_REPORT_OUTLINED, rotulo, "#FBBF24", _disparar("diagnostico")))
    if _conta["bloqueio"] and biometria.disponivel():
        menu.append(_linha_bloqueio())
    menu += [
        divisor,
        # Os documentos do site, abertos no idioma do app.
        _conta_item(
            ft.Icons.GAVEL_OUTLINED,
            t("Termos de Uso"),
            "#93C5FD",
            lambda e: (close(), abrir_url(page, i18n.pagina_no_idioma(TERMOS_URL))),
        ),
        _conta_item(
            ft.Icons.PRIVACY_TIP_OUTLINED,
            t("Política de Privacidade"),
            "#93C5FD",
            lambda e: (close(), abrir_url(page, i18n.pagina_no_idioma(PRIVACY_URL))),
        ),
        _conta_item(
            ft.Icons.COOKIE_OUTLINED,
            t("Política de Cookies"),
            "#93C5FD",
            lambda e: (close(), abrir_url(page, i18n.pagina_no_idioma(COOKIES_URL))),
        ),
        _conta_item(ft.Icons.DELETE_FOREVER_OUTLINED, t("Excluir conta e dados"), COLOR_ERROR, _disparar("excluir")),
        divisor,
        _conta_item(ft.Icons.LOGOUT, t("Sair"), COLOR_ERROR, lambda e: (close(), _nav["on_logout"](e))),
    ]

    # O menu cresce com a situação da conta; em tela baixa ele rola.
    altura = min(76 + 46 * len(menu), max(280, (getattr(page, "height", 0) or 844) - 280))
    dlg = ft.AlertDialog(
        modal=False,
        title=ft.Text(t("Conta"), color=COLOR_WHITE, weight=ft.FontWeight.BOLD),
        bgcolor=COLOR_SURFACE,
        content=ft.Container(
            width=300,
            height=altura,
            content=ft.Column(menu, spacing=2, tight=True, scroll=ft.ScrollMode.AUTO),
        ),
    )
    _conta_holder["dlg"] = dlg
    page.open(dlg)


def set_account_email(email: str):
    global _EMAIL
    _EMAIL = email or ""


def shell_email() -> str:
    return _EMAIL or t("Sua conta")


# ----------------------------------------------------------
# Barra de navegação inferior
# ----------------------------------------------------------


def bottom_nav(page: ft.Page, selected: int = 0):
    """Barra de navegação inferior customizada: compacta (ícones + rótulos
    rentes), sem o espaçamento superior do componente nativo."""
    itens = [
        (ft.Icons.HOME_OUTLINED, ft.Icons.HOME, t("Painel"), 0),
        (ft.Icons.PETS_OUTLINED, ft.Icons.PETS, t("Aves"), 1),
        (ft.Icons.FAVORITE_BORDER, ft.Icons.FAVORITE, t("Reprodução"), 2),
        (ft.Icons.ACCOUNT_TREE_OUTLINED, ft.Icons.ACCOUNT_TREE, t("Consulta"), 3),
        (ft.Icons.PERSON_OUTLINE, ft.Icons.PERSON, t("Conta"), 4),
    ]
    _callbacks = ("on_painel", "on_aves", "on_reproducao", "on_consulta")

    def _mostrar_erro(origem, err):
        import traceback

        from services import diagnostico

        detalhe = "".join(traceback.format_exception_only(type(err), err)).strip()
        diagnostico.erro(err, "navegação")
        print(f"[NAV] erro em {origem}: {traceback.format_exc()}", flush=True)
        try:
            page.open(
                ft.SnackBar(
                    content=ft.Text(f"{origem}: {detalhe}", color=COLOR_WHITE), bgcolor=COLOR_SNACK_ERROR, duration=8000
                )
            )
        except Exception:
            pass

    def _nav_to(idx):
        if idx == 4:
            open_account(page)
            return
        cb = _nav[_callbacks[idx]]
        if cb:

            def _run():
                try:
                    cb()
                except Exception as err:
                    _mostrar_erro(t("Navegação"), err)

            ui.post(page, _run)

    def _item(icon_off, icon_on, label, idx):
        ativo = idx == selected
        cor = COLOR_PRETO if ativo else COLOR_TEXT_LIGHT
        return ft.Container(
            expand=True,
            ink=True,
            border_radius=10,
            on_click=lambda e, i=idx: _nav_to(i),
            content=ft.Column(
                controls=[
                    ft.Icon(icon_on if ativo else icon_off, size=20, color=cor),
                    ft.Text(label, size=9.5, weight=ft.FontWeight.W_700 if ativo else ft.FontWeight.W_500, color=cor),
                ],
                spacing=2,
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                tight=True,
            ),
        )

    barra = ft.Container(
        height=54,
        bgcolor="#E4E4E7",
        padding=ft.padding.symmetric(horizontal=4, vertical=4),
        content=ft.Row(
            controls=[_item(*it) for it in itens],
            spacing=0,
        ),
    )

    # respiro inferior: mantém os ícones fora dos botões do aparelho
    return ft.Column(
        controls=[barra, ft.Container(height=46, bgcolor="#E4E4E7")],
        spacing=0,
    )
