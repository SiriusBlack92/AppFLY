# ============================================================
# screens/consulta_screen.py — Consulta (pedigree e genealogia)
# ------------------------------------------------------------
# Busca a ave pela anilha ou pelo nome e mostra o pedigree de 5
# gerações (a ave, pais, avós, bisavós e tataravós): em tabela, com uma
# linha por geração, ou na árvore genealógica, com arrastar e zoom. O
# PDF sai com o cabeçalho do criador. A tela se repinta sozinha quando
# os dados mudam (edição ou sincronização).
# O main.py entrega:
#   • ave_inicial            — a ave já escolhida (“Ver genealogia” da ficha);
#   • modo_inicial           — "ARVORE" quando veio de “Ver genealogia”; a
#                              aba Consulta começa pela tabela;
#   • on_abrir_ave(ave_id)   — ficha de uma ave (a consultada ou um ancestral);
#   • on_nova()              — formulário de ave nova;
#   • on_gerar_pdf(ave)      — devolve os bytes do PDF do pedigree;
#   • on_consultando(ave, modo) — a ave (e o modo) que a tela está mostrando,
#                                para o app reabrir a mesma consulta ao voltar
#                                da ficha de um ancestral.
# ============================================================
import flet as ft
from components import shell
from components.bird_card import bird_card
from components.exportacao import abrir_exportacao
from components.form import BotaoPrimario, acompanhar, aviso, link, rodar_acao, vazio
from components.genealogy_tree import ArvoreGenealogica
from components.loading import snack_error
from components.pill_filter import filtros_pill
from config import COLOR_BG, COLOR_PRETO, COLOR_SURFACE, COLOR_TEXT, COLOR_TEXT_LIGHT, COLOR_WHITE, SEXO_CORES
from services import domain, pedigree, pedigree_pdf
from services.i18n import t


def _modos() -> list:
    """Tabela ou árvore, com o nome no idioma em vigor."""
    return [("TABELA", t("Tabela")), ("ARVORE", t("Árvore"))]


ROTULO_GERACAO = 70  # coluna dos títulos de geração, à esquerda
ALTURA_ARVORE = 440


def _celula(no, largura: int, on_abrir) -> ft.Control:
    """Uma casa da tabela: ave, “não informado” ou aviso."""
    if no is None or no["ave"] is None:
        if no is None:
            fundo, borda, cor, texto = "#FAFAFA", "#E4E4E7", "#A1A1AA", t("Não informado")
        else:
            fundo, borda, cor = "#FEF3C7", "#FCD34D", "#92400E"
            texto = pedigree.ROTULO_ESTADO.get(no.get("estado"), "")
        return ft.Container(
            width=largura,
            height=48,
            border_radius=10,
            bgcolor=fundo,
            border=ft.border.all(1, borda),
            alignment=ft.alignment.center,
            padding=ft.padding.symmetric(horizontal=6),
            content=ft.Text(
                texto,
                size=11.5,
                color=cor,
                max_lines=2,
                text_align=ft.TextAlign.CENTER,
                overflow=ft.TextOverflow.ELLIPSIS,
            ),
        )

    ave = no["ave"]
    cor = SEXO_CORES.get(ave.get("sexo"), "#A1A1AA")
    textos = [
        ft.Text(
            domain.anilha(ave),
            size=12,
            weight=ft.FontWeight.W_700,
            color=COLOR_TEXT,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        )
    ]
    if ave.get("nome"):
        textos.append(
            ft.Text(ave["nome"], size=11, color=COLOR_TEXT_LIGHT, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS)
        )
    return ft.Container(
        width=largura,
        height=48,
        border_radius=10,
        bgcolor=COLOR_WHITE,
        border=ft.border.all(1, "#E4E4E7"),
        ink=bool(on_abrir),
        on_click=(lambda e, ave_id=ave["id"]: on_abrir(ave_id)) if on_abrir else None,
        tooltip=t("Ver a ficha") if on_abrir else None,
        padding=ft.padding.symmetric(horizontal=8),
        content=ft.Row(
            [
                ft.Container(width=4, height=32, border_radius=2, bgcolor=cor),
                ft.Column(textos, spacing=1, tight=True, expand=True),
            ],
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )


def _tabela(niveis: list, largura: int, on_abrir) -> ft.Control:
    """O pedigree em tabela: uma linha por geração; em cada linha, as aves
    na ordem clássica (pai antes da mãe, ramo paterno antes do materno)."""
    cartao = largura
    celula = (cartao - 20 - ROTULO_GERACAO - 10 - 4) // 2
    linhas = []
    rotulos = pedigree.titulos_geracoes(len(niveis))
    for indice, (titulo, nivel) in enumerate(zip(rotulos, niveis, strict=True)):
        if indice == 0:
            # A ave consultada ocupa a linha inteira.
            casas = [_celula(nivel[0], celula * 2 + 4, on_abrir)] if nivel else []
        else:
            casas = [_celula(no, celula, on_abrir) for no in nivel]
        linhas.append(
            ft.Container(
                padding=ft.padding.symmetric(vertical=8),
                border=(None if indice == len(niveis) - 1 else ft.border.only(bottom=ft.BorderSide(1, "#F4F4F5"))),
                content=ft.Row(
                    [
                        ft.Column(
                            [
                                ft.Text(t("{a0}ª geração", a0=indice + 1), size=10.5, color=COLOR_TEXT_LIGHT),
                                ft.Text(titulo, size=13.5, weight=ft.FontWeight.BOLD, color=COLOR_PRETO),
                            ],
                            spacing=1,
                            tight=True,
                        ),
                        ft.Container(expand=True, content=ft.Row(casas, wrap=True, spacing=4, run_spacing=4)),
                    ],
                    spacing=10,
                    vertical_alignment=ft.CrossAxisAlignment.START,
                ),
            )
        )
    return ft.Container(
        width=cartao,
        bgcolor=COLOR_WHITE,
        border_radius=16,
        border=ft.border.all(1, "#E4E4E7"),
        padding=ft.padding.all(10),
        content=ft.Column(linhas, spacing=0),
    )


def _botao_icone(icone, rotulo: str, ao_tocar) -> ft.Control:
    return ft.Container(
        width=34,
        height=34,
        border_radius=10,
        bgcolor=COLOR_WHITE,
        border=ft.border.all(1, "#E4E4E7"),
        ink=True,
        on_click=ao_tocar,
        tooltip=rotulo,
        alignment=ft.alignment.center,
        content=ft.Icon(icone, size=20, color=COLOR_PRETO),
    )


def _dica_da_arvore(page) -> str:
    """Como se aproxima: no celular é o gesto de pinça; com mouse, a roda."""
    toque = str(getattr(page, "platform", "") or "").lower() in ("android", "ios")
    if toque:
        return t("Arraste para ver a árvore inteira · pince para aproximar")
    return t("Arraste para ver a árvore inteira · roda do mouse para aproximar")


def ConsultaScreen(
    page: ft.Page,
    store,
    ave_inicial=None,
    on_abrir_ave=None,
    on_nova=None,
    on_gerar_pdf=None,
    on_consultando=None,
    modo_inicial: str = "TABELA",
    on_voltar=None,
) -> ft.Column:
    estado = {
        "texto": "",
        "ave_id": (ave_inicial or {}).get("id"),
        "modo": modo_inicial if modo_inicial in ("TABELA", "ARVORE") else "TABELA",
        "escala": 1.0,
        "dica": True,
        "arvore": None,
        "recem_montada": False,
    }

    def _avisar(ave, modo=None):
        if on_consultando:
            on_consultando(ave, modo or estado["modo"])

    busca = ft.TextField(
        hint_text=t("Buscar pela anilha ou pelo nome"),
        value=domain.anilha(ave_inicial) if ave_inicial else "",
        prefix_icon=ft.Icons.SEARCH,
        border=ft.border.all(1, "#3F3F46"),
        border_radius=12,
        # A busca fica no cabeçalho preto: o foco e o cursor são brancos.
        bgcolor="#27272A",
        focused_border_color=COLOR_WHITE,
        content_padding=ft.padding.symmetric(horizontal=14, vertical=6),
        text_style=ft.TextStyle(color=COLOR_WHITE, size=14),
        cursor_color=COLOR_WHITE,
        autocorrect=False,
    )
    # Aberta por cima da ficha, traz a seta de voltar no lugar da inicial.
    header, _avatar = shell.app_header(page, subtitle_content=busca, on_voltar=on_voltar)

    corpo = ft.Column(spacing=10, scroll=ft.ScrollMode.AUTO, expand=True)
    escala_texto = ft.Text("100%", size=12.5, weight=ft.FontWeight.W_600, color=COLOR_TEXT)
    dica = ft.Text(
        _dica_da_arvore(page), size=11.5, color=COLOR_TEXT_LIGHT, italic=True, text_align=ft.TextAlign.CENTER
    )

    def _ler():
        _aves = store.aves()
        ave = store.ave(estado["ave_id"]) if estado["ave_id"] else None
        return _aves, ave

    def _ao_mudar_escala(escala: float, comecou: bool):
        estado["escala"] = escala
        escala_texto.value = f"{round(escala * 100)}%"
        if comecou:
            estado["dica"] = dica.visible = False
        try:
            page.update()
        except Exception:
            pass  # a tela acabou de ser remontada: o rótulo novo já está certo

    def _arvore(ave):
        raiz = pedigree.arvore(ave["id"], store.ave)
        estado["escala"] = 1.0
        escala_texto.value = "100%"
        arvore = ArvoreGenealogica(
            page, raiz, on_abrir=on_abrir_ave, ao_interagir=_ao_mudar_escala, altura=ALTURA_ARVORE
        )
        estado["arvore"] = arvore
        estado["recem_montada"] = True
        zoom = ft.Row(
            [
                _botao_icone(ft.Icons.REMOVE, t("Afastar"), lambda e: arvore.aproximar(0.8)),
                ft.Container(padding=ft.padding.symmetric(horizontal=8), content=escala_texto),
                _botao_icone(ft.Icons.ADD, t("Aproximar"), lambda e: arvore.aproximar(1.25)),
                ft.Container(width=8),
                link(t("Tamanho real"), arvore.tamanho_real),
            ],
            spacing=0,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        )
        dica.visible = bool(estado["dica"])
        return ft.Column(
            [
                zoom,
                ft.Container(height=6),
                arvore.controle,
                ft.Container(height=4),
                dica,
            ],
            spacing=0,
        )

    def _pintar(*_):
        try:
            aves, ave = _ler()
        except Exception as err:
            print(f"[CONSULTA] leitura do plantel: {type(err).__name__}", flush=True)
            return
        largura = max(300, (page.width or 390) - 32)
        blocos = []
        if estado["ave_id"] and ave is None:
            # A ave que estava sendo consultada sumiu (excluída ou alterada
            # em outro aparelho): explica antes de qualquer outra coisa.
            blocos.append(
                ft.Container(
                    padding=ft.padding.symmetric(horizontal=16),
                    content=aviso(
                        t(
                            "Esta ave não está mais no plantel. Talvez tenha sido excluída ou alterada em outro "
                            "aparelho."
                        )
                    ),
                )
            )
        if not aves:
            blocos.append(
                ft.Container(
                    padding=ft.padding.only(top=40, left=24, right=24),
                    content=vazio(
                        ft.Icons.ACCOUNT_TREE_OUTLINED,
                        t("Seu plantel está vazio"),
                        t("Cadastre aves para consultar o pedigree."),
                    ),
                )
            )
            if on_nova:
                blocos.append(
                    ft.Container(
                        content=ft.Row([link(t("Cadastrar ave"), on_nova)], alignment=ft.MainAxisAlignment.CENTER)
                    )
                )
        elif ave is None:
            texto = estado["texto"]
            if not texto:
                blocos.append(
                    ft.Container(
                        padding=ft.padding.symmetric(horizontal=16),
                        content=aviso(
                            t(
                                "Digite a anilha ou o nome da ave e toque nela para ver o pedigree.",
                            ),
                            icone=ft.Icons.SEARCH,
                        ),
                    )
                )
            else:
                achadas = domain.ordenar_aves(domain.filtrar_aves(aves, texto, "TODAS"))
                if achadas:

                    def _escolher(a):
                        estado["ave_id"] = a["id"]
                        busca.value = domain.anilha(a)
                        _avisar(a)
                        _pintar()

                    blocos += [bird_card(item, on_tap=lambda a: _escolher(a)) for item in achadas[:30]]
                    if len(achadas) > 30:
                        blocos.append(
                            ft.Container(
                                padding=ft.padding.symmetric(horizontal=24),
                                content=ft.Text(
                                    t("Só as 30 primeiras aparecem. Refine a busca."), size=12, color=COLOR_TEXT_LIGHT
                                ),
                            )
                        )
                else:
                    blocos.append(
                        ft.Container(
                            padding=ft.padding.only(top=40, left=24, right=24),
                            content=vazio(
                                ft.Icons.SEARCH_OFF,
                                t("Nenhuma ave encontrada"),
                                t("Confira a anilha ou o nome e tente de novo."),
                            ),
                        )
                    )
        else:
            blocos.append(bird_card(ave, on_tap=(lambda a: on_abrir_ave(a["id"])) if on_abrir_ave else None))
            pils, _selecionar = filtros_pill(_modos(), estado["modo"], _ao_modo)
            blocos.append(ft.Container(padding=ft.padding.symmetric(horizontal=16), content=pils))
            if estado["modo"] == "ARVORE":
                blocos.append(ft.Container(padding=ft.padding.symmetric(horizontal=16), content=_arvore(ave)))
            else:
                blocos.append(
                    ft.Container(
                        padding=ft.padding.symmetric(horizontal=16),
                        content=_tabela(pedigree.linhas(ave["id"], store.ave), largura, on_abrir_ave),
                    )
                )
        blocos.append(ft.Container(height=20))
        corpo.controls = blocos
        barra_pdf.visible = ave is not None
        page.update()
        if estado["recem_montada"] and estado["arvore"]:
            # A árvore acabou de entrar na tela: o enquadramento vem depois
            # da montagem, não antes.
            estado["recem_montada"] = False
            estado["arvore"].enquadrar_na_tela()

    def _ao_modo(chave):
        estado["modo"] = chave
        _aves, ave = _ler()
        if ave is not None:
            _avisar(ave, chave)
        _pintar()

    def _buscar(e):
        estado["texto"] = (busca.value or "").strip()
        if estado["ave_id"]:
            estado["ave_id"] = None  # nova busca: nova consulta
            _avisar(None)
        _pintar()

    busca.on_change = _buscar

    def _pdf(e=None):
        _aves, ave = _ler()
        if ave is None:
            snack_error(page, t("Escolha uma ave para gerar o pedigree."))
            return
        rodar_acao(
            page,
            botao_pdf,
            lambda: on_gerar_pdf(ave),
            ao_sucesso=lambda conteudo: abrir_exportacao(
                page,
                pedigree_pdf.nome_do_arquivo(ave),
                conteudo,
                t("Pedigree de {a0}", a0=domain.anilha(ave)),
                o_que="pedigree",
                pronto=t("O pedigree está pronto. Compartilhe ou salve no aparelho."),
                salvo=t("Pedigree salvo."),
            ),
        )

    botao_pdf = BotaoPrimario(t("Gerar PDF"), _pdf)

    barra_pdf = ft.Container(
        bgcolor=COLOR_BG,
        padding=ft.padding.only(left=16, right=16, top=8, bottom=10),
        content=botao_pdf.controle,
        visible=False,
    )

    tela = ft.Column(
        spacing=0,
        expand=True,
        controls=[
            ft.Container(
                bgcolor=COLOR_SURFACE,
                padding=ft.padding.only(bottom=14),
                content=header,
            ),
            ft.Container(expand=True, bgcolor=COLOR_BG, padding=ft.padding.only(top=12), content=corpo),
            barra_pdf,
            shell.bottom_nav(page, selected=3),
        ],
    )
    acompanhar(page, tela, _pintar)
    _pintar()
    return tela
