# ============================================================
# tests/test_paleta_pdf.py — As cores dos documentos em PDF
# ------------------------------------------------------------
# O destaque dos documentos do app é o preto da marca (#09090B), o
# mesmo do site e do servidor. Garante que o roxo que eles usavam não
# volta: o pedigree e a ficha de anotações saem com a tinta e sem
# nenhuma das duas cores antigas.
# Uso: python tests/test_paleta_pdf.py
# ============================================================
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _isolated  # noqa: F401
import _pdf
import _suitec
from services import pedigree_pdf, reproducao_pdf

_verificacoes = 0


# Via(s) de tools/vias.py coberta(s) por cada bloco (lido por tools/testar_vias.py).
COBERTURA = {
    "test_pedigree_e_ficha_saem_na_tinta": ["G04", "R08"],
}

# Escritos aqui de propósito (e não lidos das constantes): se alguém trocar a
# constante por um roxo, é este teste que reprova.
TINTA = (9, 9, 11)
ROXOS = {(124, 58, 237), (76, 29, 149)}


def ok(condicao, mensagem):
    global _verificacoes
    _verificacoes += 1
    if not condicao:
        raise AssertionError(mensagem)


def confere(documento, conteudo):
    cores = _pdf.cores(conteudo)
    ok(TINTA in cores, f"{documento} não usa a tinta da marca: {sorted(cores)}")
    sobrou = cores & ROXOS
    ok(not sobrou, f"{documento} ainda sai com o roxo {sorted(sobrou)}")


def test_pedigree_e_ficha_saem_na_tinta():
    aves = {
        f"A{n}": {"id": f"A{n}", "anilha": f"CIC{n:06d}", "ano": 2024, "nome": "", "sexo": "M" if n % 2 else "F"}
        for n in range(1, 13)
    }
    ave = dict(aves["A1"], ano=2026, pai_id="A3", mae_id="A4")
    perfil = {"nome_criador": "João da Silva", "nome_canaril": "Canaril Aurora", "clube": "FOB"}
    confere("o pedigree", pedigree_pdf.gerar(ave, aves.get, perfil))
    # Cinco acasalamentos: o quinto abre a segunda página, que leva a faixa fina no topo.
    lista = [
        {"id": f"m-{n}", "gaiola": str(n), "macho_id": f"A{n}", "femea_id": f"A{n + 1}", "data_juntou": "2026-08-01"}
        for n in range(1, 6)
    ]
    confere("a ficha de anotações", reproducao_pdf.gerar_ficha(lista, aves.get, perfil, ano=2026))


def main():
    return _suitec.main(globals())


if __name__ == "__main__":
    sys.exit(main())
