# ============================================================
# tests/_pdf.py — Ler o que um PDF gerado mostra
# ------------------------------------------------------------
# O PDF do app sai com o conteúdo comprimido (padrão do fpdf2). Aqui
# ele é descomprimido e lido como um leitor faria: devolve os textos,
# na ordem, a posição de cada um na página e as cores pedidas — para
# conferir que nada saiu da página nem se sobrepôs, e que a paleta é a da marca.
# ============================================================
import re
import zlib

_LINHA = re.compile(rb"\((?:\\.|[^\\)])*\)\s*Tj")
_POSICAO = re.compile(rb"BT ([-0-9.]+) ([-0-9.]+) Td")
_COMPRIMIDO = re.compile(rb"/Length (\d+)[^>]*>>\s*stream\r?\n")


def _corrigir(achado) -> bytes:
    token = achado.group(1)
    if len(token) <= 3 and token.isdigit():
        return bytes([int(token, 8)])
    return token


def conteudos(pdf: bytes) -> list:
    """Os fluxos de conteúdo do PDF, descomprimidos. Cada um é recortado
    pelo tamanho declarado no documento — como fazem os leitores de PDF.
    (Procurar o marcador “endstream” não serve: o conteúdo comprimido pode
    terminar em um byte que parece o começo do marcador.)"""
    saida = []
    for achado in _COMPRIMIDO.finditer(pdf):
        inicio, tamanho = achado.end(), int(achado.group(1))
        dado = pdf[inicio : inicio + tamanho]
        try:
            saida.append(zlib.decompress(dado))
        except zlib.error:
            saida.append(dado)
    return saida


def textos(pdf: bytes) -> list:
    """Os textos que o PDF mostra, na ordem em que foram desenhados."""
    saida = []
    for fluxo in conteudos(pdf):
        for achado in _LINHA.finditer(fluxo):
            bruto = achado.group(0)[1 : achado.group(0).rindex(b")")]
            saida.append(re.sub(rb"\\([0-7]{1,3}|.)", _corrigir, bruto).decode("latin-1"))
    return saida


def caixas(pdf: bytes) -> list:
    """[(x, y, texto)] de cada texto, em pontos (origem no canto inferior
    esquerdo, como no PDF): y maior é mais para o topo."""
    saida = []
    for fluxo in conteudos(pdf):
        for achado in re.finditer(rb"BT ([-0-9.]+) ([-0-9.]+) Td [^()]*?\((?:\\.|[^\\)])*\)\s*Tj", fluxo):
            texto = _LINHA.search(achado.group(0)).group(0)
            bruto = texto[1 : texto.rindex(b")")]
            saida.append(
                (
                    float(achado.group(1)),
                    float(achado.group(2)),
                    re.sub(rb"\\([0-7]{1,3}|.)", _corrigir, bruto).decode("latin-1"),
                )
            )
    return saida


_COR = re.compile(r"([0-9.]+) ([0-9.]+) ([0-9.]+) (?:rg|RG)")


def cores(pdf: bytes) -> set:
    """Os (r, g, b), de 0 a 255, que o PDF pede: ``rg`` pinta fundo e texto, ``RG`` traça as linhas."""
    achadas = set()
    for fluxo in conteudos(pdf):
        for r, g, b in _COR.findall(fluxo.decode("latin-1")):
            achadas.add(tuple(round(float(canal) * 255) for canal in (r, g, b)))
    return achadas
