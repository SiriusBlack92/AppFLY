# ============================================================
# components/genealogy_tree.py — Árvore genealógica
# -----------------------------------------------------------
# A ave consultada fica à esquerda; cada geração de ancestrais vira uma
# coluna à direita, ligada aos pais por linhas finas. Tudo dentro de um
# InteractiveViewer: o criador arrasta para ver e pinça (ou usa os
# botões − e +) para aproximar. As posições vêm de
# services/pedigree.py (posicoes_arvore), puras e testadas.
#
# A janela pode ser menor que a árvore, e ela começa pelo topo do desenho.
# Como a ave fica no meio da altura, numa árvore grande ela só apareceria
# depois de arrastar. Por isso a tela chama enquadrar_na_tela() logo depois
# de montar a árvore: a janela desce até a ave ficar no meio dela.
# ============================================================
import flet as ft
from config import COLOR_TEXT, COLOR_TEXT_LIGHT, COLOR_VIOLET, SEXO_CORES
from services import diagnostico, domain, pedigree
from services.i18n import t

LARGURA_NO = 118
ALTURA_NO = 52
ESPACO_X = 30
ESPACO_Y = 10
MARGEM = 60  # até onde a janela passa da borda do desenho
COR_LIGACAO = "#CBD5E1"
COR_FUNDO = "#F8FAFC"
ESCALA_MINIMA = 0.5
ESCALA_MAXIMA = 2.5


def _no(item: dict, on_abrir) -> ft.Control:
    """Uma casa da árvore. Ancestral com ficha é tocável."""
    no = item["no"]
    ave = no["ave"] if no else None
    esquerda, topo = round(item["x"]), round(item["y"])
    if ave is None:
        return ft.Container(
            width=LARGURA_NO,
            height=ALTURA_NO,
            left=esquerda,
            top=topo,
            border_radius=10,
            bgcolor="#FEF3C7",
            border=ft.border.all(1, "#FCD34D"),
            padding=ft.padding.symmetric(horizontal=6, vertical=6),
            alignment=ft.alignment.center,
            content=ft.Text(
                pedigree.ROTULO_ESTADO.get(no.get("estado"), ""),
                size=10.5,
                color="#92400E",
                max_lines=3,
                overflow=ft.TextOverflow.ELLIPSIS,
                text_align=ft.TextAlign.CENTER,
            ),
        )

    cor = SEXO_CORES.get(ave.get("sexo"), "#9CA3AF")
    consultada = item["nivel"] == 0
    textos = [
        ft.Text(
            domain.anilha(ave),
            size=11.5,
            weight=ft.FontWeight.W_700,
            color=COLOR_TEXT,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        )
    ]
    if ave.get("nome"):
        textos.append(
            ft.Text(ave["nome"], size=10.5, color=COLOR_TEXT_LIGHT, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS)
        )
    if ave.get("sexo"):
        textos.append(
            ft.Text(domain.sexo_rotulo(ave["sexo"]), size=9.5, color=cor, weight=ft.FontWeight.W_600, max_lines=1)
        )
    return ft.Container(
        width=LARGURA_NO,
        height=ALTURA_NO,
        left=esquerda,
        top=topo,
        border_radius=10,
        bgcolor="#F5F3FF" if consultada else ft.Colors.WHITE,
        border=(ft.border.all(1.4, COLOR_VIOLET) if consultada else ft.border.all(1, "#E5E7EB")),
        ink=bool(on_abrir),
        on_click=(lambda e, ave=ave: on_abrir(ave["id"])) if on_abrir else None,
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


def _limitar(escala: float) -> float:
    return min(ESCALA_MAXIMA, max(ESCALA_MINIMA, escala))


def _na_tela(controle) -> bool:
    """O controle ainda está numa página? Falso, a árvore já saiu da tela e
    não há a quem mandar comando."""
    try:
        return bool(controle.page)
    except RuntimeError:
        return False


class ArvoreGenealogica:
    """Árvore pronta para a tela Consulta. `controle` é o que vai na tela;
    enquadrar_na_tela(), tamanho_real() e aproximar(fator) mexem na janela.

    ao_interagir(escala, comecou) é chamado quando o criador arrasta ou
    pinça: com a escala aproximada agora e, no começo do gesto, True.
    """

    def __init__(self, page, raiz, on_abrir=None, ao_interagir=None, altura=440, escala=1.0):
        self.page = page
        self.escala = escala
        self._antes = escala
        self._ao_interagir = ao_interagir
        posicoes = pedigree.posicoes_arvore(raiz, LARGURA_NO, ALTURA_NO, ESPACO_X, ESPACO_Y, altura_minima=altura)
        controles = [
            ft.Container(
                left=round(x),
                top=round(y),
                width=max(2, round(largura)),
                height=max(2, round(altura)),
                bgcolor=COR_LIGACAO,
                border_radius=1,
            )
            for x, y, largura, altura in posicoes["ligacoes"]
        ]
        controles += [_no(item, on_abrir) for item in posicoes["nos"]]
        consultada = next(item for item in posicoes["nos"] if item["nivel"] == 0)
        # O quanto a janela precisa descer para a ave ficar no meio dela.
        self._desce = max(0.0, consultada["y"] + ALTURA_NO / 2 - altura / 2)
        self._desenho = (posicoes["largura"], posicoes["altura"])
        self._janela = None  # tamanho real da janela; o cliente avisa (_mediu)
        # Último lugar em que o app deixou a janela: (escala, dx, dy). Vira
        # None quando só o visualizador sabe onde ela está (o criador mexeu).
        self._pedida = None if escala != 1.0 else (1.0, 0.0, 0.0)
        self.viewer = ft.InteractiveViewer(
            content=ft.Stack(width=posicoes["largura"], height=posicoes["altura"], controls=controles),
            # Sem isto o desenho é espremido no tamanho da janela: o que passa
            # dela é cortado e não há como arrastar até lá.
            constrained=False,
            min_scale=ESCALA_MINIMA,
            max_scale=ESCALA_MAXIMA,
            interaction_update_interval=150,
            boundary_margin=ft.margin.all(MARGEM),
            on_interaction_start=self._comecou,
            on_interaction_update=self._movendo,
            on_size_change=self._mediu,
        )
        self.controle = ft.Container(
            height=altura,
            border_radius=16,
            bgcolor=COR_FUNDO,
            border=ft.border.all(1, "#E5E7EB"),
            clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
            content=self.viewer,
        )

    def _tocar(self, rotulo: str, acao, *argumentos):
        """Roda, fora da resposta ao toque, uma sequência de comandos do
        visualizador."""
        try:
            self.page.run_task(self._protegida, rotulo, acao, *argumentos)
        except Exception as err:
            diagnostico.erro(err, rotulo)

    async def _protegida(self, rotulo: str, acao, *argumentos):
        try:
            await acao(*argumentos)
        except Exception as err:
            diagnostico.erro(err, rotulo)

    async def _comando(self, rotulo: str, metodo, *argumentos) -> bool:
        """Executa um comando do visualizador. Devolve False se a árvore já
        saiu da tela ou se ele falhou — aí o erro vai para o Diagnóstico e o
        app deixa de saber onde a janela está."""
        if not _na_tela(self.viewer):
            return False
        try:
            await metodo(*argumentos)
            return True
        except Exception as err:
            diagnostico.erro(err, rotulo)
            self._pedida = None
            return False

    # ---- gestos do criador
    def _comecou(self, e=None):
        self._antes = self.escala
        self._pedida = None  # dali em diante só o visualizador sabe onde a janela está
        if self._ao_interagir:
            self._ao_interagir(self.escala, True)

    def _movendo(self, e):
        # O evento traz o tamanho do gesto em relação ao começo dele; a
        # escala da árvore é a de antes do gesto multiplicada por ele.
        fator = float(getattr(e, "scale", 1.0) or 1.0)
        self.escala = _limitar(self._antes * fator)
        if self._ao_interagir:
            self._ao_interagir(self.escala, False)

    def _mediu(self, e):
        """O cliente avisou o tamanho da janela: ela pode ser mais larga ou
        mais estreita do que o app supõe."""
        self._janela = (float(e.width), float(e.height))

    # ---- onde a janela está
    def _vista(self):
        """(escala, dx, dy) da janela, se o app sabe onde ela está."""
        if self._pedida is None or not self._janela:
            return None
        return self._limitado(*self._pedida)

    def _limitado(self, escala: float, x: float, y: float) -> tuple:
        """Onde a janela fica de fato depois de um pedido: em cada eixo ela
        para na borda do desenho (com a margem); desenho menor que a janela
        no eixo, o eixo volta para o início. É a regra que o visualizador
        aplica ao arrasto."""
        parados = []
        # strict=True: os três são sempre pares (x, y)/(largura, altura).
        for pedido, janela, desenho in zip((x, y), self._janela, self._desenho, strict=True):
            folga = escala * desenho - janela  # quanto o desenho passa da janela
            if folga + 2 * MARGEM * escala < 0:
                parados.append(0.0)
            else:
                parados.append(min(MARGEM * escala, max(-folga - MARGEM * escala, pedido)))
        return (escala, *parados)

    def _minimo(self) -> float:
        """Menor escala que o visualizador aceita: o desenho, com a margem,
        precisa continuar cobrindo a janela."""
        if not self._janela:
            return ESCALA_MINIMA
        # Janela e desenho são sempre (largura, altura): mesmo tamanho.
        return max(janela / (desenho + 2 * MARGEM) for janela, desenho in zip(self._janela, self._desenho, strict=True))

    async def _deslocar(self, rotulo: str, dx: float, dy: float):
        """Arrasta a janela, na tela, pelos deslocamentos dados."""
        if self._pedida is None:
            return  # o criador está com a janela na mão: não tira dela
        escala, x, y = self._pedida
        # O visualizador arrasta em unidades do desenho: na tela, o passo
        # vale a escala (com 125%, um passo de 100 anda 125 px).
        if await self._comando(rotulo, self.viewer.pan, dx / escala, dy / escala):
            self._pedida = (escala, x + dx, y + dy)

    async def _aproximar(self, antes: float, alvo: float):
        # i18n: não traduzir — rótulo do registro de diagnóstico
        rotulo = "aproximar a árvore" if alvo > antes else "afastar a árvore"
        vista = self._vista()
        if not await self._comando(rotulo, self.viewer.zoom, alvo / antes):
            return
        if self._pedida is not None:
            self._pedida = (alvo, *self._pedida[1:])
        if vista is None:
            return  # só o visualizador sabe onde a janela está
        # O zoom do visualizador afasta tudo a partir do canto do desenho.
        # Para o meio da janela não fugir dali, ela anda, ao contrário, o
        # quanto esse ponto fugiu.
        _, dx, dy = vista
        fuga = 1 - alvo / antes
        await self._deslocar(rotulo, fuga * (self._janela[0] / 2 - dx), fuga * (self._janela[1] / 2 - dy))

    # ---- o que a tela chama
    def enquadrar_na_tela(self):
        """Chamar logo depois de a árvore entrar na tela."""
        self._tocar("enquadrar a árvore", self.enquadrar)

    async def enquadrar(self):
        """Janela com a ave no meio. O cliente espera o visualizador montar
        para aplicar o deslocamento."""
        if self._desce:
            await self._deslocar("enquadrar a árvore", 0, -self._desce)

    def tamanho_real(self):
        """100% e, numa árvore maior que a janela, de novo com a ave no meio."""
        self.escala = 1.0
        self._avisar()
        self._tocar("voltar a árvore ao tamanho real", self._tamanho_real)

    async def _tamanho_real(self):
        if await self._comando("voltar a árvore ao tamanho real", self.viewer.reset):
            self._pedida = (1.0, 0.0, 0.0)
            await self.enquadrar()

    def aproximar(self, fator: float):
        """Aproxima (fator > 1) ou afasta (fator < 1). O meio da janela fica
        onde estava — é a ave, logo depois que a árvore abre."""
        antes = self.escala
        alvo = _limitar(max(antes * fator, self._minimo()))
        if alvo == antes or (fator < 1 and alvo > antes):
            return  # já está no limite
        self.escala = alvo
        self._avisar()
        # i18n: não traduzir — rótulo do registro de diagnóstico
        rotulo = "aproximar a árvore" if fator > 1 else "afastar a árvore"
        self._tocar(rotulo, self._aproximar, antes, alvo)

    def _avisar(self):
        self.escala = _limitar(self.escala)
        if self._ao_interagir:
            self._ao_interagir(self.escala, False)
