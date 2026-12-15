# ============================================================
# services/reproducao_pdf.py — Ficha de anotações em PDF
# ------------------------------------------------------------
# A folha que o criador leva para a gaiola: 4 acasalamentos por página,
# cada um com o casal e as etapas da reprodução (juntou → postura →
# choca → nascimento → separação) e um espaço de observações. O que já
# está cadastrado vem preenchido; o resto fica em branco para escrever à
# mão. Cabeçalho do criador como no pedigree. Função pura.
# ============================================================
from datetime import datetime

from services import domain
from services.pedigree_pdf import (COR_LINHA, COR_SUAVE, COR_TEXTO, LARGURA, MARGEM,
                                   VIOLETA, VIOLETA_ESCURO, Documento, cabe, cabecalho,
                                   latin)

POR_PAGINA = 4
ALTURA_BLOCO = 50       # cada acasalamento (mm): 4 por página, sem encostar no rodapé
ESPACO_BLOCO = 4
FUNDO_TITULO = (254, 243, 199)
TEXTO_TITULO = (146, 64, 14)
LARGURA_VALOR = 44


def nome_do_arquivo(ano=None) -> str:
    return domain.nome_de_arquivo(
        f"Ficha-de-anotacoes-{ano}" if ano else "Ficha-de-anotacoes")


def _etapa(pdf, x: float, y: float, largura: float, etapa: dict):
    """Rótulo da etapa e, à direita, a data num traço para preencher."""
    pdf.set_font("Helvetica", "", 7.8)
    pdf.set_text_color(*COR_SUAVE)
    pdf.set_xy(x, y + 2)
    rotulo = cabe(pdf, etapa["rotulo"], largura - LARGURA_VALOR - 3)
    pdf.cell(largura - LARGURA_VALOR - 3, 5, rotulo)
    valor = domain.data_br(etapa["data"])
    if etapa["detalhe"]:
        valor = " · ".join(p for p in (valor, etapa["detalhe"]) if p)
    pdf.set_font("Helvetica", "B" if etapa["data"] else "", 8.6)
    pdf.set_text_color(*COR_TEXTO if etapa["data"] else COR_SUAVE)
    pdf.set_draw_color(*COR_LINHA)
    pdf.cell(LARGURA_VALOR, 5, cabe(pdf, valor, LARGURA_VALOR - 2), border="B",
             align="C")


def _bloco(pdf, acasalamento: dict, obter_ave, y: float):
    largura = LARGURA - 2 * MARGEM
    macho = obter_ave(acasalamento.get("macho_id") or "")
    femea = obter_ave(acasalamento.get("femea_id") or "")

    # ---- barra de título: gaiola à esquerda, casal à direita
    pdf.set_fill_color(*FUNDO_TITULO)
    pdf.set_draw_color(*VIOLETA)
    pdf.rect(MARGEM, y, largura, 8.5, style="FD")
    pdf.set_xy(MARGEM + 2, y + 1)
    pdf.set_font("Helvetica", "B", 10.5)
    pdf.set_text_color(*TEXTO_TITULO)
    pdf.cell(62, 6.5, cabe(pdf, domain.rotulo_gaiola(acasalamento), 60))
    pdf.set_font("Helvetica", "", 8.6)
    pdf.set_text_color(*COR_TEXTO)

    def _lado(ave):
        if not ave:
            # O travessão vira um hífen: a fonte padrão do PDF não o tem.
            return latin("—")
        texto = domain.anilha(ave) + (f" · {ave['nome']}" if ave.get("nome") else "")
        return cabe(pdf, texto, (largura - 66) / 2 - 3)

    # Cada lado é cortado por conta própria: um nome longo nunca esconde a fêmea.
    casal = f"{_lado(macho)} × {_lado(femea)}"
    pdf.cell(0, 6.5, casal, align="R")

    # ---- etapas em duas colunas
    etapas = domain.linha_do_tempo(acasalamento)
    coluna = largura / 2
    for numero, etapa in enumerate(etapas):
        _etapa(pdf, MARGEM + (numero % 2) * coluna, y + 10 + (numero // 2) * 8.5,
               coluna, etapa)

    # ---- observações: espaço com três pautas para escrever à mão
    topo_obs = y + 35.5
    pdf.set_xy(MARGEM, topo_obs)
    pdf.set_font("Helvetica", "", 7.8)
    pdf.set_text_color(*COR_SUAVE)
    pdf.cell(26, 4, latin("Observações:"))
    pdf.set_draw_color(*COR_LINHA)
    for pauta in (4.4, 9.4, 14.4):
        pdf.line(MARGEM + 26, topo_obs + pauta, MARGEM + largura, topo_obs + pauta)


def gerar_ficha(acasalamentos: list, obter_ave, preferencias: dict = None,
                ano=None, emitido_em=None) -> bytes:
    """Bytes da ficha de anotações dos acasalamentos (na ordem recebida)."""
    preferencias = preferencias or {}
    pdf = Documento(unit="mm", format="A4")
    pdf.emitido_em = (emitido_em or datetime.now()).strftime("%d/%m/%Y às %H:%M")
    pdf.set_margins(MARGEM, MARGEM, MARGEM)
    pdf.set_auto_page_break(auto=False)
    pdf.add_page()
    subtitulo = f"Acasalamentos de {ano} · para preencher na gaiola" if ano \
        else "Para preencher na gaiola"
    topo = cabecalho(pdf, "FICHA DE ANOTAÇÕES", subtitulo, preferencias)

    y = topo + 5
    for numero, acasalamento in enumerate(acasalamentos):
        if numero and numero % POR_PAGINA == 0:
            # As páginas seguintes trazem uma faixa fina com o título.
            pdf.add_page()
            pdf.set_fill_color(*VIOLETA_ESCURO)
            pdf.rect(0, 0, LARGURA, 7, style="F")
            pdf.set_xy(MARGEM, 1.2)
            pdf.set_font("Helvetica", "B", 9.5)
            pdf.set_text_color(255, 255, 255)
            pdf.cell(0, 4.6, latin(f"Ficha de anotações · {subtitulo}"))
            y = 14
        _bloco(pdf, acasalamento, obter_ave, y)
        y += ALTURA_BLOCO + ESPACO_BLOCO

    if not acasalamentos:
        pdf.set_xy(MARGEM, y + 4)
        pdf.set_font("Helvetica", "I", 10)
        pdf.set_text_color(*COR_SUAVE)
        pdf.cell(0, 6, latin("Nenhum acasalamento neste ano."))
    return bytes(pdf.output())
