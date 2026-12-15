# ============================================================
# tests/test_telas_plantel.py — telas do plantel com dados falsos
# ------------------------------------------------------------
# Monta Painel, lista de aves, formulário, ficha e as telas de sync
# com um plantel de mentira e simula toques reais (filtro, busca,
# salvar, validação, exclusão bloqueada). Rede bloqueada.
# Uso: python tests/test_telas_plantel.py
# ============================================================
import os
import sys
from datetime import datetime
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _isolated  # noqa: F401 — dados fictícios, rede bloqueada, sessão de teste

import _suitec

import _controles

import flet as ft

from _pagina import PaginaFalsa
from components.pickers import CampoData, Escolha
from screens.ave_ficha_screen import AveFichaScreen
from screens.ave_form_screen import AveFormScreen
from screens.aves_screen import AvesScreen
from screens.home_screen import HomeScreen
from screens.recusados_screen import RecusadosScreen
from screens.substituidos_screen import SubstituidosScreen
from services import app_state
from services.plantel_store import PlantelStore

_verificacoes = 0


# Via(s) de tools/vias.py coberta(s) por cada bloco (lido por tools/testar_vias.py).
COBERTURA = {
    "test_painel": ["P01", "P02", "P13"],
    "test_lista_busca_e_filtros": ["P03"],
    "test_lista_grande_pagina": ["P03"],
    "test_formulario_salva_e_valida": ["P04", "P05"],
    "test_formulario_pai_mae_e_edicao": ["P06", "P09", "P10", "P07"],
    "test_ficha": ["P11", "G05"],
    "test_escolha_e_data": ["P04"],
    "test_substituidos_e_recusados": ["S05", "S08"],
}

def ok(condicao, mensagem):
    global _verificacoes
    _verificacoes += 1
    if not condicao:
        raise AssertionError(mensagem)


# ------------------------------------------------------------
# Caminhada pela árvore de controles: tests/_controles.py
# ------------------------------------------------------------
_todos, _textos, _achar = _controles.todos, _controles.textos, _controles.achar
_campo, _botao, _tocar, _esperar = (_controles.campo, _controles.botao,
                                    _controles.tocar, _controles.esperar)


# ------------------------------------------------------------
# Plantel de mentira
# ------------------------------------------------------------

def novo_plantel():
    session_scope = _isolated.session_scope
    from services.plantel_store import _arquivo
    session_scope.activate(session_scope.owner_id("test-account"))
    if _arquivo().exists():
        _arquivo().unlink()
    store = PlantelStore().carregar()
    store.salvar_preferencias({"nome_criador": "José", "sigla_anilha": "CIC",
                               "numero_criador": "054"})
    macho = store.salvar_ave({"anilha": "CIC054001", "ano": 2024, "sexo": "M", "nome": "Piolho",
                              "cor": "Verde", "ativa": True})
    femea = store.salvar_ave({"anilha": "CIC054002", "ano": 2024, "sexo": "F", "nome": "Gasolina",
                              "cor": "Amarela"})
    filha = store.salvar_ave({"anilha": "CIC054101", "ano": 2026, "sexo": "F", "nome": "Filhota",
                              "pai_id": macho["id"], "mae_id": femea["id"],
                              "observacoes": "Nasceu na gaiola 3"})
    vendida = store.salvar_ave({"anilha": "CIC054003", "ano": 2023, "sexo": "M",
                                "saida_tipo": "VENDA", "saida_data": "2026-01-10"})
    acasalamento = store.salvar_acasalamento({"gaiola": "3", "macho_id": macho["id"],
                                              "femea_id": femea["id"], "data_juntou": "2026-08-01"})
    return store, macho, femea, filha, vendida, acasalamento


def test_painel():
    store, macho, femea, filha, vendida, acasal = novo_plantel()
    page = PaginaFalsa()
    chamadas = []
    tela = HomeScreen(page, store,
                      on_nova_ave=lambda: chamadas.append("nova"),
                      on_abrir_ave=lambda ave_id: chamadas.append(("abrir", ave_id)),
                      on_ver_aves=lambda: chamadas.append("aves"),
                      on_confirmar_email=None)
    textos = _textos(tela)
    ok(isinstance(tela, ft.Column), "painel é uma coluna")
    # No plantel: macho, fêmea e filha (a vendida saiu).
    ok("No plantel" in textos and "3" in textos, f"totais no cabeçalho: {textos[:12]}")
    ok(any(t.startswith("Filhotes 20") for t in textos), "ano dos filhotes aparece")
    ok("CIC054101/2026" in "".join(textos) or "Filhota" in textos, "últimas aves listadas")
    ok(hasattr(tela, "cancel_load"), "painel acompanha mudanças de dados")
    ouvintes_antes = len(app_state._listeners)

    _tocar(_botao(tela, "Nova ave"))
    _tocar(_botao(tela, "Ver todas"))
    card = _achar(tela, lambda c: isinstance(c, ft.Card))
    _tocar(next(c for c in _todos(card) if getattr(c, "on_click", None)
                and isinstance(c, ft.Container)))
    ok(chamadas[:2] == ["nova", "aves"], "atalhos chamam o main")
    ok(len(chamadas) == 3 and chamadas[2][0] == "abrir", "toque num card abre a ficha")

    # Uma alteração de dados repinta o painel.
    store.salvar_ave({"anilha": "CIC054009", "ano": 2026, "sexo": "M"})
    app_state.notify("data")
    ok("4" in _textos(tela), "painel atualiza quando uma ave nova entra")
    tela.cancel_load()
    ok(len(app_state._listeners) == ouvintes_antes - 1, "sair da tela cancela o registro")


def test_lista_busca_e_filtros():
    store, macho, femea, filha, vendida, acasal = novo_plantel()
    page = PaginaFalsa()
    abertas = []
    tela = AvesScreen(page, store, on_nova=lambda: None,
                      on_abrir=lambda ave_id: abertas.append(ave_id))
    textos = _textos(tela)
    ok("4 ave(s)" in textos, f"todas as aves contadas: {[t for t in textos if 'ave(s)' in t]}")
    ok(any("Piolho" == t for t in textos) and any("CIC054003/2023" == t for t in textos),
       "cards mostram nome e anilha")

    _tocar(_botao(tela, "Machos"))
    ok("2 ave(s)" in _textos(tela), "filtro Machos deixa 2 (um deles vendido)")
    _tocar(_botao(tela, "Ativas"))
    ok("3 ave(s)" in _textos(tela), "filtro Ativas deixa as 3 que ficaram (o filtro é de escolha única)")
    _tocar(_botao(tela, "Inativas"))
    ok("1 ave(s)" in _textos(tela) and "Venda" in _textos(tela), "Inativas mostra a vendida, com a saída no cartão")
    _tocar(_botao(tela, "Filhotes"))
    ok("1 ave(s) · nascidos em 2026" in _textos(tela), "Filhotes usa o ano atual")
    _tocar(_botao(tela, "Todas"))

    busca = _achar(tela, lambda c: isinstance(c, ft.TextField) and "Buscar" in (c.hint_text or ""))
    busca.value = "gasolina"
    busca.on_change(None)
    ok("1 ave(s)" in _textos(tela) and "Gasolina" in _textos(tela), "busca por nome")
    busca.value = "nada disso"
    busca.on_change(None)
    ok("Nenhuma ave encontrada" in _textos(tela), "busca sem resultado avisa")
    busca.value = ""
    busca.on_change(None)

    card = _achar(tela, lambda c: isinstance(c, ft.Card))
    _tocar(next(c for c in _todos(card) if getattr(c, "on_click", None)
                and isinstance(c, ft.Container)))
    ok(len(abertas) == 1 and abertas[0] in (macho["id"], femea["id"], filha["id"], vendida["id"]),
       "toque num card abre a ficha da ave")


def test_lista_grande_pagina():
    store, *_ = novo_plantel()
    for numero in range(1, 46):
        store.salvar_ave({"anilha": f"X{numero:03d}", "ano": 2026, "sexo": "F"})
    page = PaginaFalsa()
    tela = AvesScreen(page, store, on_nova=lambda: None, on_abrir=lambda ave_id: None)
    ok("49 ave(s)" in _textos(tela), "conta todas")
    ok(sum(1 for c in _todos(tela) if isinstance(c, ft.Card)) == 40, "mostra 40 por vez")
    _tocar(_botao(tela, "Mostrar mais (9 restantes)"))
    ok(sum(1 for c in _todos(tela) if isinstance(c, ft.Card)) == 49, "“Mostrar mais” completa")


def test_formulario_salva_e_valida():
    store, macho, femea, filha, vendida, acasal = novo_plantel()
    page = PaginaFalsa()
    voltou, salvou = [], []

    def _salvar(dados):
        registro = store.salvar_ave(dados)
        salvou.append(registro)
        return registro

    tela = AveFormScreen(page, None, store, 2026, _salvar, lambda ave_id: None,
                         lambda: None, lambda: voltou.append(True))
    ok(_campo(tela, "Anilha").value == "CIC054102",
       "anilha nova é sugerida: maior sequência do ano (CIC054101) + 1")
    ok(_campo(tela, "Ano").value == "2026", "ano novo preenchido com o atual")
    ok(not any(t == "Saída do plantel" for t in _textos(tela)), "ave nova não tem saída")

    # Anilha vazia: valida e marca o campo, sem salvar.
    _campo(tela, "Anilha").value = ""
    _tocar(_botao(tela, "Salvar ave"))
    ok(_esperar(lambda: bool(_campo(tela, "Anilha").error)), "anilha vazia é marcada no formulário")
    ok(not salvou and not voltou, "formulário inválido não salva")

    _campo(tela, "Anilha").value = "cic 054 005"
    _campo(tela, "Ano").value = "2026"
    _campo(tela, "Nome").value = "Louro"
    sexo = next(c for c in _todos(tela) if isinstance(c, ft.Text) and c.value == "Macho")
    _tocar(_achar(tela, lambda c: isinstance(c, ft.Container) and c.content is sexo))
    _tocar(_botao(tela, "Salvar ave"))
    ok(_esperar(lambda: bool(salvou)), "salvamento passa pelo main")
    ave = salvou[0]
    ok(ave["anilha"] == "CIC054005" and ave["sexo"] == "M" and ave["nome"] == "Louro",
       "anilha vai sem espaços e em maiúscula; sexo vem das pílulas")
    ok(voltou == [True] and any("Ave cadastrada." in "".join(_textos(d)) for d in page.dialogos),
       "volta para a tela anterior e avisa")

    # Anilha repetida no mesmo ano: erro do plantel marcado no campo.
    salvou.clear()
    page.dialogos.clear()
    tela = AveFormScreen(page, None, store, 2026, _salvar, lambda ave_id: None,
                         lambda: None, lambda: voltou.append(True))
    _campo(tela, "Anilha").value = "CIC054001"
    _campo(tela, "Ano").value = "2024"
    _tocar(_botao(tela, "Salvar ave"))
    ok(_esperar(lambda: "Já existe uma ave" in (_campo(tela, "Anilha").error or "")),
       "anilha repetida é apontada no campo")
    ok(not salvou, "anilha repetida não salva")


def test_formulario_pai_mae_e_edicao():
    store, macho, femea, filha, vendida, acasal = novo_plantel()
    page = PaginaFalsa()
    tela = AveFormScreen(page, filha, store, 2026, lambda d: None, lambda i: None,
                         lambda: None, lambda: None)
    textos = _textos(tela)
    ok("Saída do plantel" in textos, "ao editar, a saída aparece")
    ok(any("CIC054001/2024" in t for t in textos), "pai aparece com a anilha")
    ok(any("CIC054002/2024" in t for t in textos), "mãe aparece com a anilha")

    # Abrir a busca de mãe lista só fêmeas.
    campo_mae = _achar(tela, lambda c: isinstance(c, ft.Container) and c.ink
                       and any(isinstance(x, ft.Text) and x.value == "Mãe" for x in _todos(c)))
    campo_mae.on_click(None)
    ok(len(page.dialogos) == 1 and isinstance(page.dialogos[0], ft.AlertDialog),
       "tocar em mãe abre a busca")
    achados = _textos(page.dialogos[0])
    ok("CIC054002/2024" in achados and "CIC054001/2024" not in achados,
       "só fêmeas na busca da mãe")

    # Exclusão de ave sem vínculos: confirma e avisa (o aviso chega da
    # thread de gravação, por isso a espera).
    _tocar(_botao(tela, "Excluir esta ave"))
    _tocar(_botao(page.dialogos[-1], "Excluir ave"))
    ok(_esperar(lambda: any("Ave excluída." in "".join(_textos(d)) for d in page.dialogos)),
       "filha é excluída depois da confirmação")

    page.dialogos.clear()
    tela = AveFormScreen(page, macho, store, 2026, lambda d: None, lambda i: None,
                         lambda: None, lambda: None)
    _tocar(_botao(tela, "Excluir esta ave"))
    ok(len(page.dialogos) == 1 and "Não é possível excluir esta ave" in "".join(
        _textos(page.dialogos[0])), "ave com filhos: explica por que não exclui")
    ok(not any("Excluir ave" == t for t in _textos(page.dialogos[0])),
       "e não oferece o botão de excluir")


def test_ficha():
    store, macho, femea, filha, vendida, acasal = novo_plantel()
    page = PaginaFalsa()
    navegar = []
    tela = AveFichaScreen(page, filha, store,
                          on_editar=lambda ave: navegar.append(("editar", ave["id"])),
                          on_abrir_ave=lambda ave_id: navegar.append(("abrir", ave_id)),
                          on_excluir=lambda ave: None, on_consultar=lambda ave: navegar.append(("consulta", ave["id"])),
                          on_voltar=lambda: None)
    textos = _textos(tela)
    ok("CIC054101/2026" in textos and "Filhota" in textos, "título com anilha e nome")
    ok("Nasceu na gaiola 3" in textos, "anotações aparecem")
    _tocar(_botao(tela, "Ver genealogia"))
    ok(navegar == [("consulta", filha["id"])], "atalho de genealogia leva a ave")
    _tocar(_botao(tela, "Editar ave"))
    ok(navegar[1] == ("editar", filha["id"]), "atalho de edição leva a ave")

    pai = next(c for c in _todos(tela) if isinstance(c, ft.Container) and getattr(c, "on_click", None)
               and any(isinstance(x, ft.Text) and x.value == "Pai" for x in _todos(c)))
    pai.on_click(None)
    ok(navegar[2] == ("abrir", macho["id"]), "tocar no pai abre a ficha do pai")

    tela = AveFichaScreen(page, macho, store, lambda a: None, lambda i: None, lambda a: None,
                          lambda a: None, lambda: None)
    textos = _textos(tela)
    ok(any(t.startswith("Filhos (1)") for t in textos), "lista os filhos")
    ok(any(t.startswith("Acasalamentos (1)") for t in textos) and "Gaiola 3" in textos,
       "lista os acasalamentos")

    tela = AveFichaScreen(page, None, store, lambda a: None, lambda i: None, lambda a: None,
                          lambda a: None, lambda: None)
    ok("não está mais no plantel" in "".join(_textos(tela)), "ave sumida não derruba a ficha")


def test_escolha_e_data():
    escolha = Escolha("Sexo", [("", "Não identificado"), ("M", "Macho"), ("F", "Fêmea")], "F")
    ok(escolha.valor == "F", "valor inicial")
    _tocar(_achar(escolha.controle, lambda c: isinstance(c, ft.Container)
                  and c.content is next(x for x in _todos(escolha.controle)
                                        if isinstance(x, ft.Text) and x.value == "Macho")))
    ok(escolha.valor == "M", "toque na pílula muda o valor")
    escolha.error = "Obrigatório"
    ok(escolha.error == "Obrigatório" and escolha._erro.visible, "aceita mensagem de erro")
    ok(Escolha("Sexo", [("M", "Macho")], "F").valor == "M", "valor fora das opções cai na primeira")

    page = PaginaFalsa()
    data = CampoData(page, "Data de nascimento", "2026-05-01")
    ok(data.valor == "2026-05-01" and "01/05/2026" in _textos(data.controle), "data em dd/mm/aaaa")
    data.definir("2026-07-15")
    ok("15/07/2026" in _textos(data.controle), "definir atualiza o texto")
    data.abrir(None)
    ok(len(page.dialogos) == 1 and isinstance(page.dialogos[0], ft.DatePicker),
       "tocar abre o calendário")
    calendario = page.dialogos[0]
    calendario.on_change(SimpleNamespace(control=SimpleNamespace(value=datetime(2024, 2, 29))))
    ok(data.valor == "2024-02-29" and "29/02/2024" in _textos(data.controle),
       "escolha no calendário vira data")


def test_substituidos_e_recusados():
    store, macho, femea, filha, vendida, acasal = novo_plantel()
    page = PaginaFalsa()
    with _isolated.session_scope.lock:
        store._dados["substituidos"].append({
            "entity": "bird", "id": macho["id"],
            "registro": dict(macho, cor="Azul", updated_at="2026-12-01T10:00:00.000000+00:00"),
            "quando": "2026-12-02T10:00:00.000000+00:00"})
    restauraram = []
    tela = SubstituidosScreen(page, store.substituidos(), store.ave,
                              on_restaurar=lambda i: restauraram.append(i),
                              on_descartar=lambda i: None, on_voltar=lambda: None)
    textos = _textos(tela)
    ok("Ave CIC054001/2024 — Piolho" in textos, f"versão substituída descrita: {textos}")
    ok(any(t.startswith("Sua alteração de 01/12/2026") for t in textos), "com a data da alteração")
    _tocar(_botao(tela, "Restaurar esta versão"))
    ok(_esperar(lambda: bool(restauraram)) and restauraram == [0], "restaurar passa pelo main")

    tela = SubstituidosScreen(page, [], store.ave, lambda i: None, lambda i: None, lambda: None)
    ok("Nenhuma alteração substituída" in "".join(_textos(tela)), "lista vazia explica")

    chave_vendida = f"bird:{vendida['id']}"
    with _isolated.session_scope.lock:
        store._dados["registros"]["bird"][vendida["id"]]["cor"] = "x" * 200
        store._dados["bloqueados"].append(chave_vendida)
        store._dados["motivos"][chave_vendida] = "invalid_field"
    apagaram = []
    tela = RecusadosScreen(page, store.recusados(), on_descartar=lambda chave: apagaram.append(chave),
                           on_voltar=lambda: None)
    textos = _textos(tela)
    ok("Ave CIC054003/2023" in textos and "algum campo tem valor não aceito" in "".join(textos),
       "recusado aparece com o motivo em português")
    _tocar(_botao(tela, "Apagar deste aparelho"))
    ok(_esperar(lambda: bool(apagaram)) and apagaram == [chave_vendida],
       "apagar passa a chave do registro ao main")


def main():
    return _suitec.main(globals())


if __name__ == "__main__":
    sys.exit(main())
