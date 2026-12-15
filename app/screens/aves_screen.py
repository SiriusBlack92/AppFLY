# ============================================================
# screens/aves_screen.py — Lista de aves
# ------------------------------------------------------------
# Busca por anilha, nome ou cor e filtros em pílula (Todas, Ativas,
# Inativas, Machos, Fêmeas, Filhotes do ano). A lista entra de 40 em
# 40 para ficar leve com plantel grande e se repinta sozinha quando
# os dados mudam.
#   • on_nova()            — formulário de ave nova;
#   • on_abrir(ave_id)     — ficha da ave.
# ============================================================
from datetime import date

import flet as ft
from components import shell
from components.bird_card import bird_card
from components.form import BotaoPrimario, acompanhar, vazio
from components.pill_filter import filtros_pill
from config import COLOR_BG, COLOR_SURFACE, COLOR_TEXT_LIGHT, COLOR_VIOLET, COLOR_WHITE
from services import domain

FILTROS = [
    ("TODAS", "Todas"),
    ("ATIVAS", "Ativas"),
    ("INATIVAS", "Inativas"),
    ("MACHOS", "Machos"),
    ("FEMEAS", "Fêmeas"),
    ("FILHOTES", "Filhotes"),
]
PAGINA = 40


def AvesScreen(page: ft.Page, store, on_nova, on_abrir) -> ft.Column:
    estado = {"texto": "", "filtro": "TODAS", "limite": PAGINA}
    ano = date.today().year

    busca = ft.TextField(
        hint_text="Buscar por anilha, nome ou cor",
        prefix_icon=ft.Icons.SEARCH,
        border=ft.border.all(1, "#4B5563"),
        border_radius=12,
        bgcolor="#374151",
        focused_border_color=COLOR_VIOLET,
        content_padding=ft.padding.symmetric(horizontal=14, vertical=6),
        text_style=ft.TextStyle(color=COLOR_WHITE, size=14),
        cursor_color=COLOR_VIOLET,
        autocorrect=False,
    )
    header, _avatar = shell.app_header(page, subtitle_content=busca)

    lista = ft.Column(spacing=4, scroll=ft.ScrollMode.AUTO, expand=True)
    contador = ft.Text("", size=12.5, color=COLOR_TEXT_LIGHT)
    botao_nova = BotaoPrimario("Nova ave", lambda e: on_nova())

    def _pintar(*_):
        try:
            aves = store.aves()
        except Exception as err:
            print(f"[AVES] leitura do plantel: {type(err).__name__}", flush=True)
            return
        achadas = domain.ordenar_aves(domain.filtrar_aves(aves, estado["texto"], estado["filtro"], ano))
        visiveis = achadas[: estado["limite"]]
        sufixo = f" · nascidos em {ano}" if estado["filtro"] == "FILHOTES" else ""
        contador.value = f"{len(achadas)} ave(s){sufixo}" if achadas else ""
        if achadas:
            controles = [bird_card(ave, on_tap=lambda a: on_abrir(a["id"])) for ave in visiveis]
        else:
            controles = [
                ft.Container(
                    padding=ft.padding.only(top=40, left=24, right=24),
                    content=vazio(
                        ft.Icons.SEARCH_OFF if estado["texto"] else ft.Icons.PETS_OUTLINED,
                        "Nenhuma ave encontrada" if estado["texto"] else "Nenhuma ave neste filtro",
                        "Tente outra busca ou outro filtro."
                        if estado["texto"]
                        else "Toque em “Nova ave” para cadastrar.",
                    ),
                )
            ]
        if len(achadas) > len(visiveis):
            restam = len(achadas) - len(visiveis)

            def _mais(e):
                estado["limite"] += PAGINA
                _pintar()

            controles.append(
                ft.Container(
                    padding=ft.padding.symmetric(horizontal=16),
                    content=ft.Container(
                        height=44,
                        border_radius=12,
                        bgcolor=COLOR_WHITE,
                        border=ft.border.all(1, "#E5E7EB"),
                        ink=True,
                        on_click=_mais,
                        alignment=ft.alignment.center,
                        content=ft.Text(
                            f"Mostrar mais ({restam} restantes)",
                            size=13,
                            weight=ft.FontWeight.W_600,
                            color=COLOR_VIOLET,
                        ),
                    ),
                )
            )
        controles.append(ft.Container(height=20))
        lista.controls = controles
        page.update()

    def _ao_filtrar(chave):
        estado["filtro"] = chave
        estado["limite"] = PAGINA
        _pintar()

    pils, _selecionar = filtros_pill(FILTROS, "TODAS", _ao_filtrar)

    def _buscar(e):
        estado["texto"] = busca.value or ""
        estado["limite"] = PAGINA
        _pintar()

    busca.on_change = _buscar

    tela = ft.Column(
        spacing=0,
        expand=True,
        controls=[
            ft.Container(
                bgcolor=COLOR_SURFACE,
                content=ft.Column(
                    spacing=10,
                    controls=[
                        header,
                        ft.Container(padding=ft.padding.only(left=16, right=16, bottom=14), content=pils),
                    ],
                ),
            ),
            ft.Container(bgcolor=COLOR_BG, padding=ft.padding.only(left=20, right=20, top=12), content=contador),
            ft.Container(expand=True, bgcolor=COLOR_BG, content=lista),
            ft.Container(
                bgcolor=COLOR_BG,
                padding=ft.padding.only(left=16, right=16, top=8, bottom=10),
                content=botao_nova.controle,
            ),
            shell.bottom_nav(page, selected=1),
        ],
    )
    acompanhar(page, tela, _pintar)
    _pintar()
    return tela
