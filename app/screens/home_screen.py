# ============================================================
# screens/home_screen.py — Painel do Plantel (Spectrum Theme)
# ------------------------------------------------------------
# Resumo do plantel: aves no plantel e filhotes do ano (com seletor de
# ano), atalho para cadastrar e as últimas aves alteradas. A tela se
# repinta sozinha quando os dados mudam (edição ou sincronização).
# O main.py entrega:
#   • store                 — plantel da conta aberta;
#   • on_nova_ave()         — formulário de ave nova;
#   • on_abrir_ave(ave_id)  — ficha da ave;
#   • on_ver_aves()         — aba Aves;
#   • on_confirmar_email()  — verificação de e-mail (ou None);
#   • on_novo_acasalamento() — cadastro de acasalamento (ou None).
# ============================================================
from datetime import date

import flet as ft
from components import shell
from components.bird_card import bird_card
from components.form import BotaoPrimario, acompanhar, aviso, link, secao_titulo, vazio
from config import COLOR_BG, COLOR_PRETO, COLOR_SURFACE, COLOR_TEXT, COLOR_WHITE
from services import app_state, domain
from services.i18n import t

ANO_MINIMO = 1990


def _stat_card(valor: ft.Text, rotulo, icone, cor: str, cor_icone: str = "white") -> ft.Container:
    """Cartão de total no cabeçalho preto (mesmo estilo do app modelo)."""
    rotulo = rotulo if isinstance(rotulo, ft.Text) else ft.Text(rotulo, size=10, color="#A1A1AA")
    return ft.Container(
        expand=True,
        border_radius=10,
        bgcolor="#27272A",
        padding=ft.padding.symmetric(vertical=6, horizontal=8),
        content=ft.Row(
            controls=[
                ft.Container(
                    width=24,
                    height=24,
                    border_radius=7,
                    bgcolor=cor,
                    content=ft.Icon(icone, color=cor_icone, size=13),
                    alignment=ft.alignment.center,
                ),
                ft.Column(controls=[valor, rotulo], spacing=0),
            ],
            spacing=8,
        ),
    )


def HomeScreen(
    page: ft.Page, store, on_nova_ave, on_abrir_ave, on_ver_aves, on_confirmar_email=None, on_novo_acasalamento=None
) -> ft.Column:
    hoje = date.today()
    estado = {"ano": hoje.year}

    def _texto(rotulo):
        return ft.Text("0", size=15, weight=ft.FontWeight.BOLD, color=COLOR_WHITE)

    t_plantel, t_machos, t_femeas = _texto("total"), _texto("m"), _texto("f")
    t_filhotes, t_fm, t_ff = _texto("total"), _texto("m"), _texto("f")
    rotulo_filhotes = ft.Text(t("Filhotes {a0}", a0=estado["ano"]), size=10, color="#A1A1AA")

    faixa_1 = ft.Row(
        spacing=8,
        controls=[
            # O total do plantel fica no cabeçalho preto: quadrado branco, com o ícone em preto.
            _stat_card(t_plantel, t("No plantel"), ft.Icons.PETS, COLOR_WHITE, cor_icone=COLOR_PRETO),
            _stat_card(t_machos, t("Machos"), ft.Icons.MALE, "#2563EB"),
            _stat_card(t_femeas, t("Fêmeas"), ft.Icons.FEMALE, "#DB2777"),
        ],
    )
    filhotes = _stat_card(t_filhotes, rotulo_filhotes, ft.Icons.EGG_ALT, "#10B981")
    faixa_2 = ft.Row(
        spacing=8,
        controls=[
            filhotes,
            _stat_card(t_fm, t("Machos"), ft.Icons.MALE, "#2563EB"),
            _stat_card(t_ff, t("Fêmeas"), ft.Icons.FEMALE, "#DB2777"),
        ],
    )

    # ---- seletor de ano
    ano_texto = ft.Text(str(estado["ano"]), size=15, weight=ft.FontWeight.BOLD, color=COLOR_WHITE)

    def _abrir_anos(e=None):
        dlg_holder = {}

        def _fechar():
            if dlg_holder["dlg"]:
                page.close(dlg_holder["dlg"])

        def _escolher(ano):
            def _run(ev):
                _fechar()
                estado["ano"] = ano
                _pintar()

            return _run

        opcoes = [
            ft.Container(
                ink=True,
                border_radius=10,
                bgcolor="#F4F4F5" if ano != estado["ano"] else "#E4E4E7",
                padding=ft.padding.symmetric(horizontal=14, vertical=4),
                on_click=_escolher(ano),
                content=ft.Text(
                    str(ano),
                    size=15,
                    weight=ft.FontWeight.W_600,
                    color=COLOR_PRETO if ano == estado["ano"] else COLOR_TEXT,
                ),
            )
            for ano in range(hoje.year, ANO_MINIMO - 1, -1)
        ]
        dlg = ft.AlertDialog(
            title=ft.Text(t("Ano dos filhotes"), color=COLOR_TEXT, weight=ft.FontWeight.BOLD),
            content=ft.Container(
                width=220, height=340, content=ft.Column(opcoes, scroll=ft.ScrollMode.AUTO, spacing=4)
            ),
            actions=[ft.TextButton(t("Cancelar"), on_click=lambda e: _fechar())],
        )
        dlg_holder["dlg"] = dlg
        page.open(dlg)

    def _ano(delta):
        def _run(e=None):
            novo = estado["ano"] + delta
            if ANO_MINIMO <= novo <= hoje.year + 1:
                estado["ano"] = novo
                _pintar()

        return _run

    def _seta(icone, ao_tocar):
        return ft.Container(
            width=34,
            height=34,
            border_radius=10,
            ink=True,
            on_click=ao_tocar,
            content=ft.Icon(icone, color="#D4D4D8", size=22),
            alignment=ft.alignment.center,
        )

    seletor_ano = ft.Row(
        controls=[
            ft.Text(t("Filhotes nascidos em"), size=12.5, color="#A1A1AA"),
            _seta(ft.Icons.CHEVRON_LEFT, _ano(-1)),
            ft.Container(
                ink=True,
                border_radius=8,
                on_click=_abrir_anos,
                padding=ft.padding.symmetric(horizontal=6, vertical=2),
                content=ano_texto,
            ),
            _seta(ft.Icons.CHEVRON_RIGHT, _ano(1)),
        ],
        spacing=4,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )

    botao_nova = BotaoPrimario(t("Nova ave"), lambda e: on_nova_ave())

    # ---- corpo (rolável)
    corpo = ft.Column(spacing=10, scroll=ft.ScrollMode.AUTO)

    def _pintar(*_):
        try:
            aves = store.aves()
        except Exception as err:
            print(f"[PAINEL] leitura do plantel: {type(err).__name__}", flush=True)
            return
        plantel = domain.total_plantel(aves)
        nascidos = domain.total_filhotes(aves, estado["ano"])
        t_plantel.value = str(plantel["total"])
        t_machos.value = str(plantel["machos"])
        t_femeas.value = str(plantel["femeas"])
        t_filhotes.value = str(nascidos["total"])
        t_fm.value = str(nascidos["machos"])
        t_ff.value = str(nascidos["femeas"])
        ano_texto.value = str(estado["ano"])
        rotulo_filhotes.value = t("Filhotes {a0}", a0=estado["ano"])

        situacao = app_state.snapshot()
        blocos = []
        if on_confirmar_email:
            blocos.append(
                ft.Container(
                    padding=ft.padding.symmetric(horizontal=16),
                    content=aviso(
                        t("Confirme o seu e-mail para não ficar sem acesso à conta se esquecer a senha."),
                        icone=ft.Icons.MARK_EMAIL_UNREAD_OUTLINED,
                    ),
                )
            )
            blocos.append(
                ft.Container(
                    padding=ft.padding.only(left=8), content=ft.Row([link(t("Verificar agora"), on_confirmar_email)])
                )
            )
        if situacao["pending"]:
            blocos.append(
                ft.Container(
                    padding=ft.padding.symmetric(horizontal=16),
                    content=aviso(
                        t(
                            "{a0} alteração(ões) salva(s) neste aparelho, aguardando internet para aparecer nos outros "
                            "aparelhos.",
                            a0=situacao["pending"],
                        ),
                        icone=ft.Icons.SYNC,
                    ),
                )
            )
        elif not situacao["online"]:
            blocos.append(
                ft.Container(
                    padding=ft.padding.symmetric(horizontal=16),
                    content=aviso(
                        t(
                            "Sem internet no momento. Tudo o que você cadastrar fica salvo no aparelho e sincroniza "
                            "quando o sinal voltar.",
                        ),
                        icone=ft.Icons.WIFI_OFF,
                    ),
                )
            )
        # Atalhos ao lado de “Nova ave”: novo acasalamento (quando o app
        # oferece) e a lista de aves.
        atalhos = []
        if on_novo_acasalamento:
            atalhos.append(
                ft.Container(
                    width=50,
                    height=50,
                    border_radius=14,
                    ink=True,
                    border=ft.border.all(1.2, COLOR_PRETO),
                    bgcolor=COLOR_WHITE,
                    tooltip=t("Novo acasalamento"),
                    on_click=lambda e: on_novo_acasalamento(),
                    content=ft.Icon(ft.Icons.FAVORITE_BORDER, color=COLOR_PRETO, size=22),
                    alignment=ft.alignment.center,
                )
            )
        atalhos.append(
            ft.Container(
                width=50,
                height=50,
                border_radius=14,
                ink=True,
                border=ft.border.all(1.2, COLOR_PRETO),
                bgcolor=COLOR_WHITE,
                tooltip=t("Ver todas as aves"),
                on_click=lambda e: on_ver_aves(),
                content=ft.Icon(ft.Icons.PETS_OUTLINED, color=COLOR_PRETO, size=22),
                alignment=ft.alignment.center,
            )
        )
        linha = [ft.Container(expand=True, content=botao_nova.controle)]
        for atalho in atalhos:
            linha += [ft.Container(width=10), atalho]
        blocos.append(ft.Container(padding=ft.padding.symmetric(horizontal=16), content=ft.Row(linha, spacing=0)))

        ultimas = sorted(aves, key=lambda a: a.get("updated_at") or "", reverse=True)
        recentes = ultimas[:5]
        blocos.append(
            ft.Container(
                padding=ft.padding.symmetric(horizontal=16),
                content=secao_titulo(t("Últimas aves"), (t("Ver todas"), on_ver_aves) if aves else None),
            )
        )
        if aves:
            blocos += [bird_card(ave, on_tap=lambda a: on_abrir_ave(a["id"])) for ave in recentes]
        else:
            blocos.append(
                ft.Container(
                    padding=ft.padding.only(top=28, bottom=28, left=24, right=24),
                    content=vazio(
                        ft.Icons.PETS_OUTLINED,
                        t("Seu plantel aparecerá aqui"),
                        t("Toque em “Nova ave” para cadastrar a primeira."),
                    ),
                )
            )
        blocos.append(ft.Container(height=24))
        corpo.controls = blocos
        page.update()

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
                        ft.Container(
                            padding=ft.padding.only(left=20, right=20, bottom=18),
                            content=ft.Column([seletor_ano, faixa_1, faixa_2], spacing=10),
                        ),
                    ],
                ),
            ),
            ft.Container(expand=True, bgcolor=COLOR_BG, padding=ft.padding.only(top=12), content=corpo),
            shell.bottom_nav(page, selected=0),
        ],
    )
    acompanhar(page, tela, _pintar)
    _pintar()
    return tela
