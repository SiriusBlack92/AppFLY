# ============================================================
# components/mating_card.py — Card de acasalamento (padrão Spectrum)
# ------------------------------------------------------------
# Mesmo desenho do card de ave: faixa lateral (âmbar, cor da Reprodução),
# gaiola em destaque, o casal na linha de dados e a pílula com a última
# etapa alcançada.
# ============================================================
import flet as ft

from config import COLOR_SUCCESS, COLOR_TEXT, COLOR_TEXT_LIGHT, COLOR_WHITE
from services import domain

COR_FAIXA = "#F59E0B"
COR_SEPARADOS = "#9CA3AF"


def _pilula_etapa(acasalamento: dict, filhos: int) -> ft.Container:
    etapa = domain.etapa_acasalamento(acasalamento, filhos)
    cor = COR_SEPARADOS if etapa == "Separados" else (
        COLOR_SUCCESS if "filhote" in etapa or etapa == "Nasceram" else COR_FAIXA)
    return ft.Container(
        content=ft.Text(etapa, size=10.5, color=COLOR_WHITE,
                        weight=ft.FontWeight.BOLD, max_lines=1),
        bgcolor=cor,
        padding=ft.padding.symmetric(horizontal=11, vertical=5),
        border_radius=ft.border_radius.all(20),
    )


def mating_card(acasalamento: dict, obter_ave, filhos: int = 0, on_tap=None,
                ao_lado=None) -> ft.Container:
    """Card de um acasalamento. ao_lado: controle extra (botão) na última
    linha."""
    macho = obter_ave(acasalamento.get("macho_id") or "")
    femea = obter_ave(acasalamento.get("femea_id") or "")
    casal = " × ".join(domain.anilha(ave) if ave else "—" for ave in (macho, femea))
    nomes = " · ".join(ave["nome"] for ave in (macho, femea) if ave and ave.get("nome"))
    segunda = " · ".join(p for p in (casal, nomes) if p)

    def _tocar(e):
        if on_tap:
            on_tap(acasalamento)

    coluna = ft.Column(
        controls=[
            ft.Text(domain.rotulo_gaiola(acasalamento),
                    size=15, weight=ft.FontWeight.BOLD, color=COLOR_TEXT, max_lines=1,
                    overflow=ft.TextOverflow.ELLIPSIS),
            *([ft.Text(segunda, size=12.5, color=COLOR_TEXT_LIGHT, max_lines=1,
                        overflow=ft.TextOverflow.ELLIPSIS)] if segunda else []),
        ],
        spacing=4,
        expand=True,
    )
    linha = ft.Row(
        controls=[
            ft.Container(width=5, height=48 if not segunda else 52, bgcolor=COR_FAIXA,
                         border_radius=ft.border_radius.all(4)),
            ft.Container(width=12),
            coluna,
            _pilula_etapa(acasalamento, filhos),
        ],
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=6,
    )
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
                on_click=_tocar,
                border_radius=ft.border_radius.all(14),
                content=ft.Column(controls=conteudo, spacing=4, tight=True),
            ),
        ),
    )
    return ft.Container(padding=ft.padding.symmetric(horizontal=16, vertical=5),
                        content=card)
