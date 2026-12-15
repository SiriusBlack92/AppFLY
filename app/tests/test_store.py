# ============================================================
# tests/test_store.py — banco local cifrado e regras da sincronização
# ------------------------------------------------------------
# Regra offline do AppFLY: nada se perde e nada é enviado duas vezes.
# Cada bloco parte de um store novo, em diretório próprio e sem rede.
# Uso: python tests/test_store.py
# ============================================================
import os
import sys
from datetime import UTC, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _isolated  # noqa: F401 — dados fictícios, rede bloqueada, sessão de teste
import _suitec
from services import domain, session_scope
from services.plantel_store import AcaoInvalida, PlantelStore, _arquivo, novo_id

_verificacoes = 0


# Via(s) de tools/vias.py coberta(s) por cada bloco (lido por tools/testar_vias.py).
COBERTURA = {
    "test_grava_e_le_cifrado": ["E12"],
    "test_anilha_duplicada": ["P05"],
    "test_excluir_ave": ["P09"],
    "test_excluir_com_vinculos": ["P10"],
    "test_filhotes_ligados_ao_casal": ["R05"],
    "test_ack_por_registro": ["S13", "S02"],
    "test_stale_e_substituidos": ["S04", "S05"],
    "test_recebidos": ["S02"],
    "test_relogio_do_servidor": ["S07"],
    "test_clock_ahead": ["S07"],
    "test_contas_isoladas": ["S12"],
    "test_arquivo_ilegivel": ["E26"],
    "test_preferencias": ["E20"],
}


def ok(condicao, mensagem):
    global _verificacoes
    _verificacoes += 1
    if not condicao:
        raise AssertionError(mensagem)


def criar(store, anilha, ano=2026, sexo="", **campos):
    return store.salvar_ave({"anilha": anilha, "ano": ano, "sexo": sexo, **campos})


def casal(store, macho, femea, **campos):
    return store.salvar_acasalamento(
        {"macho_id": macho["id"], "femea_id": femea["id"], "data_juntou": "2026-08-01", **campos}
    )


def sincronizar(store, *registros):
    """Marca registros como já conhecidos do servidor (ACK do envio)."""
    enviados = store.para_envio()
    store.confirmar_envio(enviados, aplicados=[r["id"] for r in enviados])


def novo_store():
    """Store novo sobre um arquivo limpo: um bloco nunca herda o estado do anterior."""
    session_scope.activate(session_scope.owner_id("test-account"))
    caminho = _arquivo()
    if caminho.exists():
        caminho.unlink()
    return PlantelStore().carregar()


def test_grava_e_le_cifrado():
    store = novo_store()
    ave = criar(store, "CIC054001", sexo="M", nome="Pintado", cor="Verde")
    ok(ave["id"] and len(ave["id"]) == 32, "id gerado no aparelho (uuid)")
    ok(ave["updated_at"].endswith("+00:00"), "carimbo em UTC")
    lida = store.ave(ave["id"])
    ok(lida["anilha"] == "CIC054001" and lida["sexo"] == "M", "o que foi gravado é lido de volta")
    ok(store.pendentes() == 1, "registro novo fica na fila de envio")
    bruto = _arquivo().read_text(encoding="utf-8")
    ok("CIC054001" not in bruto and "Pintado" not in bruto, "o arquivo em disco é cifrado")
    # Recarregar do disco devolve o mesmo plantel.
    ok(len(PlantelStore().carregar().aves()) == 1, "plantel persiste entre sessões")


def test_anilha_duplicada():
    store = novo_store()
    criar(store, "CIC054001", 2026)
    try:
        criar(store, "cic054001", 2026)
    except domain.ValidationError as err:
        ok("anilha" in err.erros, "anilha repetida no mesmo ano é recusada")
    else:
        raise AssertionError("anilha duplicada aceita")
    criar(store, "CIC054001", 2027)
    ok(len(store.aves()) == 2, "anilha repetida em outro ano é aceita")


def test_excluir_ave():
    store = novo_store()
    nunca_enviada = criar(store, "A1", 2026, "M")
    store.excluir_ave(nunca_enviada["id"])
    ok(
        store.ave(nunca_enviada["id"]) is None and store.pendentes() == 0,
        "ave que nunca saiu do aparelho some sem gerar envio",
    )

    enviada = criar(store, "A2", 2026, "M")
    sincronizar(store)
    ok(store.pendentes() == 0, "fila vazia depois do ACK")
    store.excluir_ave(enviada["id"])
    fila = store.para_envio()
    ok(store.ave(enviada["id"]) is None, "ave excluída não aparece mais")
    ok(
        len(fila) == 1 and fila[0]["deleted"] is True and fila[0]["id"] == enviada["id"],
        "ave que está no servidor vira marca de exclusão a enviar",
    )
    store.confirmar_envio(fila, aplicados=[enviada["id"]])
    ok(store.pendentes() == 0, "marca de exclusão cumprida sai da fila")


def test_excluir_com_vinculos():
    store = novo_store()
    pai = criar(store, "P", 2022, "M")
    mae = criar(store, "M", 2022, "F")
    filha = criar(store, "F1", 2024, "F", pai_id=pai["id"], mae_id=mae["id"])
    solteira = criar(store, "S", 2023, "F")
    acasalamento = casal(store, pai, mae)
    try:
        store.excluir_ave(pai["id"])
    except AcaoInvalida as err:
        ok("pai ou mãe" in str(err), "ave com filhos não é excluída")
    else:
        raise AssertionError("ave com filhos foi excluída")
    try:
        store.excluir_ave(solteira["id"])
    except AcaoInvalida:
        raise AssertionError("ave sem vínculos deveria ser excluída") from None
    ok(store.ave(solteira["id"]) is None, "ave sem vínculos é excluída")

    # Excluir o acasalamento mantém pai e mãe dos filhos; só o vínculo some.
    store.excluir_acasalamento(acasalamento["id"])
    ok(store.ave(filha["id"])["mating_id"] == "", "filho perde o vínculo com o acasalamento")
    ok(store.ave(filha["id"])["pai_id"] == pai["id"], "filho continua com o pai")
    ok(store.acasalamento(acasalamento["id"]) is None, "acasalamento excluído")


def test_filhotes_ligados_ao_casal():
    store = novo_store()
    pai = criar(store, "P", 2022, "M")
    mae = criar(store, "M", 2022, "F")
    acasalamento = store.salvar_acasalamento(
        {
            "macho_id": pai["id"],
            "femea_id": mae["id"],
            "data_juntou": "2026-08-01",
            "data_nascimento": "2026-09-10",
            "num_ovos": 3,
        }
    )
    store.salvar_preferencias({"sigla_anilha": "CIC", "numero_criador": "054"})
    ok(store.sugestao_anilha(2026) == "CIC054001", "sugere a primeira anilha do ano")
    filhotes = store.registrar_filhotes(
        acasalamento["id"],
        [
            {"anilha": "CIC054001", "ano": 2026, "sexo": "M", "cor": "Verde"},
            {"anilha": "CIC054002", "ano": 2026, "sexo": "F", "data_nascimento": "2026-09-11"},
        ],
    )
    ok(len(filhotes) == 2, "dois filhotes criados")
    primeiro, segundo = (store.ave(f["id"]) for f in filhotes)
    ok(primeiro["pai_id"] == pai["id"] and primeiro["mae_id"] == mae["id"], "filhote nasce ligado ao pai e à mãe")
    ok(primeiro["mating_id"] == acasalamento["id"], "filhote ligado ao acasalamento")
    ok(
        primeiro["entrada_tipo"] == "NASCIMENTO" and primeiro["ativa"] is True,
        "filhote entra como nascido aqui e ativo",
    )
    ok(primeiro["data_nascimento"] == "2026-09-10", "data do acasalamento como padrão")
    ok(segundo["data_nascimento"] == "2026-09-11", "data própria do filhote prevalece")
    ok(store.sugestao_anilha(2026) == "CIC054003", "sugestão acompanha os filhotes")
    ok(
        sorted(f["id"] for f in store.filhos_de(pai["id"])) == sorted(f["id"] for f in filhotes),
        "filhos do pai pela consulta reversa",
    )
    # Segundo filhote inválido: nenhum entra pela metade.
    try:
        store.registrar_filhotes(
            acasalamento["id"], [{"anilha": "CIC054003", "ano": 2026}, {"anilha": "CIC054003", "ano": 2026}]
        )
    except domain.ValidationError:
        pass
    ok(len(store.filhos_de(pai["id"])) == 2, "lote com erro não grava nenhum filhote")


def test_ack_por_registro():
    store = novo_store()
    a = criar(store, "A1", 2026, "M")
    b = criar(store, "A2", 2026, "M")
    enviados = store.para_envio()
    # O criador edita A1 enquanto o envio estava na rede.
    criar(store, "A3", 2026, "M")
    store.salvar_ave({**store.ave(a["id"]), "nome": "Editado"})
    store.confirmar_envio(enviados, aplicados=[a["id"], b["id"]])
    pendentes = sorted(r["id"] for r in store.para_envio())
    ok(
        pendentes == sorted([a["id"], next(r["id"] for r in store.aves() if r["anilha"] == "A3")]),
        "só sai da fila o que foi aceito E não mudou durante o envio",
    )
    ok(store.ave(b["id"]) is not None, "registro aceito segue no plantel")


def test_stale_e_substituidos():
    store = novo_store()
    a = criar(store, "A1", 2026, "M", nome="Versão local")
    enviados = store.para_envio()
    mais_nova = {
        **enviados[0],
        "nome": "Versão do outro aparelho",
        "updated_at": "2099-01-01T00:00:00.000000+00:00",
        "seq": 5,
    }
    mudou = store.confirmar_envio(enviados, aplicados=[], stale=[mais_nova])
    ok(mudou and store.ave(a["id"])["nome"] == "Versão do outro aparelho", "versão mais recente do servidor prevalece")
    ok(store.pendentes() == 0, "registro resolvido sai da fila")
    substituidos = store.substituidos()
    ok(
        len(substituidos) == 1 and substituidos[0]["registro"]["nome"] == "Versão local",
        "a versão local que perdeu fica guardada",
    )
    ok("seq" not in store.ave(a["id"]), "campo seq não vaza do servidor")
    store.restaurar_substituido(0)
    ok(store.ave(a["id"])["nome"] == "Versão local", "versão guardada volta como edição")
    ok(
        store.pendentes() == 1 and store.ave(a["id"])["updated_at"] > "2099-01-01T00:00:00.000000+00:00",
        "edição restaurada é a mais recente de todas",
    )
    ok(store.substituidos() == [], "item restaurado sai da lista")

    # Edição local feita DEPOIS do envio: é mais nova, segue na fila e vence.
    b = criar(store, "B1", 2026, "F", nome="Primeira versão")
    enviados = store.para_envio()
    store.salvar_ave({**store.ave(b["id"]), "nome": "Editado depois de enviar"})
    store.confirmar_envio(enviados, aplicados=[], stale=[{**enviados[0], "seq": 9}])
    ok(
        store.ave(b["id"])["nome"] == "Editado depois de enviar" and store.pendentes() == 1,
        "edição local mais nova não é atropelada",
    )


def test_recebidos():
    store = novo_store()
    remoto = {
        "entity": "bird",
        "id": novo_id(),
        "updated_at": "2026-10-01T10:00:00.000000+00:00",
        "deleted": False,
        "seq": 3,
        "anilha": "R1",
        "ano": 2026,
        "sexo": "F",
        "cor": "Branca",
        **{k: v for k, v in domain.CAMPOS_AVE.items() if k not in ("anilha", "ano", "sexo", "cor")},
    }
    ok(store.aplicar_recebidos([remoto]) is True, "pull de registro novo muda a tela")
    ok(store.ave(remoto["id"])["anilha"] == "R1", "registro do servidor entra no plantel")
    ok("seq" not in store.ave(remoto["id"]), "seq do servidor não é guardado no registro")
    ok(store.pendentes() == 0, "registro baixado não vai para a fila")
    ok(store.aplicar_recebidos([remoto]) is False, "receber de novo o mesmo registro não muda nada")

    # Edição no servidor de registro sem edição local pendente.
    nova = {**remoto, "seq": 4, "cor": "Amarela", "updated_at": "2026-10-02T10:00:00.000000+00:00"}
    ok(store.aplicar_recebidos([nova]) is True, "atualização do servidor é aplicada")
    ok(store.ave(remoto["id"])["cor"] == "Amarela", "campo atualizado")

    # Exclusão feita em outro aparelho.
    apagada = {**nova, "seq": 5, "deleted": True, "updated_at": "2026-10-03T10:00:00.000000+00:00"}
    store.aplicar_recebidos([apagada])
    ok(store.ave(remoto["id"]) is None, "exclusão do servidor remove a ave")

    # Edição local pendente mais nova: não é atropelada pelo pull.
    local = criar(store, "L1", 2026, "M", nome="Meu nome")
    conflito = {**local, "seq": 6, "nome": "Nome velho do servidor", "updated_at": "2000-01-01T00:00:00.000000+00:00"}
    store.aplicar_recebidos([conflito])
    ok(
        store.ave(local["id"])["nome"] == "Meu nome" and store.pendentes() == 1,
        "edição local pendente mais nova segue na fila",
    )

    # Edição local pendente mais velha: o servidor vence e a local fica guardada.
    conflito = {**local, "seq": 7, "nome": "Nome novo do servidor", "updated_at": "2099-06-01T00:00:00.000000+00:00"}
    store.aplicar_recebidos([conflito])
    ok(
        store.ave(local["id"])["nome"] == "Nome novo do servidor" and store.pendentes() == 0,
        "edição local pendente mais velha é substituída",
    )
    ok(store.substituidos()[-1]["registro"]["nome"] == "Meu nome", "versão local perdida fica guardada")

    # Registro ilegível não derruba o lote.
    store.definir_cursor(7)
    ok(store.cursor() == 7, "cursor do pull")
    store.aplicar_recebidos(
        [
            {"entity": "bird", "id": "x", "updated_at": "lixo"},
            {
                **domain.CAMPOS_AVE,
                "entity": "bird",
                "id": novo_id(),
                "updated_at": "2026-10-05T10:00:00.000000+00:00",
                "deleted": False,
                "anilha": "R2",
                "ano": 2026,
            },
        ]
    )
    ok(any(a["anilha"] == "R2" for a in store.aves()), "registro inválido é ignorado, o resto passa")


def test_relogio_do_servidor():
    store = novo_store()
    a = criar(store, "A1", 2026, "M")
    # O servidor está um dia adiantado em relação ao aparelho.
    amanha = (datetime.now(UTC) + timedelta(days=1)).isoformat()
    store.definir_offset(amanha)
    b = criar(store, "A2", 2026, "M")
    carimbo = datetime.fromisoformat(b["updated_at"])
    ok(
        abs((carimbo - (datetime.now(UTC) + timedelta(days=1))).total_seconds()) < 60,
        "o carimbo segue o relógio do servidor",
    )
    ok(b["updated_at"] > a["updated_at"], "edições seguintes vêm depois")
    c = store.salvar_ave({**store.ave(b["id"]), "nome": "de novo"})
    ok(c["updated_at"] > b["updated_at"], "edição no mesmo microssegundo ainda é mais nova")


def test_clock_ahead():
    store = novo_store()
    a = criar(store, "A1", 2026, "M")
    store.definir_offset((datetime.now(UTC) + timedelta(days=30)).isoformat())
    antigo = store.ave(a["id"])
    b = criar(store, "A2", 2026, "M")
    daqui_um_mes = datetime.now(UTC) + timedelta(days=29)
    ok(b["updated_at"] > daqui_um_mes.strftime("%Y-%m-%dT%H:%M:%S.%f+00:00"), "carimbo adiantado para o teste")
    enviados = store.para_envio()
    ok(len(enviados) == 2, "dois pendentes")
    recusa = [
        {"id": a["id"], "entity": "bird", "reason": "clock_ahead"},
        {"id": b["id"], "entity": "bird", "reason": "clock_ahead"},
    ]
    # Tempo do servidor um instante depois da criação de `a`: independe da
    # resolução do relógio do Windows (~15 ms), que podia devolver o mesmo tick.
    store.definir_offset((datetime.now(UTC) + timedelta(seconds=1)).isoformat())
    store.confirmar_envio(enviados, aplicados=[], invalid=recusa)
    ok(store.pendentes() == 2, "carimba de novo e tenta mais uma vez")
    ok(store.ave(a["id"])["updated_at"] > antigo["updated_at"], "novo carimbo")
    ok(
        store.ave(b["id"])["updated_at"] < daqui_um_mes.strftime("%Y-%m-%dT%H:%M:%S.%f+00:00"),
        "carimbo adiantado volta para o relógio do servidor",
    )
    enviados = store.para_envio()
    store.confirmar_envio(enviados, aplicados=[], invalid=recusa)
    ok(store.pendentes() == 0 and len(store.bloqueados()) == 2, "na segunda recusa, bloqueia")
    # Editar o registro devolve ele para a fila.
    store.salvar_ave({**store.ave(a["id"]), "nome": "Corrigido"})
    ok(store.pendentes() == 1 and len(store.bloqueados()) == 1, "edição destrava o registro bloqueado")


def test_contas_isoladas():
    store = novo_store()
    criar(store, "A1", 2026, "M")
    conta_a = _arquivo()
    session_scope.invalidate()
    session_scope.activate(session_scope.owner_id("outra-conta"))
    store_b = PlantelStore().carregar()
    ok(store_b.aves() == [], "a outra conta começa sem ver o plantel alheio")
    ok(_arquivo() != conta_a, "cada conta tem o próprio arquivo")
    criar(store_b, "B1", 2026, "F")
    try:
        criar(store, "A2", 2026, "M")
    except session_scope.SessionChanged:
        ok(True, "store da conta antiga não grava na conta nova")
    else:
        raise AssertionError("store da conta antiga gravou depois da troca de conta")
    session_scope.activate(session_scope.owner_id("test-account"))
    ok(len(PlantelStore().carregar().aves()) == 1, "plantel da primeira conta intacto")


def test_arquivo_ilegivel():
    store = novo_store()
    criar(store, "A1", 2026, "M")
    caminho = _arquivo()
    caminho.write_text("isso não é um envelope válido", encoding="utf-8")
    recuperado = PlantelStore().carregar()
    ok(recuperado.recuperado is True, "arquivo ilegível é detectado")
    ok(recuperado.aves() == [], "recomeça vazio: o plantel vem do servidor")
    ok(list(caminho.parent.glob("*-ilegivel-*")), "arquivo antigo foi preservado")


def test_preferencias():
    store = novo_store()
    ok(store.preferencias()["sigla_anilha"] == "", "preferências começam vazias")
    store.salvar_preferencias({"nome_criador": "José", "sigla_anilha": "cic", "numero_criador": "054", "clube": "CICC"})
    prefs = store.preferencias()
    ok(prefs["nome_criador"] == "José" and prefs["sigla_anilha"] == "CIC", "preferências salvas")
    ok(store.pendentes() == 1, "preferências também sincronizam")


def main():
    return _suitec.main(globals())


if __name__ == "__main__":
    sys.exit(main())
