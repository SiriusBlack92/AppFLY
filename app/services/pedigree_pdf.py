# ============================================================
# services/pedigree_pdf.py — Pedigree em PDF
# ------------------------------------------------------------
# Gera o PDF do pedigree de uma ave com o cabeçalho do criador (nome,
# canaril e clube do Perfil do criador). Mostra a mesma tabela da tela
# Consulta: uma linha por geração — ave, pais, avós, bisavós e
# tataravós — em A4 retrato, numa página. Função pura: devolve os bytes
# do PDF e não toca em arquivo nem em rede.
# ============================================================
import re
import unicodedata
from datetime import datetime

from config import APP_NAME, SEXO_CORES
from fpdf import FPDF

from services import domain, pedigree
from services.i18n import t

LARGURA = 210  # A4 retrato (mm)
MARGEM = 12
ROTULO_GERACAO = 26  # coluna dos títulos de geração, à esquerda
POR_LINHA = 4  # aves por linha em cada geração
ESPACO = 4
ALTURA_CELULA = 12
LARGURA_AVE = 84  # a casa da ave consultada não estica a página toda

# A tinta dos documentos é o preto da marca, o mesmo do site e do servidor (#09090B).
TINTA = (9, 9, 11)
# Fundo cinza claro da faixa do criador.
FUNDO_SUAVE = (244, 244, 245)
COR_TEXTO = (9, 9, 11)
COR_SUAVE = (113, 113, 122)
COR_LINHA = (228, 228, 231)
COR_VAZIO = (250, 250, 250)
COR_AVISO = (254, 243, 199)
TEXTO_AVISO = (146, 64, 14)


def _rgb(hexa: str) -> tuple:
    return tuple(int(hexa[i : i + 2], 16) for i in (1, 3, 5))


CORES_SEXO = {sexo: _rgb(cor) for sexo, cor in SEXO_CORES.items()}


# O que a fonte padrão não tem ganha um equivalente simples (aspas
# curvas, travessão, reticências) em vez de simplesmente sumir.
_EQUIVALENTES = {
    0x201C: '"',
    0x201D: '"',
    0x2018: "'",
    0x2019: "'",
    0x2013: "-",
    0x2014: "-",
    0x2026: "...",
    0x00A0: " ",
}


def latin(texto) -> str:
    """Texto que a fonte padrão do PDF consegue mostrar (latin-1): o que
    ela não tem vira um equivalente ou perde o acento, em vez de quebrar
    o PDF."""
    saida = []
    for caractere in str(texto or "").translate(_EQUIVALENTES):
        try:
            caractere.encode("latin-1")
        except UnicodeEncodeError:
            simples = unicodedata.normalize("NFKD", caractere)
            caractere = simples.encode("latin-1", "ignore").decode("latin-1")
        saida.append(caractere)
    return "".join(saida)


def cabe(pdf, texto, largura: float) -> str:
    """Texto cortado com “...” quando não cabe na largura (em mm)."""
    texto = re.sub(r"\s+", " ", latin(texto))
    if pdf.get_string_width(texto) <= largura:
        return texto
    while texto and pdf.get_string_width(texto + "...") > largura:
        texto = texto[:-1]
    return texto + "..."


def nome_do_arquivo(ave: dict) -> str:
    """'Pedigree-CIC054001-2024.pdf'."""
    anilha = str(ave.get("anilha") or "ave")
    ano = re.sub(r"[^0-9]", "", str(ave.get("ano") or ""))
    return domain.nome_de_arquivo(f"Pedigree-{anilha}{'-' + ano if ano else ''}")


def _embrulhar(pdf, texto, largura: float) -> list:
    """Aviso de casa vazia em até duas linhas que cabem na largura (em mm)."""
    texto = re.sub(r"\s+", " ", latin(texto))
    if pdf.get_string_width(texto) <= largura:
        return [texto]
    palavras = texto.split(" ")
    quebras = []
    for corte in range(1, len(palavras)):
        primeira, segunda = " ".join(palavras[:corte]), " ".join(palavras[corte:])
        larguras = pdf.get_string_width(primeira), pdf.get_string_width(segunda)
        if max(larguras) <= largura:
            quebras.append((max(larguras), primeira, segunda))
    if quebras:
        # A quebra mais equilibrada (“Não encontrada” / “no plantel”), e não
        # a primeira que couber (“Não” / “encontrada no plantel”).
        return list(min(quebras)[1:])
    return [cabe(pdf, texto, largura)]


class Documento(FPDF):
    emitido_em = ""

    def footer(self):
        self.set_y(-13)
        self.set_font("Helvetica", "I", 7.5)
        self.set_text_color(*COR_SUAVE)
        self.cell(
            0,
            5,
            latin(
                t(
                    "{APP_NAME} · Controle de Plantel · emitido em {a0}",
                    APP_NAME=APP_NAME,
                    a0=self.emitido_em,
                )
            ),
            align="C",
        )


def cabecalho(pdf, titulo: str, subtitulo: str, preferencias: dict) -> float:
    """Faixa preta com o título do documento e, quando o Perfil tem, o
    criador. É o mesmo cabeçalho do pedigree e da ficha de anotações.
    Devolve a altura já usada (em mm)."""
    pdf.set_fill_color(*TINTA)
    pdf.rect(0, 0, LARGURA, 30, style="F")
    pdf.set_text_color(255, 255, 255)
    pdf.set_xy(MARGEM, 7)
    pdf.set_font("Helvetica", "B", 24 if len(titulo) <= 12 else 19)
    pdf.cell(0, 12, latin(titulo))
    pdf.set_xy(MARGEM, 19.5)
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(0, 5, latin(subtitulo))
    altura = 30

    # Cabeçalho do criador: o que estiver preenchido no Perfil.
    criador = [str(preferencias.get(campo) or "").strip() for campo in ("nome_criador", "nome_canaril", "clube")]
    criador = [item for item in criador if item]
    if not criador:
        return altura
    faixa = 6.5 * len(criador) + 5
    pdf.set_fill_color(*FUNDO_SUAVE)
    pdf.rect(0, altura, LARGURA, faixa, style="F")
    pdf.set_text_color(*TINTA)
    pdf.set_xy(MARGEM, altura + 2.5)
    for indice, linha in enumerate(criador):
        pdf.set_font("Helvetica", "B" if indice == 0 else "", 11 if indice == 0 else 9.5)
        pdf.cell(0, 6.5, cabe(pdf, linha, LARGURA - 2 * MARGEM))
        pdf.ln(6.5)
    return altura + faixa


def _celula(pdf, x: float, y: float, largura: float, no, destaque: bool = False):
    ave = no["ave"] if no else None
    pdf.set_draw_color(*COR_LINHA)
    if ave is None:
        estado = no.get("estado") if no else None
        if estado:
            pdf.set_fill_color(*COR_AVISO)
            cor, texto, estilo = TEXTO_AVISO, pedigree.ROTULO_ESTADO.get(estado, ""), ""
        else:
            pdf.set_fill_color(*COR_VAZIO)
            cor, texto, estilo = COR_SUAVE, t("Não informado"), "I"
        pdf.rect(x, y, largura, ALTURA_CELULA, style="FD")
        pdf.set_font("Helvetica", estilo, 8.5)
        pdf.set_text_color(*cor)
        avisos = _embrulhar(pdf, texto, largura - 4)
        pdf.set_xy(x, y + (ALTURA_CELULA - len(avisos) * 4.4) / 2 + 0.8)
        for aviso in avisos:
            # set_x a cada linha: ln() volta para a margem da página.
            pdf.cell(largura, 4.4, aviso, align="C")
            pdf.set_x(x)
        return

    pdf.set_fill_color(255, 255, 255)
    pdf.rect(x, y, largura, ALTURA_CELULA, style="FD")
    pdf.set_fill_color(*TINTA if destaque else CORES_SEXO.get(ave.get("sexo"), CORES_SEXO[""]))
    pdf.rect(x, y, 1.8, ALTURA_CELULA, style="F")
    pdf.set_text_color(*COR_TEXTO)
    pdf.set_font("Helvetica", "B", 10.5 if destaque else 9.5)
    pdf.set_xy(x + 4.4, y + (1.4 if ave.get("nome") else 3.2))
    pdf.cell(largura - 5.8, 5.4, cabe(pdf, domain.anilha(ave), largura - 5.8))
    if ave.get("nome"):
        pdf.set_font("Helvetica", "", 7.8)
        pdf.set_text_color(*COR_SUAVE)
        pdf.set_xy(x + 4.4, y + 6.8)
        pdf.cell(largura - 5.8, 4.2, cabe(pdf, ave["nome"], largura - 5.8))


def gerar(ave: dict, obter_ave, preferencias: dict = None, emitido_em=None) -> bytes:
    """Bytes do PDF do pedigree de `ave`. obter_ave resolve os ancestrais;
    preferencias é o Perfil do criador (pode ser vazio)."""
    preferencias = preferencias or {}
    niveis = pedigree.linhas(ave["id"], obter_ave)
    if not niveis:
        # O resolver não achou a própria ave: ela ainda é o motivo do PDF.
        niveis = [[{"ave": ave, "estado": "ok", "id": ave.get("id"), "pais": [None, None]}], [None, None]]
    pdf = Documento(unit="mm", format="A4")
    pdf.emitido_em = (emitido_em or datetime.now()).strftime("%d/%m/%Y às %H:%M")
    pdf.set_margins(MARGEM, MARGEM, MARGEM)
    pdf.set_auto_page_break(auto=True, margin=16)
    pdf.add_page()

    topo = cabecalho(pdf, "PEDIGREE", t("Genealogia da ave até os tataravós"), preferencias)

    # ---- ave consultada (cada texto começa numa linha nova: cell() não
    # quebra linha sozinho)
    pdf.set_xy(MARGEM, topo + 7)
    pdf.set_font("Helvetica", "B", 7.5)
    pdf.set_text_color(*TINTA)
    pdf.cell(0, 5, t("AVE CONSULTADA"))
    pdf.ln(5.5)
    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(*COR_TEXTO)
    pdf.cell(0, 9, latin(domain.anilha(ave)))
    detalhes = [
        item
        for item in (
            ave.get("nome") or "",
            domain.sexo_rotulo(ave.get("sexo")) if ave.get("sexo") else "",
            ave.get("cor") or "",
            t("nascida em ") + domain.data_br(ave.get("data_nascimento")) if ave.get("data_nascimento") else "",
        )
        if item
    ]
    if detalhes:
        pdf.ln(9.5)
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(*COR_SUAVE)
        pdf.cell(0, 6, cabe(pdf, " · ".join(detalhes), LARGURA - 2 * MARGEM))

    # ---- uma linha por geração
    x0 = MARGEM + ROTULO_GERACAO + 2
    area = LARGURA - x0 - MARGEM
    rotulos = pedigree.titulos_geracoes(len(niveis))
    y = pdf.get_y() + 6
    # Um rótulo por nível: titulos_geracoes(len(niveis)) devolve exatamente len(niveis).
    for indice, (rotulo, nivel) in enumerate(zip(rotulos, niveis, strict=True)):
        celulas = list(nivel)
        por_linha = min(POR_LINHA, len(celulas))
        largura = (area - (por_linha - 1) * ESPACO) / por_linha
        if indice == 0:
            largura = min(largura, LARGURA_AVE)
        linhas = [celulas[i : i + por_linha] for i in range(0, len(celulas), por_linha)]
        altura = len(linhas) * ALTURA_CELULA + (len(linhas) - 1) * ESPACO

        pdf.set_text_color(*COR_TEXTO)
        pdf.set_xy(MARGEM, y + 1)
        pdf.set_font("Helvetica", "B", 10.5)
        pdf.cell(ROTULO_GERACAO, 5.5, latin(rotulo))
        pdf.set_text_color(*COR_SUAVE)
        pdf.set_font("Helvetica", "", 7.5)
        pdf.set_xy(MARGEM, y + 6.8)
        pdf.cell(ROTULO_GERACAO, 4, t("{a0}ª geração", a0=indice + 1))

        for n, linha in enumerate(linhas):
            for coluna, no in enumerate(linha):
                _celula(
                    pdf,
                    x0 + coluna * (largura + ESPACO),
                    y + n * (ALTURA_CELULA + ESPACO),
                    largura,
                    no,
                    destaque=indice == 0,
                )

        y += altura + 6
        if indice < len(niveis) - 1:
            pdf.set_draw_color(*COR_LINHA)
            pdf.line(MARGEM, y - 3, LARGURA - MARGEM, y - 3)

    pdf.set_xy(MARGEM, y)
    pdf.set_font("Helvetica", "I", 8)
    pdf.set_text_color(*COR_SUAVE)
    pdf.cell(0, 5, latin(t("As casas “não informado” são aves que ainda não foram cadastradas no plantel.")))
    return bytes(pdf.output())
