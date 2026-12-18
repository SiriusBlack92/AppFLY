# ============================================================
# screens/reproducao_screen.py — Reprodução (acasalamentos do ano)
# ------------------------------------------------------------
# Lista dos acasalamentos do ano escolhido, com gaiola, casal e a última
# etapa alcançada; atalho para o cadastro e para a ficha de anotações em
# PDF, que o criador imprime e leva para a gaiola. A tela se repinta
# sozinha quando os dados mudam (edição ou sincronização).
# O main.py entrega:
#   • store                      — plantel da conta aberta;
#   • on_novo()                  — cadastro de acasalamento;
#   • on_abrir(registro_id)      — detalhe com a linha do tempo;
#   • on_gerar_ficha(ano)        — bytes da ficha de anotações do ano em PDF.
# ============================================================
from datetime import date

import flet as ft
from components import shell
from components.exportacao import abrir_exportacao
from components.form import BotaoPrimario, acompanhar, rodar_acao, vazio
from components.loading import snack_info
from components.mating_card import mating_card
from components.pickers import escolher_ano
from config import COLOR_BG, COLOR_SURFACE, COLOR_TEXT_LIGHT, COLOR_VIOLET, COLOR_WHITE
from services import diagnostico, domain, reproducao_pdf
from services.i18n import t

ANO_MINIMO = 1990


def _seta(icone, ao_tocar) -> ft.Control:
    return ft.Container(
        width=34,
        height=34,
        border_radius=10,
        ink=True,
        on_click=ao_tocar,
        content=ft.Icon(icone, color="#D1D5DB", size=22),
        alignment=ft.alignment.center,
    )


def ReproducaoScreen(page: ft.Page, store, on_novo, on_abrir, on_gerar_ficha) -> ft.Column:
    hoje = date.today()
    estado = {"ano": hoje.year, "lista": []}

    ano_texto = ft.Text(str(estado["ano"]), size=15, weight=ft.FontWeight.BOLD, color=COLOR_WHITE)

    def _pintar(*_):
        try:
            aves = store.aves()
            estado["lista"] = domain.acasalamentos_do_ano(store.acasalamentos(), estado["ano"], hoje)
        except Exception as err:
            print(f"[REPRODUCAO] leitura do plantel: {type(err).__name__}", flush=True)
            return
        filhos = {}
        for ave in aves:
            if ave.get("mating_id"):
                filhos[ave["mating_id"]] = filhos.get(ave["mating_id"], 0) + 1

        ano_texto.value = str(estado["ano"])
        if estado["lista"]:
            controles = [
                ft.Container(
                    padding=ft.padding.only(left=20, top=12),
                    content=ft.Text(
                        t(
                            "{a0} acasalamento(s) em {a1}",
                            a0=len(estado["lista"]),
                            a1=estado["ano"],
                        ),
                        size=12.5,
                        color=COLOR_TEXT_LIGHT,
                    ),
                )
            ]
            controles += [
                mating_card(
                    acasalamento, store.ave, filhos.get(acasalamento["id"], 0), on_tap=lambda ac: on_abrir(ac["id"])
                )
                for acasalamento in estado["lista"]
            ]
        else:
            controles = [
                ft.Container(
                    padding=ft.padding.only(top=40, left=24, right=24),
                    content=vazio(
                        ft.Icons.FAVORITE_BORDER,
                        t("Nenhum acasalamento em {a0}", a0=estado["ano"]),
                        t("Toque em “Novo acasalamento” para começar."),
                    ),
                )
            ]
        controles.append(ft.Container(height=20))
        lista.controls = controles
        page.update()

    def _mudar_ano(novo):
        if ANO_MINIMO <= novo <= hoje.year + 1 and novo != estado["ano"]:
            estado["ano"] = novo
            _pintar()

    def _abrir_anos(e=None):
        escolher_ano(
            page,
            t(
                "Ano dos acasalamentos",
            ),
            range(hoje.year + 1, ANO_MINIMO - 1, -1),
            estado["ano"],
            _mudar_ano,
        )

    seletor_ano = ft.Row(
        controls=[
            ft.Text(t("Acasalamentos de"), size=12.5, color="#9CA3AF"),
            _seta(ft.Icons.CHEVRON_LEFT, lambda e: _mudar_ano(estado["ano"] - 1)),
            ft.Container(
                ink=True,
                border_radius=8,
                on_click=_abrir_anos,
                padding=ft.padding.symmetric(horizontal=6, vertical=2),
                content=ano_texto,
            ),
            _seta(ft.Icons.CHEVRON_RIGHT, lambda e: _mudar_ano(estado["ano"] + 1)),
        ],
        spacing=4,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )

    botao_novo = BotaoPrimario(t("Novo acasalamento"), lambda e: on_novo())

    def _ficha(e=None):
        if not estado["lista"]:
            snack_info(page, t("Não há acasalamentos em {a0} para imprimir.", a0=estado["ano"]))
            return
        ano = estado["ano"]

        def _entregar(conteudo):
            abrir_exportacao(
                page,
                reproducao_pdf.nome_do_arquivo(ano),
                conteudo,
                t("Ficha de anotações de {a0}", a0=ano),
                o_que="ficha de anotações",  # i18n: não traduzir — rótulo do diagnóstico
                artigo="a",
                pronto=t("A ficha de anotações está pronta. Compartilhe ou salve no aparelho."),
                salvo=t("Ficha de anotações salva."),
            )

        # O que o criador pediu fica no diagnóstico se a geração cair.
        with diagnostico.fazendo("Ficha para impressão"):
            rodar_acao(page, None, lambda: on_gerar_ficha(ano), ao_sucesso=_entregar)

    botao_ficha = ft.Container(
        width=50,
        height=50,
        border_radius=14,
        ink=True,
        border=ft.border.all(1.2, COLOR_VIOLET),
        bgcolor=COLOR_WHITE,
        tooltip=t("Ficha de anotações para impressão"),
        on_click=_ficha,
        content=ft.Icon(ft.Icons.PRINT_OUTLINED, color=COLOR_VIOLET, size=22),
        alignment=ft.alignment.center,
    )

    lista = ft.Column(spacing=0, scroll=ft.ScrollMode.AUTO, expand=True)
    tela = ft.Column(
        spacing=0,
        expand=True,
        controls=[
            ft.Container(
                bgcolor=COLOR_SURFACE,
                content=ft.Column(
                    spacing=12,
                    controls=[
                        shell.app_header(page)[0],
                        ft.Container(padding=ft.padding.only(left=20, right=20, bottom=18), content=seletor_ano),
                    ],
                ),
            ),
            ft.Container(expand=True, bgcolor=COLOR_BG, content=lista),
            ft.Container(
                bgcolor=COLOR_BG,
                padding=ft.padding.only(left=16, right=16, top=8, bottom=10),
                content=ft.Row(
                    [
                        ft.Container(expand=True, content=botao_novo.controle),
                        ft.Container(width=10),
                        botao_ficha,
                    ],
                    spacing=0,
                ),
            ),
            shell.bottom_nav(page, selected=2),
        ],
    )
    acompanhar(page, tela, _pintar)
    _pintar()
    return tela
