# ============================================================
# components/bird_card.py — Card de ave (padrão Spectrum)
# ------------------------------------------------------------
# Mesmo desenho do card de consulta do app modelo: faixa lateral na
# cor do sexo, nome em destaque, linha de dados e pílula de status.
# ============================================================
import flet as ft
from config import COLOR_SUCCESS, COLOR_TEXT, COLOR_TEXT_LIGHT, COLOR_WHITE, SEXO_CORES, SEXO_ROTULOS
from services import domain

_COR_SAIDA = "#9CA3AF"


def esqueleto_card(linha: ft.Row, ao_lado=None, ao_tocar=None) -> ft.Container:
    """A moldura comum dos cards (Card → Container com toque): a linha com
    faixa lateral, textos e pílula de status; `ao_lado` vai numa linha
    extra embaixo (botão da lista, por exemplo). Usado pelo card de ave e
    pelo de acasalamento, para os dois nunca divergirem."""
    conteudo = [linha]
    if ao_lado is not None:
        conteudo.append(ft.Container(height=10))
        conteudo.append(ao_lado)

    card = ft.Card(
        elevation=1,
        shape=ft.RoundedRectangleBorder(radius=14),
        content=ft.Container(
            border_radius=ft.border_radius.all(14),
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            content=ft.Container(
                padding=ft.padding.all(14),
                bgcolor=COLOR_WHITE,
                ink=True,
                on_click=ao_tocar,
                border_radius=ft.border_radius.all(14),
                content=ft.Column(controls=conteudo, spacing=4, tight=True),
            ),
        ),
    )
    return ft.Container(padding=ft.padding.symmetric(horizontal=16, vertical=5), content=card)


def _faixa_status(ave: dict) -> ft.Container:
    no_plantel = not ave.get("saida_tipo")
    return ft.Container(
        content=ft.Text(domain.status_ave(ave), size=10.5, color=COLOR_WHITE, weight=ft.FontWeight.BOLD, max_lines=1),
        bgcolor=COLOR_SUCCESS if no_plantel else _COR_SAIDA,
        padding=ft.padding.symmetric(horizontal=11, vertical=5),
        border_radius=ft.border_radius.all(20),
    )


def bird_card(ave: dict, on_tap=None, ao_lado=None) -> ft.Container:
    """Card de uma ave. ao_lado: controle extra (botão) na última linha."""
    cor = SEXO_CORES.get(ave.get("sexo"), "#9CA3AF")
    tem_nome = bool(ave.get("nome"))
    segunda = " · ".join(
        p
        for p in (
            domain.anilha(ave) if tem_nome else "",
            SEXO_ROTULOS.get(ave.get("sexo"), ""),
            ave.get("cor") or "",
        )
        if p
    )

    def _tocar(e):
        if on_tap:
            on_tap(ave)

    coluna = ft.Column(
        controls=[
            ft.Text(
                domain.nome_ave(ave),
                size=15,
                weight=ft.FontWeight.BOLD,
                color=COLOR_TEXT,
                max_lines=1,
                overflow=ft.TextOverflow.ELLIPSIS,
            ),
            *(
                [ft.Text(segunda, size=12.5, color=COLOR_TEXT_LIGHT, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS)]
                if segunda
                else []
            ),
        ],
        spacing=4,
        expand=True,
    )
    linha = ft.Row(
        controls=[
            ft.Container(width=5, height=48 if not segunda else 52, bgcolor=cor, border_radius=ft.border_radius.all(4)),
            ft.Container(width=12),
            coluna,
            _faixa_status(ave),
        ],
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=6,
    )
    return esqueleto_card(linha, ao_lado=ao_lado, ao_tocar=_tocar)
