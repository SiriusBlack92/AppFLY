# ============================================================
# components/diagnostics_dialog.py — Diagnóstico (menu Conta)
# ------------------------------------------------------------
# No formato do app modelo: diálogo escuro, aberto do menu Conta — ou
# do link da tela de entrada, quando o erro aconteceu antes de entrar.
# Mostra o que o app estava fazendo agora e os erros registrados; o
# criador copia ou compartilha o relatório com o suporte. Os registros
# vêm de services/diagnostico.py.
# ============================================================
import asyncio

import flet as ft
from config import APP_NAME, APP_VERSION, COLOR_ERROR, COLOR_SURFACE, COLOR_WHITE
from services import diagnostico
from services.i18n import t

_AVISO = (
    "Confira antes de compartilhar. O relatório traz a tela, a ação e o "
    "erro — nunca a sua senha nem os dados do seu plantel."
)
_TOQUE_FORA = "#9CA3AF"  # textos secundários do diálogo escuro


async def _copiar(page, texto: str) -> None:
    # O serviço fica guardado na página (como no app modelo): um só
    # Clipboard serve a todas as vezes que o criador copiar.
    clipboard = getattr(page, "_appfly_clipboard", None)
    if clipboard is None:
        clipboard = ft.Clipboard()
        page.services.append(clipboard)
        page._appfly_clipboard = clipboard
    await asyncio.wait_for(clipboard.set(texto), timeout=6)


async def _compartilhar(texto: str) -> None:
    await ft.Share().share_text(texto, title=t("Diagnóstico do AppFLY"))


def _linha(rotulo: str, valor) -> ft.Text:
    return ft.Text(f"{rotulo}: {valor or '—'}", size=12, color="#E5E7EB", selectable=True)


def _secao(titulo: str) -> ft.Text:
    return ft.Text(titulo, size=14, color=COLOR_WHITE, weight=ft.FontWeight.BOLD)


def _erro_registrado(item: dict) -> ft.Container:
    """Um erro da lista: onde o app estava, qual foi, quando e — dobrado —
    por onde ele passou."""
    onde = " › ".join(p for p in (item.get("tela"), item.get("acao")) if p) or t("Sem tela registrada")
    quando = f"Quando: {diagnostico.quando(item.get('quando') or 0)}"
    vezes = item.get("vezes", 1)
    if vezes > 1:
        quando += t(" · repetiu {vezes}×", vezes=vezes)
    blocos = [
        ft.Text(onde, size=13, color=COLOR_WHITE, weight=ft.FontWeight.W_600, selectable=True),
        ft.Text(
            f"{
                item.get(
                    'tipo',
                    t(
                        'Erro',
                    ),
                )
            }: {item.get('mensagem', '')}",
            size=12,
            color="#FCA5A5",
            selectable=True,
        ),
        ft.Text(quando, size=12, color=_TOQUE_FORA),
    ]
    rastro = item.get("rastro") or []
    if rastro:
        blocos.append(
            ft.ExpansionTile(
                title=ft.Text(t("Por onde passou"), size=12, color=_TOQUE_FORA),
                controls=[ft.Text("\n".join(rastro), size=11, color="#E5E7EB", selectable=True)],
                dense=True,
                tile_padding=0,
                icon_color=_TOQUE_FORA,
                collapsed_icon_color=_TOQUE_FORA,
            )
        )
    return ft.Container(padding=ft.padding.only(top=8), content=ft.Column(blocos, spacing=2, tight=True))


def open_diagnostico(page, ao_limpar=None):
    """Abre o diálogo do Diagnóstico. `ao_limpar` é chamado depois de
    apagar os registros (o menu Conta atualiza a quantidade)."""
    estado = {"aberto": True}
    notice = ft.Text(t(_AVISO), size=12, color="#D1D5DB")
    body = ft.Column(tight=True, spacing=6)
    copy_button = ft.TextButton(t("Copiar relatório"))
    share_button = ft.TextButton(t("Compartilhar"), icon=ft.Icons.SHARE_OUTLINED)
    clear_button = ft.TextButton(
        t("Apagar registros"), icon=ft.Icons.DELETE_OUTLINE, style=ft.ButtonStyle(color=COLOR_ERROR)
    )

    def aberto():
        return estado["aberto"]

    def fechar(event=None):
        estado["aberto"] = False
        page.close(dialog)

    def dismissed(event=None):
        # Tocou fora: o diálogo já não está na tela, mas um toque que
        # estava a caminho ainda pode chegar.
        estado["aberto"] = False

    def montar():
        """Monta o conteúdo com o que há agora."""
        acao, tela_agora = diagnostico.contexto()
        erros = diagnostico.erros()
        try:
            sincronia = diagnostico.situacao()
        except Exception:
            sincronia = t("indisponível")  # o relatório diz o que sabe; o resto não é falha nova
        blocos = [
            _secao(t("Agora")),
            _linha(t("Tela aberta"), tela_agora),
            _linha(t("Ação em curso"), acao),
            _linha(t("Versão"), f"{APP_NAME} {APP_VERSION}"),
            _linha(t("Sincronização"), sincronia),
            _secao(t("Erros registrados — {a0}", a0=len(erros)) if erros else t("Sem erros")),
        ]
        if erros:
            blocos.append(ft.Text(t("Do mais recente ao mais antigo"), size=12, color=_TOQUE_FORA))
            for item in erros:
                blocos.append(_erro_registrado(item))
        else:
            blocos.append(
                ft.Text(t("Nenhum erro registrado desde a última limpeza."), size=12, color="#E5E7EB", selectable=True)
            )
        body.controls = blocos
        clear_button.visible = bool(erros) and ao_limpar is not None

    async def copy(event=None):
        if not aberto():
            return
        try:
            await _copiar(page, diagnostico.relatorio())
            if aberto():
                notice.value = t("Relatório copiado. Cole na conversa com o suporte.")
        except Exception as error:
            diagnostico.erro(error, "copiar o diagnóstico")
            if aberto():
                notice.value = t("Não foi possível copiar. Selecione o texto acima e copie.")
        if aberto():
            page.update()

    async def share(event=None):
        if not aberto():
            return
        try:
            await _compartilhar(diagnostico.relatorio())
        except Exception as error:
            diagnostico.erro(error, "compartilhar o diagnóstico")
            if aberto():
                notice.value = t("Não foi possível compartilhar. Tente de novo.")
        if aberto():
            page.update()

    def limpar_registros(event=None):
        diagnostico.limpar()
        if ao_limpar:
            ao_limpar()
        montar()
        notice.value = t("Registros apagados.")
        page.update()

    copy_button.on_click = copy
    share_button.on_click = share
    clear_button.on_click = limpar_registros
    montar()
    dialog = ft.AlertDialog(
        title=ft.Text(t("Diagnóstico"), color=COLOR_WHITE),
        bgcolor=COLOR_SURFACE,
        scrollable=True,
        on_dismiss=dismissed,
        content=ft.Container(
            width=300,
            content=ft.Column(
                [
                    notice,
                    body,
                    ft.Row([share_button, clear_button], wrap=True, spacing=4),
                ],
                tight=True,
                spacing=12,
            ),
        ),
        actions=[copy_button, ft.TextButton(t("Fechar"), on_click=fechar)],
    )
    page.open(dialog)
    return dialog
