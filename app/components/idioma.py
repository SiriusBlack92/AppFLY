# ============================================================
# components/idioma.py — Escolha do idioma (bandeiras)
# ------------------------------------------------------------
# O mesmo recurso do site: a bandeira do idioma em uso, num botão; um
# toque abre a lista dos idiomas do app, cada um com a bandeira e o nome
# escrito no próprio idioma. Escolher troca na hora — toda tela é montada
# de novo quando abre, e o main.py registra aqui o que fazer depois da
# troca (remontar a tela aberta). A escolha fica guardada no aparelho
# (services/i18n.py) e vai para o servidor no cabeçalho Accept-Language.
# ============================================================
import flet as ft
from config import COLOR_SURFACE, COLOR_TEXT_ON_DARK_SOFT, COLOR_WHITE
from services import i18n
from services.i18n import t

# O que fazer depois de trocar o idioma (registrado pelo main.py): remonta a tela aberta.
_ao_trocar = {"funcao": None}


def set_ao_trocar(funcao) -> None:
    _ao_trocar["funcao"] = funcao


def bandeira(codigo: str, largura: int = 26) -> ft.Image:
    """A bandeira do idioma, nas proporções 3:2."""
    return ft.Image(
        src=i18n.bandeira_de(codigo),
        width=largura,
        height=round(largura * 2 / 3),
        fit=ft.BoxFit.COVER,
        border_radius=3,
    )


def trocar_idioma(page, codigo: str) -> bool:
    """Guarda a escolha e avisa o app para remontar a tela aberta. Devolve False se nada mudou."""
    if codigo == i18n.idioma_ativo() or not i18n.definir_idioma(codigo):
        return False
    i18n.gravar_idioma(codigo)
    # Os componentes nativos (o calendário) passam a vir no idioma escolhido.
    idioma, pais = i18n.locale_de(codigo)
    page.locale_configuration = ft.LocaleConfiguration(
        supported_locales=[ft.Locale(*i18n.locale_de(dados[0])) for dados in i18n.IDIOMAS],
        current_locale=ft.Locale(idioma, pais),
    )
    page.update()
    if _ao_trocar["funcao"]:
        _ao_trocar["funcao"]()
    return True


def _opcao(codigo: str, atual: str, ao_escolher) -> ft.Container:
    """Uma linha da lista: bandeira, nome do idioma e a marca do idioma em uso."""
    em_uso = codigo == atual
    # O diálogo é preto: o idioma em uso fica sobre um véu branco, com a marca branca.
    return ft.Container(
        ink=True,
        border_radius=10,
        bgcolor="#1AFFFFFF" if em_uso else None,
        padding=ft.padding.symmetric(horizontal=12, vertical=10),
        border=ft.border.all(1, COLOR_WHITE) if em_uso else None,
        on_click=lambda e, c=codigo: ao_escolher(c),
        content=ft.Row(
            [
                bandeira(codigo, 30),
                ft.Text(
                    i18n.nome_do_idioma(codigo),
                    size=14.5,
                    weight=ft.FontWeight.W_700 if em_uso else ft.FontWeight.W_500,
                    color=COLOR_WHITE,
                    expand=True,
                ),
                ft.Icon(ft.Icons.CHECK_CIRCLE, size=18, color=COLOR_WHITE) if em_uso else ft.Container(width=18),
            ],
            spacing=12,
        ),
    )


def abrir_seletor(page) -> None:
    """Diálogo com os idiomas do app: a bandeira e o nome de cada um."""
    atual = i18n.idioma_ativo()

    def escolher(codigo):
        page.close(dlg)
        trocar_idioma(page, codigo)

    dlg = ft.AlertDialog(
        modal=False,
        title=ft.Text(t("Idioma"), color=COLOR_WHITE, weight=ft.FontWeight.BOLD),
        bgcolor=COLOR_SURFACE,
        content=ft.Container(
            width=280,
            content=ft.Column([_opcao(dados[0], atual, escolher) for dados in i18n.IDIOMAS], spacing=4, tight=True),
        ),
    )
    page.open(dlg)


def botao_idioma(page) -> ft.Container:
    """O botão: a bandeira do idioma em uso; um toque abre a lista de idiomas."""
    return ft.Container(
        ink=True,
        border_radius=6,
        padding=ft.padding.all(3),
        tooltip=t("Idioma"),
        on_click=lambda e: abrir_seletor(page),
        content=bandeira(i18n.idioma_ativo()),
    )


def bandeiras_do_idioma(ao_escolher) -> ft.Column:
    """A escolha de idioma para dentro do menu Conta: o título e as bandeiras lado a lado."""
    atual = i18n.idioma_ativo()
    return ft.Column(
        [
            ft.Row(
                [
                    ft.Icon(ft.Icons.LANGUAGE, size=19, color="#D4D4D8"),
                    ft.Text(
                        t("Idioma"),
                        size=14,
                        color=COLOR_WHITE,
                        weight=ft.FontWeight.W_600,
                        expand=True,
                    ),
                    ft.Text(i18n.nome_do_idioma(atual), size=12, color=COLOR_TEXT_ON_DARK_SOFT),
                ],
                spacing=12,
            ),
            ft.Row(
                [
                    ft.Container(
                        ink=True,
                        border_radius=8,
                        padding=ft.padding.all(3),
                        border=ft.border.all(2, COLOR_WHITE) if dados[0] == atual else None,
                        tooltip=i18n.nome_do_idioma(dados[0]),
                        on_click=lambda e, c=dados[0]: ao_escolher(c),
                        content=bandeira(dados[0]),
                    )
                    for dados in i18n.IDIOMAS
                ],
                spacing=4,
            ),
        ],
        spacing=6,
        tight=True,
    )
