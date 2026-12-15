# ============================================================
# tests/test_reproducao.py — regras da reprodução e filhotes
# ------------------------------------------------------------
# As regras puras de services/domain.py (acasalamentos do ano, linha do
# tempo, anilhas em sequência, nome da gaiola) e o lote de filhotes no
# banco local (services/plantel_store.py): entra inteiro ou não entra.
# Uso: python tests/test_reproducao.py
# ============================================================
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _isolated  # noqa: F401 — dados fictícios, rede bloqueada, sessão de teste
import _suitec
from services import domain, session_scope
from services.plantel_store import AcaoInvalida, PlantelStore, _arquivo

_verificacoes = 0


# Via(s) de tools/vias.py coberta(s) por cada bloco (lido por tools/testar_vias.py).
COBERTURA = {
    "test_acasalamentos_do_ano": ["R01"],
    "test_etapa_e_linha_do_tempo": ["R04"],
    "test_anilhas_em_sequencia": ["R05"],
    "test_filhotes_entram_inteiros": ["R05", "R06"],
    "test_excluir_acasalamento_mantem_os_pais": ["R07"],
}


def ok(condicao, mensagem):
    global _verificacoes
    _verificacoes += 1
    if not condicao:
        raise AssertionError(mensagem)


def novo_store():
    session_scope.activate(session_scope.owner_id("test-reproducao"))
    caminho = _arquivo()
    if caminho.exists():
        caminho.unlink()
    return PlantelStore().carregar()


def criar(store, anilha, ano=2026, sexo="", **campos):
    return store.salvar_ave({"anilha": anilha, "ano": ano, "sexo": sexo, **campos})


def erro_de(funcao):
    """Levanta a exceção de validação e devolve os erros {campo: mensagem}."""
    try:
        funcao()
    except domain.ValidationError as err:
        return err.erros
    raise AssertionError("a validação deveria ter recusado")


def test_acasalamentos_do_ano():
    hoje = date(2026, 12, 12)
    lista = [
        {"id": "a", "gaiola": "12", "data_juntou": "2026-08-01"},
        {"id": "b", "gaiola": "13", "data_juntou": "2026-08-05"},
        {"id": "c", "gaiola": "3", "data_juntou": "2025-08-01"},
        {"id": "d", "gaiola": "", "data_juntou": ""},
        {"id": "e", "gaiola": "9", "data_juntou": "2026-08-05", "deleted": True},
    ]
    ok(
        [m["id"] for m in domain.acasalamentos_do_ano(lista, 2026, hoje)] == ["b", "a", "d"],
        "os de 2026, do mais recente ao mais antigo; sem data, no ano corrente; excluído fora",
    )
    ok([m["id"] for m in domain.acasalamentos_do_ano(lista, 2025, hoje)] == ["c"], "só os do ano pedido")
    ok(domain.acasalamentos_do_ano(lista, 2024, hoje) == [], "ano sem acasalamento: lista vazia")
    ok(domain.acasalamentos_do_ano([], 2026, hoje) == [], "plantel sem acasalamento")

    ok(domain.rotulo_gaiola({"gaiola": "12"}) == "Gaiola 12", "gaiola numerada")
    ok(domain.rotulo_gaiola({"gaiola": " do fundo 7 "}) == "Gaiola do fundo 7", "gaiola com nome")
    ok(
        domain.rotulo_gaiola({"gaiola": "Gaiola do fundo 7"}) == "Gaiola do fundo 7",
        "quem já escreveu “gaiola” não vê repetido",
    )
    ok(domain.rotulo_gaiola({}) == "Acasalamento sem gaiola", "sem gaiola informada")


def test_etapa_e_linha_do_tempo():
    acasalamento = {
        "data_juntou": "2026-08-01",
        "data_postura": "2026-08-20",
        "num_ovos": 3,
        "data_choca": "2026-08-23",
        "data_nascimento": "2026-09-10",
        "num_filhotes": 5,
        "data_separacao": "",
    }
    etapas = domain.linha_do_tempo(acasalamento)
    ok([e["campo"] for e in etapas] == list(domain.DATAS_ACASALAMENTO), "as 5 etapas, na ordem da ficha de anotações")
    ok(
        [e["rotulo"] for e in etapas]
        == ["Data em que juntou", "Início da postura", "Início da choca", "Nascimento", "Data da separação"],
        "cada uma com o seu nome",
    )
    ok(
        [e["data"] for e in etapas] == ["2026-08-01", "2026-08-20", "2026-08-23", "2026-09-10", ""],
        "a data de cada etapa",
    )
    ok(
        [e["dias"] for e in etapas] == [None, 19, 3, 18, None],
        "dias desde a etapa anterior: o criador vê quanto tempo cada fase levou",
    )
    ok(
        etapas[1]["detalhe"] == "3 ovo(s)" and etapas[3]["detalhe"] == "5 filhote(s)",
        "ovos na postura e filhotes no nascimento",
    )
    ok(
        etapas[0]["detalhe"] == "" and etapas[2]["detalhe"] == "" and etapas[4]["detalhe"] == "",
        "as outras etapas não têm detalhe",
    )
    ok(
        domain.linha_do_tempo(acasalamento, filhos=2)[3]["detalhe"] == "2 filhote(s) cadastrado(s)",
        "filhotes já cadastrados valem mais que a contagem digitada",
    )

    # Etapa pulada: os dias contam da última etapa datada.
    salto = domain.linha_do_tempo({"data_juntou": "2026-08-01", "data_choca": "2026-08-15"})
    ok(salto[1]["dias"] is None and salto[2]["dias"] == 14, "sem postura informada, a choca conta desde a junta")
    ok(domain.linha_do_tempo({})[0]["data"] == "", "acasalamento sem datas")
    ok(
        domain.linha_do_tempo({"data_juntou": "31/08/2026"})[0]["data"] == "",
        "data ilegível não derruba a linha do tempo",
    )

    # A última etapa alcançada, para a faixa do card.
    faixa = domain.etapa_acasalamento
    ok(faixa({}) == "Sem data", "nada informado")
    ok(faixa({"data_juntou": "2026-08-01"}) == "Juntos", "só juntaram")
    ok(faixa({"data_juntou": "2026-08-01", "data_postura": "2026-08-20"}) == "Postura", "postura sem contagem")
    ok(faixa({"data_postura": "2026-08-20", "num_ovos": 4}) == "Postura · 4 ovo(s)", "postura com ovos")
    ok(faixa({"data_choca": "2026-08-23"}) == "Choca", "choca")
    ok(faixa({"data_nascimento": "2026-09-10"}) == "Nasceram", "nascimento sem contagem")
    ok(faixa({"data_nascimento": "2026-09-10", "num_filhotes": 3}) == "3 filhote(s)", "contagem digitada")
    ok(
        faixa({"data_nascimento": "2026-09-10", "num_filhotes": 5}, filhos=2) == "2 filhote(s)",
        "filhotes cadastrados valem mais",
    )
    ok(faixa({"data_nascimento": "2026-09-10", "data_separacao": "2026-09-30"}) == "Separados", "a separação encerra")


def test_anilhas_em_sequencia():
    prefs = {"sigla_anilha": "CIC", "numero_criador": "054"}
    plantel = [
        {"anilha": "CIC054003", "ano": 2024, "deleted": False},
        {"anilha": "CIC054007", "ano": 2024, "deleted": False},
        {"anilha": "CIC054050", "ano": 2023, "deleted": False},
        {"anilha": "CIC054099", "ano": 2024, "deleted": True},
    ]
    ok(
        domain.proximas_anilhas(plantel, prefs, 2024, 3) == ["CIC054008", "CIC054009", "CIC054010"],
        "as próximas em sequência, depois da maior do ano (excluída não conta)",
    )
    ok(domain.proximas_anilhas(plantel, prefs, 2024) == ["CIC054008"], "uma por padrão")
    ok(
        domain.proxima_anilha(plantel, prefs, 2024) == ("CIC054008", "CIC054", 8),
        "a sugestão única do cadastro segue igual",
    )
    ok(domain.proximas_anilhas([], prefs, 2027, 2) == ["CIC054001", "CIC054002"], "primeiras do ano novo")
    ok(domain.proximas_anilhas(plantel, {}, 2024, 2) == ["", ""], "sem modelo de anilha no Perfil, não sugere")
    ok(domain.proximas_anilhas(plantel, prefs, 2024, 0) == [], "nenhuma pedida, nenhuma devolvida")


def test_filhotes_entram_inteiros():
    store = novo_store()
    pai = criar(store, "PAI-1", 2024, "M")
    mae = criar(store, "MAE-1", 2024, "F")
    acasalamento = store.salvar_acasalamento(
        {
            "gaiola": "12",
            "macho_id": pai["id"],
            "femea_id": mae["id"],
            "data_juntou": "2026-08-01",
            "data_nascimento": "2026-09-10",
        }
    )
    store.salvar_preferencias({"sigla_anilha": "CIC", "numero_criador": "054"})
    criar(store, "CIC054001", 2026)
    ok(store.sugestoes_de_anilha(2026, 3) == ["CIC054002", "CIC054003", "CIC054004"], "sugere as três seguintes")

    # Anilha repetida dentro do próprio lote: nada entra; o erro aponta a linha.
    erros = erro_de(
        lambda: store.registrar_filhotes(
            acasalamento["id"],
            [
                {"anilha": "CIC054002", "ano": 2026, "sexo": "M"},
                {"anilha": "CIC054003", "ano": 2026},
                {"anilha": "cic054002", "ano": 2026},
            ],
        )
    )
    ok(erros == {"anilha_3": "Anilha repetida neste lote"}, f"o erro aponta o 3.º filhote, já em caixa alta: {erros}")
    ok(len(store.aves()) == 3, "nenhum filhote foi gravado")

    # Anilha que já existe no plantel e campo em falta: idem, cada um na sua linha.
    erros = erro_de(
        lambda: store.registrar_filhotes(
            acasalamento["id"], [{"anilha": "CIC054002", "ano": 2026}, {"anilha": "CIC054001", "ano": 2026}]
        )
    )
    ok(
        list(erros) == ["anilha_2"] and "Já existe" in erros["anilha_2"],
        f"anilha repetida do plantel aponta o 2.º filhote: {erros}",
    )
    erros = erro_de(lambda: store.registrar_filhotes(acasalamento["id"], [{"anilha": " ", "ano": 2026}]))
    ok(list(erros) == ["anilha_1"] and "obrigat" in erros["anilha_1"], f"anilha em branco aponta o 1.º: {erros}")
    ok(len(store.aves()) == 3, "continua sem gravar nada")

    # Lote certo: entra inteiro, cada filhote já ligado ao casal.
    criadas = store.registrar_filhotes(
        acasalamento["id"],
        [
            {"anilha": "CIC054002", "ano": 2026, "sexo": "M", "nome": "Primeiro"},
            {"anilha": "CIC054003", "ano": 2026, "sexo": "F", "data_nascimento": "2026-09-12"},
        ],
    )
    ok(len(criadas) == 2 and len(store.aves()) == 5, "dois filhotes criados")
    primeiro, segundo = (store.ave(f["id"]) for f in criadas)
    ok(
        primeiro["pai_id"] == pai["id"]
        and primeiro["mae_id"] == mae["id"]
        and primeiro["mating_id"] == acasalamento["id"],
        "ligado ao pai, à mãe e à gaiola",
    )
    ok(
        primeiro["entrada_tipo"] == "NASCIMENTO"
        and primeiro["data_nascimento"] == "2026-09-10"
        and primeiro["entrada_data"] == "2026-09-10",
        "nasceu no plantel, na data do acasalamento",
    )
    ok(segundo["data_nascimento"] == "2026-09-12", "a data própria do filhote vale mais que a do acasalamento")
    ok(len([a for a in store.para_envio() if a["entity"] == "bird"]) == 5, "os filhotes entram na fila de envio")
    ok(store.sugestoes_de_anilha(2026, 2) == ["CIC054004", "CIC054005"], "depois do lote, a sequência segue")
    try:
        store.registrar_filhotes("acasalamento-que-nao-existe", [{"anilha": "X1", "ano": 2026}])
    except AcaoInvalida as err:
        ok("não encontrado" in str(err), "acasalamento inexistente é recusado")
    else:
        raise AssertionError("filhote de acasalamento inexistente foi aceito")


def test_excluir_acasalamento_mantem_os_pais():
    store = novo_store()
    pai = criar(store, "PAI-1", 2024, "M")
    mae = criar(store, "MAE-1", 2024, "F")
    acasalamento = store.salvar_acasalamento(
        {"gaiola": "12", "macho_id": pai["id"], "femea_id": mae["id"], "data_juntou": "2026-08-01"}
    )
    filha = criar(store, "F1", 2026, "F", pai_id=pai["id"], mae_id=mae["id"], mating_id=acasalamento["id"])
    store.excluir_acasalamento(acasalamento["id"])
    ok(store.acasalamento(acasalamento["id"]) is None, "acasalamento excluído")
    lida = store.ave(filha["id"])
    ok(lida["pai_id"] == pai["id"] and lida["mae_id"] == mae["id"], "o filhote continua com pai e mãe")
    ok(lida["mating_id"] == "", "só o vínculo com a gaiola sai")
    ok(filha["id"] in [r["id"] for r in store.para_envio()], "a alteração do filhote vai para o servidor")


def main():
    return _suitec.main(globals())


if __name__ == "__main__":
    sys.exit(main())
