# ============================================================
# tests/test_pedigree.py — genealogia (ancestrais de uma ave)
# ------------------------------------------------------------
# Funções puras de services/pedigree.py sobre um plantel em memória.
# Uso: python tests/test_pedigree.py
# ============================================================
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _isolated  # noqa: F401

import _suitec

from services import pedigree

_verificacoes = 0


# Via(s) de tools/vias.py coberta(s) por cada bloco (lido por tools/testar_vias.py).
COBERTURA = {
    "test_quatro_geracoes": ["G01"],
    "test_pais_nao_informados": ["G03"],
    "test_referencia_pendente_e_ciclo": ["G03", "P06"],
    "test_linhas_da_tabela": ["G01", "G03"],
    "test_posicoes_da_arvore": ["G02"],
}

def ok(condicao, mensagem):
    global _verificacoes
    _verificacoes += 1
    if not condicao:
        raise AssertionError(mensagem)


def plantel_completo():
    """Sujeito + 4 gerações de ancestrais (31 aves no total)."""
    plantel = {}

    def add(chave, pai="", mae=""):
        plantel[chave] = {"id": chave, "pai_id": pai, "mae_id": mae, "deleted": False}

    # Tataravós (pais dos bisavós): 16 aves sem pais conhecidos
    for bisavo in ("PPP", "PPM", "PMP", "PMM", "MPP", "MPM", "MMP", "MMM"):
        add(bisavo + "P")
        add(bisavo + "M")
    # Bisavós
    for bisavo in ("PPP", "PPM", "PMP", "PMM", "MPP", "MPM", "MMP", "MMM"):
        add(bisavo, bisavo + "P", bisavo + "M")
    # Avós, pais e sujeito
    add("PP", "PPP", "PPM")
    add("PM", "PMP", "PMM")
    add("MP", "MPP", "MPM")
    add("MM", "MMP", "MMM")
    add("P", "PP", "PM")
    add("M", "MP", "MM")
    add("S", "P", "M")
    obter = lambda ave_id: plantel.get(ave_id)
    return plantel, obter


def test_quatro_geracoes():
    _plantel, obter = plantel_completo()
    niveis = pedigree.tabela("S", obter)
    ok([len(n) for n in niveis] == [1, 2, 4, 8, 16],
       f"a ave + pais, avós, bisavós e tataravós: {[len(n) for n in niveis]}")
    ok(niveis[0][0]["ave"]["id"] == "S", "primeira linha é a própria ave")
    ok([n["ave"]["id"] for n in niveis[1]] == ["P", "M"], "pai antes da mãe")
    ok([n["ave"]["id"] for n in niveis[2]] == ["PP", "PM", "MP", "MM"],
       "avós na ordem: pais do pai, pais da mãe")
    ok([n["ave"]["id"] for n in niveis[3]] == ["PPP", "PPM", "PMP", "PMM",
                                                "MPP", "MPM", "MMP", "MMM"], "bisavós")
    ok(pedigree.geracoes_conhecidas(niveis) == 5, "cinco gerações conhecidas")
    ok(pedigree.titulos_geracoes(5) == ["Ave", "Pais", "Avós", "Bisavós", "Tataravós"],
       "títulos das linhas")


def test_pais_nao_informados():
    plantel = {"S": {"id": "S", "pai_id": "", "mae_id": ""},
               "P": {"id": "P", "pai_id": "", "mae_id": "M"},
               "M": {"id": "M", "pai_id": "", "mae_id": ""}}
    obter = lambda ave_id: plantel.get(ave_id)
    ok(pedigree.tabela("S", obter) == [[pedigree.arvore("S", obter)]],
       "sem pais conhecidos, só a própria ave")
    niveis = pedigree.tabela("P", obter)
    ok(len(niveis) == 2 and niveis[1] == [None, pedigree.arvore("M", obter)],
       "pai ausente é None e a mãe vem na segunda posição")
    ok(pedigree.geracoes_conhecidas(niveis) == 2, "gerações vazias não contam")


def test_referencia_pendente_e_ciclo():
    # Pai que ainda não chegou de outro aparelho.
    pendente = {"S": {"id": "S", "pai_id": "LONGE", "mae_id": ""}}
    no = pedigree.arvore("S", lambda ave_id: pendente.get(ave_id))["pais"][0]
    ok(no["estado"] == "nao_encontrado" and no["id"] == "LONGE" and no["ave"] is None,
       "referência pendente não derruba a árvore")
    ok("Não encontrada" in pedigree.descricao(no), "descrição do ancestral ausente")
    ok(pedigree.descricao(None) == "Não informado", "ancestral não informado")

    # Dado inconsistente vindo de fora: o laço não trava a montagem.
    ciclo = {"A": {"id": "A", "pai_id": "B", "mae_id": ""},
             "B": {"id": "B", "pai_id": "A", "mae_id": ""}}
    arvore = pedigree.arvore("A", lambda ave_id: ciclo.get(ave_id))
    ok(arvore["pais"][0]["ave"]["id"] == "B", "B é pai de A")
    ok(arvore["pais"][0]["pais"][0]["estado"] == "ciclo", "A reaparece como ancestral de si mesmo")
    ok(pedigree.arvore("NADA", lambda ave_id: None) is None, "ave inexistente não tem árvore")


def test_linhas_da_tabela():
    """O que a tabela da Consulta mostra (uma linha por geração)."""
    _plantel, obter = plantel_completo()
    niveis = pedigree.linhas("S", obter)
    ok([len(n) for n in niveis] == [1, 2, 4, 8, 16], "árvore cheia: as mesmas 5 linhas")
    ok(pedigree.titulos_geracoes(len(niveis)) == ["Ave", "Pais", "Avós", "Bisavós", "Tataravós"],
       "na ordem que o criador lê")

    # Ave sem filiação: a linha dos pais aparece, com as duas casas vazias.
    solta = {"S": {"id": "S", "pai_id": "", "mae_id": ""}}
    niveis = pedigree.linhas("S", lambda ave_id: solta.get(ave_id))
    ok(len(niveis) == 2 and niveis[0][0]["ave"]["id"] == "S", "a ave e a linha dos pais")
    ok(niveis[1] == [None, None], "pai e mãe como “não informado”")
    ok(pedigree.descricao(niveis[1][0]) == "Não informado", "texto da casa vazia")

    # Só o pai é conhecido: a mãe continua em branco, sem pular a casa.
    meio = {"S": {"id": "S", "pai_id": "P", "mae_id": ""},
            "P": {"id": "P", "pai_id": "", "mae_id": ""}}
    niveis = pedigree.linhas("S", lambda ave_id: meio.get(ave_id))
    ok(niveis[1][0]["ave"]["id"] == "P" and niveis[1][1] is None, "pai na primeira casa")
    ok(pedigree.linhas("NADA", lambda ave_id: None) == [], "ave inexistente não tem linhas")


def test_posicoes_da_arvore():
    """Onde cada casa fica na árvore da tela (sem se sobrepor)."""
    _plantel, obter = plantel_completo()
    raiz = pedigree.arvore("S", obter)
    arvore = pedigree.posicoes_arvore(raiz, largura_no=100, altura_no=40, espaco_x=20,
                                      espaco_y=10, margem=10)
    nos = arvore["nos"]
    ok(len(nos) == 31, f"uma casa para cada ave: {len(nos)}")
    ok(nos[0]["no"]["id"] == "S" and nos[0]["nivel"] == 0 and nos[0]["x"] == 10,
       "a ave consultada vem primeiro, à esquerda")
    por_id = {item["no"]["id"]: item for item in nos}

    # Cada geração é uma coluna; dentro dela, as casas não se sobrepõem.
    ok({item["nivel"]: item["x"] for item in nos}
       == {nivel: 10 + nivel * 120 for nivel in range(5)}, "5 colunas, uma por geração")
    for nivel in range(5):
        topos = sorted(item["y"] for item in nos if item["nivel"] == nivel)
        ok(all(depois - antes >= 40 for antes, depois in zip(topos, topos[1:])),
           f"casas da geração {nivel + 1} não se sobrepõem: {topos}")
    ok(arvore["largura"] == 10 + 5 * 100 + 4 * 20 + 10, "largura da árvore")
    ok(arvore["altura"] == 10 + 15 * 50 + 40 + 10,
       f"altura comporta as 16 casas da última geração: {arvore['altura']}")

    # O pai fica à direita da ave e acima da mãe; a ave fica entre os dois ramos.
    pai, mae = por_id["P"], por_id["M"]
    ok(pai["x"] == mae["x"] == 10 + 120, "pais na coluna seguinte")
    ok(pai["y"] < mae["y"], "pai acima da mãe")
    ok(pai["y"] < por_id["S"]["y"] < mae["y"], "a ave fica entre os dois ramos")
    ok(len(arvore["ligacoes"]) == 15 * 4,
       f"ligações: saída, barra vertical e duas entradas por ave com pais: {len(arvore['ligacoes'])}")

    # Árvore pequena: só a ave, centrada na altura mínima, sem ligações.
    solta = {"S": {"id": "S", "pai_id": "", "mae_id": ""}}
    arvore = pedigree.posicoes_arvore(pedigree.arvore("S", lambda i: solta.get(i)),
                                      largura_no=100, altura_no=40, espaco_x=20,
                                      espaco_y=10, margem=10, altura_minima=400)
    ok(len(arvore["nos"]) == 1 and arvore["ligacoes"] == [], "sem pais: só a ave, sem linhas")
    ok(arvore["altura"] == 400 and abs(arvore["nos"][0]["y"] - 180) < 1,
       f"a ave vem no meio da área: {arvore['nos'][0]['y']}")
    ok(arvore["largura"] == 120, "largura de uma casa só")

    # Só o pai: os dois lado a lado, na mesma altura.
    meio = {"S": {"id": "S", "pai_id": "P", "mae_id": ""},
            "P": {"id": "P", "pai_id": "", "mae_id": ""}}
    arvore = pedigree.posicoes_arvore(pedigree.arvore("S", lambda i: meio.get(i)),
                                      largura_no=100, altura_no=40, espaco_x=20,
                                      espaco_y=10, margem=10)
    ave, pai = arvore["nos"]
    ok(pai["x"] - ave["x"] == 120 and pai["y"] == ave["y"], "pai ao lado, na mesma altura")
    ok(len(arvore["ligacoes"]) == 2, "duas linhas: da ave e para o pai")

    # Referência que ainda não chegou (ou em ciclo) vira uma casa de aviso.
    longe = {"S": {"id": "S", "pai_id": "LONGE", "mae_id": "SUMIU"}}
    arvore = pedigree.posicoes_arvore(pedigree.arvore("S", lambda i: longe.get(i)))
    estados = [item["no"]["estado"] for item in arvore["nos"]]
    ok(estados[1:] == ["nao_encontrado", "nao_encontrado"],
       f"as casas de aviso entram na árvore: {estados}")


def main():
    return _suitec.main(globals())


if __name__ == "__main__":
    sys.exit(main())
