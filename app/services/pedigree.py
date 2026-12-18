# ============================================================
# services/pedigree.py — Genealogia (ancestrais de uma ave)
# ------------------------------------------------------------
# Funções PURAS sobre os registros. Tolerante a referências pendentes:
# pai ou mãe que ainda não chegaram de outro aparelho aparecem como
# "não encontrado" e se resolvem sozinhos quando o registro sincronizar.
#
# Nó da árvore: {"ave": registro|None, "estado": "ok"|"nao_encontrado"|"ciclo",
#                "id": str, "pais": [nó do pai, nó da mãe]}
# "pais" é [None, None] quando nada mais é conhecido; um ancestral não
# informado é None.
# ============================================================

from services.i18n import Rotulos, t

# Gerações de ANCESTRAIS mostradas, como a planilha: pais, avós, bisavós e
# tataravós. Somando a própria ave, o pedigree tem GERACOES + 1 linhas.
GERACOES = 4

ROTULO_ESTADO = Rotulos(
    {
        "nao_encontrado": "Não encontrada no plantel",
        "ciclo": "Parentesco em ciclo",
    }
)


def _subarvore(ave_id, obter_ave, geracoes, caminho, nivel):
    if not ave_id:
        return None
    if ave_id in caminho:
        return {"ave": None, "estado": "ciclo", "id": ave_id, "pais": [None, None]}
    ave = obter_ave(ave_id)
    if ave is None:
        return {"ave": None, "estado": "nao_encontrado", "id": ave_id, "pais": [None, None]}
    caminho = caminho | {ave_id}
    no = {"ave": ave, "estado": "ok", "id": ave_id, "pais": [None, None]}
    if nivel < geracoes:
        no["pais"] = [
            _subarvore(ave.get("pai_id"), obter_ave, geracoes, caminho, nivel + 1),
            _subarvore(ave.get("mae_id"), obter_ave, geracoes, caminho, nivel + 1),
        ]
    return no


def arvore(ave_id, obter_ave, geracoes=GERACOES):
    """Árvore binária de ancestrais da ave; None se a ave não existe."""
    if not ave_id or obter_ave(ave_id) is None:
        return None
    return _subarvore(ave_id, obter_ave, geracoes, frozenset(), 0)


def tabela(ave_id, obter_ave, geracoes=GERACOES):
    """Gerações em listas, na ordem clássica do pedigree:
    [[ave], [pai, mãe], [avô paterno, avó paterna, avô materno, avó materna], ...].
    Gerações inteiramente vazias no fim são cortadas."""
    raiz = arvore(ave_id, obter_ave, geracoes)
    if raiz is None:
        return []
    niveis, atual = [[raiz]], [raiz]
    for _ in range(geracoes):
        seguinte = []
        for no in atual:
            if no is None:
                seguinte.extend([None, None])
            else:
                seguinte.extend(no["pais"])
        if not any(seguinte):
            break
        niveis.append(seguinte)
        atual = seguinte
    return niveis


def geracoes_conhecidas(niveis) -> int:
    """Quantas gerações têm pelo menos uma ave de fato conhecida."""
    return sum(1 for nivel in niveis if any(no and no["ave"] for no in nivel))


def linhas(ave_id, obter_ave, geracoes=GERACOES):
    """tabela() como se mostra ao criador: a linha dos pais aparece sempre —
    pai e mãe em branco entram como “não informado”, para ficar claro que
    a filiação não foi cadastrada."""
    niveis = tabela(ave_id, obter_ave, geracoes)
    if len(niveis) == 1:
        niveis.append([None, None])
    return niveis


def posicoes_arvore(raiz, largura_no=120, altura_no=52, espaco_x=30, espaco_y=10, margem=16, altura_minima=0) -> dict:
    """Onde cada nó fica na árvore e as ligações entre a ave e seus pais.

    A ave fica à esquerda e cada geração de ancestrais vira uma coluna à
    direita. Só entram os pais informados: uma árvore cheia de casas vazias
    não caberia na tela. O pai fica acima da mãe.

    Devolve {"nos": [{"no", "x", "y", "nivel"}], "ligacoes": [(x, y, largura,
    altura)], "largura", "altura"} — barras finas que, juntas, ligam cada
    ave aos pais. Árvore menor que `altura_minima` vem centrada na altura.
    """
    nos, ligacoes = [], []
    folhas = [0]  # contador de "vagas" verticais já usadas
    colocados = {}  # id do nó → (x, y)

    def _visitar(no, nivel):
        pais = [pai for pai in no["pais"] if pai]
        if pais:
            ys = [_visitar(pai, nivel + 1) for pai in pais]
            y = sum(ys) / len(ys)
        else:
            y = folhas[0]
            folhas[0] += 1
        x = margem + nivel * (largura_no + espaco_x)
        y_px = margem + y * (altura_no + espaco_y)
        item = {"no": no, "x": x, "y": y_px, "nivel": nivel}
        nos.append(item)
        colocados[id(no)] = (x, y_px)
        return y

    _visitar(raiz, 0)

    for item in nos:
        no = item["no"]
        pais = [pai for pai in no["pais"] if pai]
        if not pais:
            continue
        x, y = item["x"], item["y"]
        centro = y + altura_no / 2
        meio = x + largura_no + espaco_x / 2
        ligacoes.append((x + largura_no, centro - 1, espaco_x / 2, 2))
        centros = [colocados[id(pai)][1] + altura_no / 2 for pai in pais]
        if len(centros) > 1:
            ligacoes.append((meio - 1, min(centros), 2, max(centros) - min(centros)))
        for centro_pai in centros:
            ligacoes.append((meio, centro_pai - 1, espaco_x / 2, 2))

    largura = max(i["x"] + largura_no for i in nos) + margem
    altura = max(i["y"] + altura_no for i in nos) + margem
    if altura < altura_minima:
        # Árvore pequena: desce para o meio da área, sem tocar nas ligações.
        desce = (altura_minima - altura) / 2
        for item in nos:
            item["y"] += desce
        ligacoes = [(x, y + desce, w, h) for x, y, w, h in ligacoes]
        altura = altura_minima
    nos.sort(key=lambda item: (item["nivel"], item["y"]))
    return {"nos": nos, "ligacoes": ligacoes, "largura": largura, "altura": altura}


def descricao(no) -> str:
    """Texto curto de uma célula vazia da tabela."""
    if no is None:
        return t("Não informado")
    return ROTULO_ESTADO.get(no.get("estado"), "")


def titulos_geracoes(quantidade) -> list:
    nomes = [t("Ave"), t("Pais"), t("Avós"), t("Bisavós"), t("Tataravós")]
    return nomes[:quantidade] + [t("{a0}ª geração", a0=n + 1) for n in range(len(nomes), quantidade)]
