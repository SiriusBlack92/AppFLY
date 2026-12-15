# ============================================================
# tests/test_reproducao_pdf.py — Ficha de anotações em PDF
# ------------------------------------------------------------
# A folha que o criador imprime e leva para a gaiola precisa sair com 4
# acasalamentos por página, cada um com o casal e as etapas. Garante:
#   • é um PDF de verdade; 4 por página (6 acasalamentos = 2 páginas);
#   • cabeçalho com o criador e o ano;
#   • gaiola, casal, as 5 etapas e o que já foi preenchido (datas, ovos,
#     filhotes);
#   • nome da gaiola não sai repetido; nome longo do macho não esconde
#     a fêmea;
#   • sem acasalamento, a folha explica;
#   • nada escapa da página.
# Uso: python tests/test_reproducao_pdf.py
# ============================================================
import os
import re
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _isolated  # noqa: F401
import _pdf
import _suitec
from services import reproducao_pdf

_verificacoes = 0


# Via(s) de tools/vias.py coberta(s) por cada bloco (lido por tools/testar_vias.py).
COBERTURA = {
    "test_quatro_por_pagina": ["R08"],
    "test_gaiola_e_casal": ["R08"],
    "test_sem_acasalamento": ["R08"],
}


def ok(condicao, mensagem):
    global _verificacoes
    _verificacoes += 1
    if not condicao:
        raise AssertionError(mensagem)


PERFIL = {"nome_criador": "João da Silva", "nome_canaril": "Canaril Aurora", "clube": "Clube Ornitológico do Sul"}
EMITIDO = datetime(2026, 12, 12, 9, 30)


def acasalamento(gaiola, macho, femea, **campos):
    return {
        "entity": "mating",
        "id": f"m-{gaiola or 'zero'}",
        "deleted": False,
        "gaiola": gaiola,
        "macho_id": macho,
        "femea_id": femea,
        **campos,
    }


def textos_de(acasalamentos, aves, ano=2026, perfil=PERFIL):
    conteudo = reproducao_pdf.gerar_ficha(acasalamentos, aves.get, perfil, ano=ano, emitido_em=EMITIDO)
    return conteudo, _pdf.textos(conteudo)


def test_quatro_por_pagina():
    aves = {
        f"A{n}": {"id": f"A{n}", "anilha": f"CIC{n:06d}", "ano": 2024, "nome": "", "sexo": "M" if n % 2 else "F"}
        for n in range(1, 13)
    }
    lista = [
        acasalamento(
            "12",
            "A1",
            "A2",
            data_juntou="2026-08-01",
            data_postura="2026-08-20",
            num_ovos=3,
            data_choca="2026-08-23",
            data_nascimento="2026-09-10",
            num_filhotes=2,
        ),
        acasalamento("13", "A3", "A4", data_juntou="2026-08-02"),
        acasalamento("14", "A5", "A6", data_juntou="2026-08-03"),
        acasalamento("15", "A7", "A8", data_juntou="2026-08-04", data_separacao="2026-09-30"),
        acasalamento("16", "A9", "A10", data_juntou="2026-08-05"),
        acasalamento("17", "A11", "A12", data_juntou="2026-08-06"),
    ]
    conteudo, textos = textos_de(lista, aves)
    ok(conteudo.startswith(b"%PDF-1.") and conteudo.rstrip().endswith(b"%%EOF"), "é um PDF de verdade")
    ok(conteudo.count(b"/Type /Page\n") == 2, f"6 acasalamentos em 2 páginas: {conteudo.count(b'/Type /Page\n')}")
    ok(reproducao_pdf.nome_do_arquivo(2026) == "Ficha-de-anotacoes-2026.pdf", "nome do arquivo")

    ok(textos[0] == "FICHA DE ANOTAÇÕES", f"começa pelo título: {textos[:1]}")
    ok("Acasalamentos de 2026 · para preencher na gaiola" in textos, "diz de que ano é")
    ok(
        "João da Silva" in textos and "Canaril Aurora" in textos and "Clube Ornitológico do Sul" in textos,
        "cabeçalho do criador",
    )
    ok(
        "Ficha de anotações · Acasalamentos de 2026 · para preencher na gaiola" in textos,
        "as páginas seguintes trazem uma faixa com o título",
    )
    ok("emitido em 12/12/2026 às 09:30" in textos[-1], f"rodapé: {textos[-1:]!r}")

    for numero, gaiola in enumerate(("12", "13", "14", "15", "16", "17"), start=1):
        ok(textos.count(f"Gaiola {gaiola}") == 1, f"a gaiola {gaiola} aparece uma vez")
        macho, femea = f"CIC{2 * numero - 1:06d}", f"CIC{2 * numero:06d}"
        ok(f"{macho}/2024 × {femea}/2024" in textos, f"o casal da gaiola {gaiola}: {macho} × {femea}")
    ordem = [textos.index(f"Gaiola {g}") for g in ("12", "13", "14", "15", "16", "17")]
    ok(ordem == sorted(ordem), "na ordem da lista (do mais recente ao mais antigo)")

    # Cada bloco traz as 5 etapas; o que foi preenchido sai preenchido.
    for rotulo in ("Data em que juntou", "Início da postura", "Início da choca", "Nascimento", "Data da separação"):
        ok(textos.count(rotulo) == 6, f"{rotulo} em cada um dos 6 blocos: {textos.count(rotulo)}")
    ok(textos.count("Observações:") == 6, "espaço de observações em cada bloco")
    ok(
        "01/08/2026" in textos
        and "20/08/2026 · 3 ovo(s)" in textos
        and "10/09/2026 · 2 filhote(s)" in textos
        and "30/09/2026" in textos,
        "datas, ovos e filhotes do que já está cadastrado",
    )
    ok(
        textos.count("01/08/2026") == 1 and "02/08/2026" in textos and "06/08/2026" in textos,
        "cada acasalamento com a sua data de junta",
    )

    # Os 4 primeiros ficam na 1.ª página e os 2 últimos na 2.ª.
    fluxos = _pdf.conteudos(conteudo)
    ok(len(fluxos) == 2, f"duas páginas de conteúdo: {len(fluxos)}")
    for gaiola in ("12", "13", "14", "15"):
        ok(
            f"Gaiola {gaiola}".encode() in fluxos[0] and f"Gaiola {gaiola}".encode() not in fluxos[1],
            f"a gaiola {gaiola} está na 1.ª página",
        )
    for gaiola in ("16", "17"):
        ok(
            f"Gaiola {gaiola}".encode() in fluxos[1] and f"Gaiola {gaiola}".encode() not in fluxos[0],
            f"a gaiola {gaiola} está na 2.ª página",
        )
    # Nada invade o rodapé: ele é o texto mais baixo de cada página e o
    # conteúdo para bem acima.
    for numero, fluxo in enumerate(fluxos, start=1):
        alturas = sorted({float(y) for y in re.findall(rb"BT [-0-9.]+ ([-0-9.]+) Td", fluxo)})
        ok(27 < alturas[0] < 29, f"o rodapé é o texto mais baixo da página {numero}: {alturas[:2]}")
        ok(alturas[1] > 70, f"o conteúdo da página {numero} fica bem acima do rodapé: {alturas[:3]}")
        ok(max(alturas) < 842, f"nada acima do topo da página {numero}")
    for x, _y, texto in _pdf.caixas(conteudo):
        ok(12 * 72 / 25.4 - 1 <= x <= 210 * 72 / 25.4, f"texto dentro da largura: {x} {texto!r}")


def test_gaiola_e_casal():
    aves = {
        "M": {"id": "M", "anilha": "MACHAO-1", "ano": 2024, "sexo": "M", "nome": "Nome muito comprido do macho " * 8},
        "F": {"id": "F", "anilha": "FEMEA-7", "ano": 2024, "sexo": "F", "nome": "FêmeaSete"},
        "S": {"id": "S", "anilha": "SOZINHO-9", "ano": 2024, "sexo": "M", "nome": ""},
    }
    _conteudo, textos = textos_de(
        [
            acasalamento("do fundo 7", "M", "F"),
            acasalamento("", "S", ""),
        ],
        aves,
    )

    ok(
        "Gaiola do fundo 7" in textos and "Gaiola Gaiola" not in textos,
        "quem escreve o nome da gaiola não vê “Gaiola Gaiola”",
    )
    ok("Acasalamento sem gaiola" in textos, "sem gaiola informada")
    # O nome longo do macho é cortado; a fêmea vem inteira depois dele.
    linha = next(t for t in textos if "FEMEA-7" in t and "×" in t)
    ok(linha.startswith("MACHAO-1/2024 · Nome muito") and "..." in linha, f"nome longo do macho é cortado: {linha!r}")
    ok(linha.endswith("× FEMEA-7/2024 · FêmeaSete"), f"a fêmea não some: {linha!r}")
    sozinho = next(t for t in textos if "SOZINHO-9" in t and "×" in t)
    ok(sozinho.endswith("× -"), f"sem fêmea cadastrada: {sozinho!r}")

    _conteudo, textos = textos_de([acasalamento("1", "", "")], aves, perfil={})
    ok(not any("João" in t or "Canaril" in t for t in textos), "Perfil vazio: sem faixa")
    ok("- × -" in textos, "casal em branco (sem travessão: a fonte não o tem)")


def test_sem_acasalamento():
    conteudo = reproducao_pdf.gerar_ficha([], {}.get, PERFIL, ano=2026, emitido_em=EMITIDO)
    textos = _pdf.textos(conteudo)
    ok(conteudo.count(b"/Type /Page\n") == 1, "uma página")
    ok(
        "FICHA DE ANOTAÇÕES" in textos and "Nenhum acasalamento neste ano." in textos,
        "a folha explica que não há o que imprimir",
    )
    ok(reproducao_pdf.nome_do_arquivo() == "Ficha-de-anotacoes.pdf", "nome sem ano")


def main():
    return _suitec.main(globals())


if __name__ == "__main__":
    sys.exit(main())
