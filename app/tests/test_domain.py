# ============================================================
# tests/test_domain.py — regras do plantel (validação, consulta, rótulos)
# ------------------------------------------------------------
# As funções de services/domain.py são puras: cada verificação monta um
# plantel pequeno em memória. Uso: python tests/test_domain.py
# ============================================================
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _isolated  # noqa: F401
import _suitec
from services import domain

_verificacoes = 0


# Via(s) de tools/vias.py coberta(s) por cada bloco (lido por tools/testar_vias.py).
COBERTURA = {
    "test_normalizar_ave": ["P05"],
    "test_anilha_unica": ["P05"],
    "test_parentesco": ["P06"],
    "test_acasalamento": ["R03"],
    "test_pode_excluir": ["P09", "P10"],
    "test_totais_e_filtros": ["P01", "P03"],
    "test_proxima_anilha": ["E20", "P04"],
    "test_rotulos": ["P11"],
}


def ok(condicao, mensagem):
    global _verificacoes
    _verificacoes += 1
    if not condicao:
        raise AssertionError(mensagem)


def erro_esperado(funcao, campo, *args, **kwargs):
    """Exige ValidationError com mensagem em `campo`; devolve os erros."""
    try:
        funcao(*args, **kwargs)
    except domain.ValidationError as err:
        ok(campo in err.erros, f"esperava erro em {campo}, veio {err.erros}")
        return err.erros
    raise AssertionError(f"esperava ValidationError em {campo}")


def ave(anilha, ano, sexo="", **campos):
    return {
        "entity": "bird",
        "id": campos.pop("id", anilha),
        "updated_at": "",
        "deleted": False,
        **domain.CAMPOS_AVE,
        "anilha": anilha,
        "ano": ano,
        "sexo": sexo,
        **campos,
    }


def obter(plantel):
    return lambda ave_id: next((a for a in plantel if a["id"] == ave_id and not a.get("deleted")), None)


def test_normalizar_ave():
    erros = {}
    campos = domain.normalizar_ave(
        {
            "anilha": "  cic 054 001 ",
            "ano": "2024",
            "nome": "  Pintado   Verde ",
            "sexo": "M",
            "data_nascimento": "2024-10-20",
            "ativa": True,
            "saida_tipo": "VENDA",
            "saida_data": "2025-01-05",
        },
        erros,
    )
    ok(not erros, f"erros inesperados: {erros}")
    ok(campos["anilha"] == "CIC054001", "anilha vai em maiúsculas, sem espaços")
    ok(campos["ano"] == 2024, "ano vira inteiro")
    ok(campos["nome"] == "Pintado Verde", "nome sem espaços duplicados")
    ok(campos["ativa"] is False, "ave vendida não está mais no plantel")
    ok(domain.normalizar_ave({"anilha": "A1", "ano": 2024}, {})["ativa"] is True, "sem saída, a ave está no plantel")

    erros = {}
    domain.normalizar_ave(
        {"anilha": "", "ano": "x", "sexo": "Z", "cor": "x" * 61, "data_nascimento": "20/10/2024"}, erros
    )
    ok("anilha" in erros and "ano" in erros and "sexo" in erros, f"campos inválidos: {erros}")
    ok("cor" in erros, "cor acima do limite é recusada")
    ok("data_nascimento" in erros, "data fora do formato ISO é recusada")


def test_anilha_unica():
    plantel = [ave("CIC054001", 2024), ave("CIC054001", 2023, id="outra")]
    obter_ave = obter(plantel)
    erro_esperado(domain.validar_ave, "anilha", {"anilha": "cic054001", "ano": 2024}, obter_ave, lambda: plantel)
    # Mesma anilha em outro ano é permitida.
    domain.validar_ave({"anilha": "CIC054001", "ano": 2025}, obter_ave, lambda: plantel)
    # A própria ave, ao ser editada, não colide com ela mesma.
    domain.validar_ave(
        {"id": "CIC054001", "anilha": "CIC054001", "ano": 2024, "nome": "Novo nome"}, obter_ave, lambda: plantel
    )


def test_parentesco():
    pai = ave("P", 2022, "M")
    mae = ave("M", 2022, "F")
    filha = ave("F1", 2024, "F", pai_id="P", mae_id="M")
    plantel = [pai, mae, filha]
    obter_ave = obter(plantel)

    erro_esperado(
        domain.validar_ave,
        "mae_id",
        {"anilha": "X", "ano": 2024, "pai_id": "P", "mae_id": "P"},
        obter_ave,
        lambda: plantel,
    )
    erro_esperado(
        domain.validar_ave,
        "pai_id",
        {"anilha": "X", "ano": 2024, "pai_id": "M", "mae_id": "M"},
        obter_ave,
        lambda: plantel,
    )
    erro_esperado(
        domain.validar_ave,
        "pai_id",
        {"id": "P", "anilha": "P", "ano": 2022, "sexo": "M", "pai_id": "P"},
        obter_ave,
        lambda: plantel,
    )
    erro_esperado(
        domain.validar_ave, "mae_id", {"anilha": "X", "ano": 2024, "mae_id": "nao-existe"}, obter_ave, lambda: plantel
    )
    # A filha como pai/mãe do próprio pai fecha um ciclo na genealogia.
    erro_esperado(
        domain.validar_ave,
        "mae_id",
        {"id": "P", "anilha": "P", "ano": 2022, "sexo": "M", "mae_id": "F1"},
        obter_ave,
        lambda: plantel,
    )
    ok(domain.descendentes("P", plantel) == {"F1"}, "descendentes de P")
    ok(domain.descendentes("F1", plantel) == set(), "F1 não tem descendentes")


def test_acasalamento():
    plantel = [ave("P", 2022, "M"), ave("M", 2022, "F")]
    obter_ave = obter(plantel)
    campos = domain.validar_acasalamento(
        {
            "gaiola": "G12",
            "macho_id": "P",
            "femea_id": "M",
            "data_juntou": "2026-08-01",
            "data_postura": "2026-08-10",
            "data_choca": "2026-08-13",
            "num_ovos": "3",
            "num_filhotes": 2,
            "data_nascimento": "2026-08-28",
            "data_separacao": "2026-09-20",
        },
        obter_ave,
    )
    ok(campos["num_ovos"] == 3 and campos["num_ovos"] != "3", "nº de ovos vira inteiro")
    ok(campos["gaiola"] == "G12", "gaiola preservada")

    erro_esperado(domain.validar_acasalamento, "macho_id", {"femea_id": "M"}, obter_ave)
    erro_esperado(domain.validar_acasalamento, "femea_id", {"macho_id": "P"}, obter_ave)
    erro_esperado(domain.validar_acasalamento, "femea_id", {"macho_id": "M", "femea_id": "P"}, obter_ave)
    erro_esperado(domain.validar_acasalamento, "femea_id", {"macho_id": "P", "femea_id": "P"}, obter_ave)
    erro_esperado(
        domain.validar_acasalamento,
        "data_postura",
        {"macho_id": "P", "femea_id": "M", "data_juntou": "2026-08-10", "data_postura": "2026-08-01"},
        obter_ave,
    )
    erro_esperado(
        domain.validar_acasalamento, "num_ovos", {"macho_id": "P", "femea_id": "M", "num_ovos": 150}, obter_ave
    )


def test_pode_excluir():
    plantel = [ave("P", 2022, "M"), ave("F1", 2024, "F", pai_id="P"), ave("S", 2023, "M")]
    acasalamentos = [{"id": "m1", "macho_id": "S", "femea_id": ""}]
    ok(
        "pai ou mãe" in domain.pode_excluir_ave(plantel[0], plantel, acasalamentos),
        "ave com filhos não pode ser excluída",
    )
    ok(
        "acasalamento" in domain.pode_excluir_ave(plantel[2], plantel, acasalamentos),
        "ave em acasalamento não pode ser excluída",
    )
    ok(domain.pode_excluir_ave(plantel[1], plantel, acasalamentos) == "", "ave sem vínculos pode ser excluída")


def test_totais_e_filtros():
    hoje_ano = 2026
    plantel = [
        ave("A1", 2026, "M"),
        ave("A2", 2026, "F"),
        ave("A3", 2026, "F"),
        ave("A4", 2025, "M", ativa=False),
        ave("A5", 2025, "", saida_tipo="OBITO", ativa=False),
        ave("A6", 2025, "F", deleted=True),
    ]
    ok(
        domain.total_plantel(plantel) == {"total": 3, "machos": 1, "femeas": 2},
        "plantel conta só aves ativas e não excluídas",
    )
    ok(domain.total_filhotes(plantel, hoje_ano) == {"total": 3, "machos": 1, "femeas": 2}, "filhotes do ano por sexo")
    ok(
        domain.total_filhotes(plantel, 2025) == {"total": 2, "machos": 1, "femeas": 0},
        "filhotes do ano anterior incluem aves que saíram; sexo vazio não conta em nenhum",
    )

    def ids(filtro, texto=""):
        return sorted(a["id"] for a in domain.filtrar_aves(plantel, texto, filtro, hoje_ano))

    ok(ids("TODAS") == ["A1", "A2", "A3", "A4", "A5"], "Todas ignora excluídas")
    ok(ids("ATIVAS") == ["A1", "A2", "A3"], "filtro Ativas")
    ok(ids("INATIVAS") == ["A4", "A5"], "filtro Inativas")
    ok(ids("MACHOS") == ["A1", "A4"], "filtro Machos")
    ok(ids("FEMEAS") == ["A2", "A3"], "filtro Fêmeas (sexo vazio não entra)")
    ok(ids("FILHOTES") == ["A1", "A2", "A3"], "filhotes do ano")
    ok(ids("TODAS", "a5") == ["A5"], "busca por anilha")
    plantel[1]["nome"] = "Estrela"
    ok(ids("TODAS", "estrela") == ["A2"], "busca por nome, sem diferenciar maiúsculas")


def test_proxima_anilha():
    prefs = {"sigla_anilha": "CIC", "numero_criador": "054"}
    plantel = [ave("CIC054001", 2024), ave("CIC054002", 2024), ave("CIC054007", 2024), ave("CIC054050", 2023)]
    ok(domain.proxima_anilha(plantel, prefs, 2024)[0] == "CIC054008", "segue a maior sequência do ano")
    ok(domain.proxima_anilha(plantel, prefs, 2023)[0] == "CIC054051", "por ano")
    ok(domain.proxima_anilha(plantel, {}, 2024)[0] == "", "sem modelo de anilha, não sugere")
    ok(domain.proxima_anilha([], prefs, 2027)[0] == "CIC054001", "primeira do ano")


def test_rotulos():
    ok(domain.anilha({"anilha": "CIC054001", "ano": 2024}) == "CIC054001/2024", "rótulo da anilha")
    ok(domain.nome_ave({"anilha": "A", "ano": 2024, "nome": "Pintado"}) == "Pintado", "apelido tem prioridade")
    ok(domain.data_br("2024-10-20") == "20/10/2024" and domain.data_br("") == "", "data no padrão br")
    ok(domain.status_ave({"saida_tipo": "OBITO"}) == "Óbito", "motivo da saída no card")
    ok(domain.status_ave({}) == "No plantel", "ave sem saída está no plantel")
    erros = {}
    domain.normalizar_prefs({"sigla_anilha": "CI-C", "numero_criador": "05 4"}, erros)
    ok("sigla_anilha" in erros and "numero_criador" in erros, "modelo de anilha só letras e números")
    ok(domain.normalizar_prefs({"sigla_anilha": "cic"}, {})["sigla_anilha"] == "CIC", "sigla em maiúsculas")


def main():
    return _suitec.main(globals())


if __name__ == "__main__":
    sys.exit(main())
