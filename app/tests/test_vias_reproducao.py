# ============================================================
# tests/test_vias_reproducao.py — reprodução, de ponta a ponta
# ------------------------------------------------------------
# O app inteiro (main() real) contra um servidor de mentira. Cada bloco
# percorre as vias da Reprodução pelo caminho do criador: listar os
# acasalamentos do ano, cadastrar e editar, as validações, a linha do
# tempo do detalhe, registrar filhotes (lote inteiro ou nenhum),
# excluir sem perder pai e mãe, a ficha de anotações para imprimir e os
# acasalamentos na ficha de cada ave.
# Uso: python tests/test_vias_reproducao.py
# ============================================================
import os
import sys
from datetime import UTC, date, datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _app_e2e
import _controles
import _isolated  # noqa: F401 — dados fictícios, rede bloqueada, sessão de teste
import _pdf
import _suitec
import flet as ft
from _via import Via
from services import diagnostico, domain

_contagem = {"n": 0}
app = None
servidor = None
EMAIL = "criador@teste.com"
ANO = date.today().year
JUNTOU, POSTURA, CHOCA, NASCEU, SEPAROU = (
    f"{ANO}-08-01",
    f"{ANO}-08-20",
    f"{ANO}-08-23",
    f"{ANO}-09-10",
    f"{ANO}-09-30",
)
MODELO_DE_ANILHA = {"sigla_anilha": "CIC", "numero_criador": "054"}


# Via(s) de tools/vias.py coberta(s) por cada bloco (lido por tools/testar_vias.py).
COBERTURA = {
    "test_lista_por_ano": ["R01"],
    "test_cadastrar_acasalamento": ["R02"],
    "test_validacoes_do_acasalamento": ["R03"],
    "test_detalhe_e_linha_do_tempo": ["R04"],
    "test_registrar_filhotes": ["R05"],
    "test_filhote_com_anilha_repetida": ["R06"],
    "test_excluir_acasalamento": ["R07"],
    "test_ficha_de_anotacoes": ["R08"],
    "test_acasalamentos_na_ficha_da_ave": ["R09"],
}


def limpar():
    """Cada bloco começa com o celular na fábrica e o servidor vazio."""
    global app, servidor
    app, servidor = _app_e2e.recomecar(app)


def entrar_com_conta(perfil=None):
    """A conta já existe (com o modelo de anilha do Perfil, se pedido); o
    criador entra e a primeira sincronização termina."""
    servidor.criar_conta()
    if perfil:
        servidor.outra_alteracao(
            EMAIL,
            {
                "entity": "prefs",
                "id": "prefs",
                "deleted": False,
                "updated_at": datetime.now(UTC).isoformat(),
                "nome_criador": "João da Silva",
                "nome_canaril": "Canaril Aurora",
                "clube": "",
                **perfil,
            },
        )
    app.entrar_na_conta()


def casal_no_plantel():
    """MACHO-01 × FEMEA-01, cadastrados pelo caminho do criador."""
    app.cadastrar_ave("MACHO-01", nome="Reprodutor")
    app.cadastrar_ave("FEMEA-01", nome="Matriz", sexo="Fêmea")
    app.esperar_sincronizado()


def acasalamentos_no_servidor() -> dict:
    return {r["gaiola"]: r for r in servidor.registros_de(EMAIL, entity="mating")}


def aves_no_servidor() -> dict:
    return {r["anilha"]: r for r in servidor.registros_de(EMAIL, entity="bird")}


def preencher_acasalamento(gaiola, macho, femea, datas=None, ovos="", filhos=""):
    if gaiola:
        app.escrever("Gaiola", gaiola)
    if macho:
        app.escolher_ave("Macho", macho)
    if femea:
        app.escolher_ave("Fêmea", femea)
    for rotulo, iso in (datas or {}).items():
        app.escolher_data(rotulo, iso)
    if ovos:
        app.escrever("Nº de ovos", ovos)
    if filhos:
        app.escrever("Nº de filhotes", filhos)


def abrir_formulario():
    """“Novo acasalamento” a partir de onde o app estiver."""
    if app.nome_da_tela == "Painel":
        app.tocar_icone(ft.Icons.FAVORITE_BORDER)
    else:
        app.tocar_em("Novo acasalamento")
    app.esperar_tela("Cadastro de acasalamento")


def cadastrar_acasalamento(gaiola, macho, femea, datas=None, ovos="", filhos=""):
    """Novo acasalamento pelo caminho do criador. Só devolve de volta na
    tela de onde partiu."""
    origem = app.nome_da_tela
    abrir_formulario()
    preencher_acasalamento(gaiola, macho, femea, datas, ovos, filhos)
    aviso = app.tocar_e_ver_aviso("Salvar acasalamento")
    assert aviso == "Acasalamento cadastrado.", f"aviso ao salvar: {aviso!r}"
    app.esperar_tela(origem)


def abrir_detalhe(gaiola="12"):
    """Abre o acasalamento pela aba Reprodução."""
    if app.nome_da_tela != "Reprodução":
        app.aba("Reprodução")
        app.esperar_tela("Reprodução")
    app.abrir_card(f"Gaiola {gaiola}")
    app.esperar_tela("Acasalamento")


def abrir_registrar_filhotes():
    app.tocar_em("Registrar filhotes")
    app.esperar_tela("Registrar filhotes")


def erro_do_campo(rotulo: str) -> str:
    """Mensagem de erro sob um campo feito à mão (data, ave): o rótulo e o
    erro são textos dentro da mesma casca."""
    for controle in _controles.todos(app.tela):
        if not getattr(controle, "on_click", None):
            continue
        textos = [c for c in _controles.todos(controle) if isinstance(c, ft.Text)]
        if textos and textos[0].value == rotulo:
            return str(textos[2].value) if len(textos) > 2 and textos[2].visible else ""
    return ""


def anilhas() -> list:
    return [c for c in _controles.todos(app.tela) if isinstance(c, ft.TextField) and c.label == "Anilha"]


def adicionar_filhote():
    antes = len(anilhas())
    app.tocar_em("Adicionar filhote")
    app.esperar(lambda: len(anilhas()) == antes + 1, f"o {antes + 1}.º filhote aparecer", 4)


# ------------------------------------------------------------
# R01 — lista de acasalamentos por ano
# ------------------------------------------------------------


def test_lista_por_ano():
    entrar_com_conta()
    casal_no_plantel()

    with Via("R01", _contagem) as via:
        with via.etapa("Abre Reprodução: sem acasalamentos, orienta"):
            app.aba("Reprodução")
            app.esperar_tela("Reprodução")
            via.confere(
                app.contem(f"Nenhum acasalamento em {ANO}", "Toque em “Novo acasalamento” para começar."),
                "explica que o ano ainda está vazio",
                obtido=app.textos()[:10],
            )
        with via.etapa("Cadastro aparece na lista do ano"):
            cadastrar_acasalamento("12", "MACHO-01", "FEMEA-01", {"Data em que juntou": JUNTOU})
            via.confere(
                app.contem("1 acasalamento(s) em", "Gaiola 12", "MACHO-01/", "FEMEA-01/", "Juntos"),
                "gaiola, casal e etapa na lista",
                obtido=app.textos()[:14],
            )
            cadastrar_acasalamento("13", "MACHO-01", "FEMEA-01")
            via.confere(
                app.contem("Gaiola 13", "Sem data", "2 acasalamento(s) em"),
                "sem data de junta: entra no ano corrente",
                obtido=app.textos()[:20],
            )
        with via.etapa("Do mais recente para o mais antigo"):
            textos = app.textos()
            via.confere(
                textos.index("Gaiola 12") < textos.index("Gaiola 13"),
                "o que tem data vem antes do que não tem",
                obtido=textos[4:16],
            )
        with via.etapa("Muda o ano com as setas"):
            app.tocar_icone(ft.Icons.CHEVRON_LEFT)
            via.confere(app.contem(f"Nenhum acasalamento em {ANO - 1}"), "ano anterior: vazio", obtido=app.textos()[:8])
            app.tocar_icone(ft.Icons.CHEVRON_RIGHT)
            via.confere(app.contem("Gaiola 12"), "de volta ao ano atual")
        with via.etapa("Muda o ano pela lista"):
            app.tocar_em(str(ANO))
            via.confere(app.esperar_dialogo("Ano dos acasalamentos"), "a lista de anos abre")
            app.responder(str(ANO - 1))
            via.confere(
                app.contem(f"Nenhum acasalamento em {ANO - 1}"), "ano escolhido na lista", obtido=app.textos()[:8]
            )
            app.tocar_icone(ft.Icons.CHEVRON_RIGHT)


# ------------------------------------------------------------
# R02 — cadastrar acasalamento
# ------------------------------------------------------------


def test_cadastrar_acasalamento():
    entrar_com_conta()
    casal_no_plantel()

    with Via("R02", _contagem) as via:
        with via.etapa("Atalho do Painel → cadastro"):
            app.aba("Painel")
            app.esperar_tela("Painel")
            app.tocar_icone(ft.Icons.FAVORITE_BORDER)
            app.esperar_tela("Cadastro de acasalamento")
            via.confere(app.contem("Casal", "Etapas", "Observações"), "formulário em cartões", obtido=app.textos()[:14])
        with via.etapa("Preenche gaiola, macho, fêmea, datas, ovos e filhotes"):
            preencher_acasalamento(
                "do fundo 12",
                "MACHO-01",
                "FEMEA-01",
                {
                    "Data em que juntou": JUNTOU,
                    "Início da postura": POSTURA,
                    "Início da choca": CHOCA,
                    "Nascimento": NASCEU,
                    "Data da separação": SEPAROU,
                },
                ovos="3",
                filhos="2",
            )
            app.escrever("Observações", "Casal tranquilo")
        with via.etapa("Salva"):
            aviso = app.tocar_e_ver_aviso("Salvar acasalamento")
            via.confere(aviso == "Acasalamento cadastrado.", "aviso de cadastro", obtido=aviso)
            app.esperar_tela("Painel")
        with via.etapa("Aparece na lista, com a última etapa"):
            app.aba("Reprodução")
            app.esperar_tela("Reprodução")
            via.confere(
                app.contem("Gaiola do fundo 12", "MACHO-01/", "FEMEA-01/", "Separados"),
                "card com gaiola, casal e etapa",
                obtido=app.textos()[:14],
            )
        with via.etapa("Chega ao servidor"):
            app.esperar_sincronizado()
            registro = acasalamentos_no_servidor()["do fundo 12"]
            via.confere(
                registro["num_ovos"] == 3
                and registro["num_filhotes"] == 2
                and registro["data_separacao"] == SEPAROU
                and registro["observacoes"] == "Casal tranquilo",
                "o acasalamento inteiro no servidor",
                obtido=registro,
            )


# ------------------------------------------------------------
# R03 — validações do acasalamento
# ------------------------------------------------------------


def test_validacoes_do_acasalamento():
    entrar_com_conta()
    casal_no_plantel()

    with Via("R03", _contagem) as via:
        with via.etapa("Sem macho e sem fêmea → erro em cada campo"):
            app.aba("Reprodução")
            app.esperar_tela("Reprodução")
            abrir_formulario()
            app.escrever("Gaiola", "20")
            app.tocar_em("Salvar acasalamento")
            app.esperar(lambda: erro_do_campo("Macho") and erro_do_campo("Fêmea"), "os dois campos marcados", 4)
            via.confere(
                erro_do_campo("Macho") == "Selecione a ave" and erro_do_campo("Fêmea") == "Selecione a ave",
                "cada campo pede a sua ave",
                obtido=(erro_do_campo("Macho"), erro_do_campo("Fêmea")),
            )
            via.confere(app.nome_da_tela == "Cadastro de acasalamento", "continua no formulário: nada foi gravado")
        with via.etapa("Datas fora de ordem → erro na etapa"):
            app.escolher_ave("Macho", "MACHO-01")
            app.escolher_ave("Fêmea", "FEMEA-01")
            app.escolher_data("Data em que juntou", JUNTOU)
            app.escolher_data("Início da postura", f"{ANO}-07-15")
            app.tocar_em("Salvar acasalamento")
            app.esperar(lambda: "antes" in erro_do_campo("Início da postura"), "o erro na postura", 4)
            via.confere(
                erro_do_campo("Início da postura") == "Não pode ser antes de “Data em que juntou”",
                "a postura não pode ser antes da junta",
                obtido=erro_do_campo("Início da postura"),
            )
            via.confere(erro_do_campo("Data em que juntou") == "", "o erro fica na etapa que veio cedo demais")
        with via.etapa("Número inválido → erro"):
            app.escolher_data("Início da postura", POSTURA)
            app.escrever("Nº de ovos", "muitos")
            app.tocar_em("Salvar acasalamento")
            app.esperar(lambda: app.campo("Nº de ovos").error == "Número inválido", "o erro no nº de ovos", 4)
            via.confere(erro_do_campo("Início da postura") == "", "o erro antigo some ao tentar de novo")
        with via.etapa("Corrigido: salva"):
            app.escrever("Nº de ovos", "4")
            aviso = app.tocar_e_ver_aviso("Salvar acasalamento")
            via.confere(aviso == "Acasalamento cadastrado.", "agora passa", obtido=aviso)
            app.esperar_tela("Reprodução")
            via.confere(
                app.contem("Gaiola 20", "Postura · 4 ovo(s)"),
                "na lista, com a etapa alcançada",
                obtido=app.textos()[:14],
            )


# ------------------------------------------------------------
# R04 — detalhe com a linha do tempo
# ------------------------------------------------------------


def test_detalhe_e_linha_do_tempo():
    entrar_com_conta()
    casal_no_plantel()
    app.aba("Reprodução")
    app.esperar_tela("Reprodução")
    cadastrar_acasalamento(
        "12", "MACHO-01", "FEMEA-01", {"Data em que juntou": JUNTOU, "Início da postura": POSTURA}, ovos="3"
    )

    with Via("R04", _contagem) as via:
        with via.etapa("Abre o acasalamento"):
            abrir_detalhe()
            via.confere(app.titulo() == "Gaiola 12", "título com a gaiola", obtido=app.titulo())
            via.confere(
                app.contem(f"MACHO-01/{ANO} × FEMEA-01/{ANO}"), "o casal logo abaixo do título", obtido=app.textos()[:4]
            )
            via.confere(
                app.contem("Casal", "Reprodutor", "Matriz", "Linha do tempo"),
                "casal tocável e linha do tempo",
                obtido=app.textos()[:20],
            )
        with via.etapa("Linha do tempo: cada etapa com a sua data"):
            textos = app.textos()
            dia_juntou, dia_postura = domain.data_br(JUNTOU), domain.data_br(POSTURA)
            for rotulo in (
                "Data em que juntou",
                "Início da postura",
                "Início da choca",
                "Nascimento",
                "Data da separação",
            ):
                ok_rotulo = rotulo in textos
                via.confere(ok_rotulo, f"a etapa {rotulo!r} está na linha do tempo")
            via.confere(
                textos[textos.index("Data em que juntou") + 1] == dia_juntou,
                "a data em que juntaram",
                obtido=textos[8:16],
            )
            via.confere(
                textos[textos.index("Início da postura") + 1] == f"{dia_postura} · 19 dia(s) depois"
                and textos[textos.index("Início da postura") + 2] == "3 ovo(s)",
                "postura com a data, quanto tempo depois e os ovos",
                obtido=textos[10:18],
            )
        with via.etapa("O que ainda não aconteceu fica à parte"):
            via.confere(
                app.textos().count("Ainda não aconteceu") == 3,
                "choca, nascimento e separação ainda não aconteceram",
                obtido=app.textos()[10:26],
            )
        with via.etapa("Toque no macho abre a ficha; voltar reencontra o acasalamento"):
            app.tocar_linha(f"MACHO-01/{ANO}")
            app.esperar_tela("Ficha da ave")
            via.confere(app.titulo() == f"MACHO-01/{ANO}", "ficha do macho", obtido=app.titulo())
            app.voltar()
            app.esperar_tela("Acasalamento")
            via.confere(app.titulo() == "Gaiola 12", "de volta ao acasalamento")
        with via.etapa("Edita as etapas"):
            app.tocar_em("Editar acasalamento")
            app.esperar_tela("Editar acasalamento")
            via.confere(app.campo("Gaiola").value == "12", "formulário já preenchido", obtido=app.campo("Gaiola").value)
            app.escolher_data("Início da choca", CHOCA)
            app.escolher_data("Nascimento", NASCEU)
            aviso = app.tocar_e_ver_aviso("Salvar acasalamento")
            via.confere(aviso == "Alterações salvas.", "aviso de alteração", obtido=aviso)
            app.esperar_tela("Acasalamento")
            via.confere(
                app.contem(
                    f"{domain.data_br(CHOCA)} · 3 dia(s) depois", f"{domain.data_br(NASCEU)} · 18 dia(s) depois"
                ),
                "a linha do tempo atualizada",
                obtido=app.textos()[10:26],
            )
            via.confere(app.textos().count("Ainda não aconteceu") == 1, "só a separação continua em aberto")
        with via.etapa("A alteração chega ao servidor"):
            app.voltar()
            app.esperar_tela("Reprodução")
            app.esperar_sincronizado()
            registro = acasalamentos_no_servidor()["12"]
            via.confere(
                registro["data_choca"] == CHOCA and registro["data_nascimento"] == NASCEU,
                "etapas editadas no servidor",
                obtido=registro,
            )


# ------------------------------------------------------------
# R05 — registrar filhotes
# ------------------------------------------------------------


def test_registrar_filhotes():
    entrar_com_conta(perfil=MODELO_DE_ANILHA)
    casal_no_plantel()
    app.aba("Reprodução")
    app.esperar_tela("Reprodução")
    cadastrar_acasalamento("12", "MACHO-01", "FEMEA-01", {"Data em que juntou": JUNTOU, "Nascimento": NASCEU}, ovos="3")

    with Via("R05", _contagem) as via:
        with via.etapa("Abre o acasalamento → Registrar filhotes"):
            abrir_detalhe()
            abrir_registrar_filhotes()
            via.confere(
                app.contem(f"Gaiola 12 · MACHO-01/{ANO} × FEMEA-01/{ANO}", "Filhote 1"),
                "a tela diz de que gaiola são os filhotes",
                obtido=app.textos()[:8],
            )
        with via.etapa("Anilhas sugeridas em sequência"):
            via.confere(
                app.campo("Anilha").value == "CIC054001",
                "a primeira anilha do modelo do criador",
                obtido=app.campo("Anilha").value,
            )
            via.confere(app.campo("Ano").value == str(ANO), "ano do nascimento", obtido=app.campo("Ano").value)
            adicionar_filhote()
            via.confere(
                app.campo_n("Anilha", 1).value == "CIC054002",
                "a segunda vem na sequência",
                obtido=app.campo_n("Anilha", 1).value,
            )
            app.escrever("Nome", "Primeiro")
        with via.etapa("Salva o lote"):
            app.tocar_em("Fêmea")  # sexo do primeiro filhote
            aviso = app.tocar_e_ver_aviso("Salvar filhotes")
            via.confere(aviso == "2 filhote(s) cadastrado(s).", "aviso do lote", obtido=aviso)
            app.esperar_tela("Acasalamento")
            via.confere(
                app.contem("Filhotes (2)", f"CIC054001/{ANO}", f"CIC054002/{ANO}", "Primeiro"),
                "os filhotes no detalhe",
                obtido=app.textos()[-16:],
            )
        with via.etapa("Cada filhote é uma ave do plantel, ligada ao casal"):
            app.tocar_linha(f"CIC054001/{ANO}")
            app.esperar_tela("Ficha da ave")
            via.confere(app.titulo() == f"CIC054001/{ANO}", "ficha do filhote", obtido=app.titulo())
            via.confere(
                app.contem(f"MACHO-01/{ANO} · Reprodutor", f"FEMEA-01/{ANO} · Matriz", "Acasalamento de origem"),
                "com pai, mãe e a gaiola de origem",
                obtido=app.textos()[:40],
            )
        with via.etapa("Filhotes aparecem na ficha dos pais"):
            app.voltar()
            app.esperar_tela("Acasalamento")
            app.voltar()
            app.esperar_tela("Reprodução")
            app.aba("Aves")
            app.esperar_tela("Aves")
            app.abrir_card("Reprodutor")
            app.esperar_tela("Ficha da ave")
            via.confere(
                app.contem("Filhos (2)", f"CIC054001/{ANO}", f"CIC054002/{ANO}"),
                "o pai lista os filhotes",
                obtido=app.textos()[-16:],
            )
            app.tocar_linha(f"CIC054002/{ANO}")
            app.esperar_tela("Ficha da ave")
            via.confere(app.titulo() == f"CIC054002/{ANO}", "o filhote tocado abre a ficha", obtido=app.titulo())
        with via.etapa("Chega ao servidor já ligado"):
            app.voltar_ate("Aves")
            app.esperar_sincronizado()
            acasalamento = acasalamentos_no_servidor()["12"]
            aves = aves_no_servidor()
            via.confere(
                all(
                    aves[anilha]["pai_id"] == acasalamento["macho_id"]
                    and aves[anilha]["mae_id"] == acasalamento["femea_id"]
                    and aves[anilha]["mating_id"] == acasalamento["id"]
                    for anilha in ("CIC054001", "CIC054002")
                ),
                "os dois filhotes no servidor, ligados ao casal",
                obtido=[(a, aves[a]["pai_id"] == acasalamento["macho_id"]) for a in aves if a.startswith("CIC")],
            )


# ------------------------------------------------------------
# R06 — filhote com anilha repetida
# ------------------------------------------------------------


def test_filhote_com_anilha_repetida():
    entrar_com_conta(perfil=MODELO_DE_ANILHA)
    casal_no_plantel()
    app.aba("Reprodução")
    app.esperar_tela("Reprodução")
    cadastrar_acasalamento("12", "MACHO-01", "FEMEA-01", {"Nascimento": NASCEU})

    with Via("R06", _contagem) as via:
        with via.etapa("Dois filhotes com a mesma anilha"):
            abrir_detalhe()
            abrir_registrar_filhotes()
            app.escrever("Anilha", "CIC054009")
            adicionar_filhote()
            app.campo_n("Anilha", 1).value = "CIC054009"
        with via.etapa("Salva → o erro aponta a linha repetida"):
            app.tocar_em("Salvar filhotes")
            app.esperar(
                lambda: app.campo_n("Anilha", 1).error == "Anilha repetida neste lote",
                "o erro na anilha do 2.º filhote",
                4,
            )
            via.confere(app.campo("Anilha").error is None, "o 1.º filhote, que estava certo, não é acusado")
            via.confere(app.nome_da_tela == "Registrar filhotes", "continua na tela do lote para corrigir")
        with via.etapa("Nada é gravado"):
            app.voltar()
            app.esperar_tela("Acasalamento")
            via.confere(app.contem("Filhotes (0)"), "nenhum filhote entrou pela metade", obtido=app.textos()[-14:])
        with via.etapa("Anilha que já existe no plantel: o lote também para"):
            abrir_registrar_filhotes()
            app.escrever("Anilha", "CIC054010")
            adicionar_filhote()
            app.campo_n("Anilha", 1).value = "MACHO-01"
            app.tocar_em("Salvar filhotes")
            app.esperar(
                lambda: app.campo_n("Anilha", 1).error == "Já existe uma ave com esta anilha neste ano",
                "o erro na anilha do 2.º filhote",
                4,
            )
            via.confere(app.campo("Anilha").error is None, "o 1.º não entra sozinho")
            app.voltar()
            app.esperar_tela("Acasalamento")
            via.confere(app.contem("Filhotes (0)"), "continua sem filhote", obtido=app.textos()[-14:])


# ------------------------------------------------------------
# R07 — editar ou excluir acasalamento
# ------------------------------------------------------------


def excluir_acasalamento_aberto():
    """Exclui o acasalamento aberto (detalhe ou edição), confirmando o diálogo."""
    app.tocar_em("Excluir acasalamento")
    assert app.esperar_dialogo("Excluir este acasalamento?"), "o diálogo de exclusão não abriu"
    app.limpar_avisos()
    app.responder("Excluir acasalamento")
    app.esperar(lambda: app._ultimo_aviso() == "Acasalamento excluído.", "o aviso de exclusão", 5)


def test_excluir_acasalamento():
    entrar_com_conta(perfil=MODELO_DE_ANILHA)
    casal_no_plantel()
    app.aba("Reprodução")
    app.esperar_tela("Reprodução")
    cadastrar_acasalamento("12", "MACHO-01", "FEMEA-01", {"Nascimento": NASCEU})
    cadastrar_acasalamento("13", "MACHO-01", "FEMEA-01")
    app.esperar_sincronizado()

    with Via("R07", _contagem) as via:
        with via.etapa("Cancelar não faz nada"):
            abrir_detalhe("13")
            app.tocar_em("Excluir acasalamento")
            via.confere(app.esperar_dialogo("Excluir este acasalamento?"), "pede confirmação")
            app.responder("Cancelar")
            via.confere(app.titulo() == "Gaiola 13", "o acasalamento continua lá")
        with via.etapa("Exclui o acasalamento"):
            excluir_acasalamento_aberto()
            app.esperar_tela("Reprodução")
            via.confere(
                not app.contem("Gaiola 13") and app.contem("Gaiola 12"),
                "some da lista; o outro fica",
                obtido=app.textos()[:16],
            )
        with via.etapa("Filhos mantêm pai e mãe"):
            abrir_detalhe("12")
            abrir_registrar_filhotes()
            aviso = app.tocar_e_ver_aviso("Salvar filhotes")
            via.confere(aviso == "1 filhote(s) cadastrado(s).", "um filhote na gaiola 12", obtido=aviso)
            app.esperar_tela("Acasalamento")
            excluir_acasalamento_aberto()
            app.esperar_tela("Reprodução")
            app.aba("Aves")
            app.esperar_tela("Aves")
            app.abrir_card(f"CIC054001/{ANO}")
            app.esperar_tela("Ficha da ave")
            via.confere(
                app.contem(f"MACHO-01/{ANO} · Reprodutor", f"FEMEA-01/{ANO} · Matriz"),
                "o filhote continua com pai e mãe",
                obtido=app.textos()[:40],
            )
            via.confere(not app.contem("Acasalamento de origem"), "só o vínculo com a gaiola saiu")
        with via.etapa("Também pela edição; e chega ao servidor"):
            app.voltar_ate("Aves")
            app.aba("Reprodução")
            app.esperar_tela("Reprodução")
            cadastrar_acasalamento("14", "MACHO-01", "FEMEA-01")
            abrir_detalhe("14")
            app.tocar_em("Editar acasalamento")
            app.esperar_tela("Editar acasalamento")
            excluir_acasalamento_aberto()
            app.esperar_tela("Reprodução")
            via.confere(not app.contem("Gaiola 14"), "excluído pela edição: volta à lista", obtido=app.textos()[:14])
            app.esperar_sincronizado()
            via.confere(
                acasalamentos_no_servidor() == {},
                "nenhum acasalamento sobrou no servidor",
                obtido=list(acasalamentos_no_servidor()),
            )


# ------------------------------------------------------------
# R08 — ficha de anotações em PDF
# ------------------------------------------------------------


def test_ficha_de_anotacoes():
    entrar_com_conta(perfil=MODELO_DE_ANILHA)
    casal_no_plantel()
    app.aba("Reprodução")
    app.esperar_tela("Reprodução")
    for gaiola in ("12", "13", "14", "15", "16"):
        cadastrar_acasalamento(gaiola, "MACHO-01", "FEMEA-01", {"Data em que juntou": JUNTOU})

    compartilhados, salvos = [], []
    real_share, real_save = ft.Share.share_files, ft.FilePicker.save_file

    async def share_files(self, files, **opcoes):
        compartilhados.append((list(files), opcoes))

    async def save_file(self, **opcoes):
        salvos.append(opcoes)
        return "C:/AppFLY/Ficha.pdf"

    # A folha de compartilhamento e a tela de salvar são do sistema: aqui
    # se confere o que o app entrega a elas.
    ft.Share.share_files, ft.FilePicker.save_file = share_files, save_file
    titulo = f"Ficha de anotações de {ANO}"
    try:
        with Via("R08", _contagem) as via:
            with via.etapa("Toca em Ficha para impressão: o PDF é gerado"):
                diagnostico.limpar()
                app.limpar_avisos()
                app.tocar_icone(ft.Icons.PRINT_OUTLINED)
                app.esperar(lambda: app.titulo_do_dialogo() == titulo, "o diálogo da ficha pronta", 10)
                via.confere(
                    app.contem_no_dialogo("A ficha de anotações está pronta."),
                    "diálogo oferece o documento",
                    obtido=app.textos_do_dialogo(),
                )
                via.confere(
                    diagnostico.erros() == [],
                    "gerar a ficha não registra erro",
                    obtido=[e["mensagem"] for e in diagnostico.erros()],
                )
            with via.etapa("Compartilhar"):
                app.tocar_no_dialogo("Compartilhar")
                app.esperar(lambda: compartilhados, "a folha de compartilhamento", 5)
                arquivos = compartilhados[0][0]
                via.confere(
                    len(arquivos) == 1
                    and arquivos[0].name == f"Ficha-de-anotacoes-{ANO}.pdf"
                    and arquivos[0].mime_type == "application/pdf",
                    "um arquivo PDF com o nome do ano",
                    obtido=[(a.name, a.mime_type) for a in arquivos],
                )
                conteudo = arquivos[0].data
                textos = _pdf.textos(conteudo)
                via.confere(
                    conteudo.startswith(b"%PDF-1.") and textos[0] == "FICHA DE ANOTAÇÕES", "é a ficha de anotações"
                )
                via.confere(
                    "João da Silva" in textos and "Canaril Aurora" in textos,
                    "cabeçalho com o criador do Perfil",
                    obtido=textos[:6],
                )
                via.confere(
                    all(f"Gaiola {g}" in textos for g in ("12", "13", "14", "15", "16"))
                    and textos.count("Data em que juntou") == 5,
                    "os 5 acasalamentos do ano",
                    obtido=textos[6:14],
                )
                via.confere(conteudo.count(b"/Type /Page\n") == 2, "4 por página: duas páginas")
                via.confere(
                    domain.data_br(JUNTOU) in textos and textos.count(domain.data_br(JUNTOU)) == 5,
                    "a data de junta já preenchida em cada bloco",
                )
            with via.etapa("…ou Salvar no aparelho"):
                app.tocar_no_dialogo("Salvar no aparelho")
                app.esperar(lambda: salvos, "a tela de salvar do sistema", 5)
                via.confere(
                    salvos[0]["file_name"] == f"Ficha-de-anotacoes-{ANO}.pdf" and salvos[0]["src_bytes"] == conteudo,
                    "o seletor recebe nome e conteúdo",
                    obtido=[(k, v if k != "src_bytes" else f"{len(v)} bytes") for k, v in salvos[0].items()],
                )
                app.esperar(lambda: app.dialogo() is None, "o diálogo fechar")
                via.confere(
                    app._ultimo_aviso() == "Ficha de anotações salva.",
                    "aviso de salva (no feminino)",
                    obtido=app._ultimo_aviso(),
                )
            with via.etapa("Ano sem acasalamento: explica em vez de gerar"):
                app.tocar_icone(ft.Icons.CHEVRON_LEFT)
                app.limpar_avisos()
                app.tocar_icone(ft.Icons.PRINT_OUTLINED)
                app.esperar(lambda: app.avisos(), "o aviso de ano vazio", 5)
                via.confere(
                    app._ultimo_aviso() == f"Não há acasalamentos em {ANO - 1} para imprimir.",
                    "diz que não há o que imprimir",
                    obtido=app._ultimo_aviso(),
                )
                via.confere(app.dialogo() is None and len(compartilhados) == 1, "nenhum PDF novo")
    finally:
        ft.Share.share_files, ft.FilePicker.save_file = real_share, real_save


# ------------------------------------------------------------
# R09 — acasalamentos aparecem na ficha de cada ave
# ------------------------------------------------------------


def test_acasalamentos_na_ficha_da_ave():
    entrar_com_conta()
    casal_no_plantel()
    app.aba("Reprodução")
    app.esperar_tela("Reprodução")
    cadastrar_acasalamento("12", "MACHO-01", "FEMEA-01", {"Data em que juntou": JUNTOU})
    cadastrar_acasalamento("13", "MACHO-01", "FEMEA-01")

    with Via("R09", _contagem) as via:
        with via.etapa("Abre a ficha de um reprodutor"):
            app.aba("Aves")
            app.esperar_tela("Aves")
            app.abrir_card("Reprodutor")
            app.esperar_tela("Ficha da ave")
            via.confere(
                app.contem(
                    "Acasalamentos (2)",
                    "Gaiola 12",
                    "Gaiola 13",
                    f"FEMEA-01/{ANO} · juntou em {domain.data_br(JUNTOU)}",
                ),
                "as gaiolas em que ele está, com a parceira e a data",
                obtido=app.textos()[-16:],
            )
        with via.etapa("Toque no acasalamento abre o detalhe"):
            app.tocar_linha("Gaiola 12")
            app.esperar_tela("Acasalamento")
            via.confere(app.titulo() == "Gaiola 12", "detalhe do acasalamento tocado", obtido=app.titulo())
            app.voltar()
            app.esperar_tela("Ficha da ave")
        with via.etapa("Na ficha da fêmea também"):
            app.voltar()
            app.esperar_tela("Aves")
            app.abrir_card("Matriz")
            app.esperar_tela("Ficha da ave")
            via.confere(
                app.contem("Acasalamentos (2)", "Gaiola 12", "Gaiola 13"),
                "as mesmas gaiolas na ficha dela",
                obtido=app.textos()[-16:],
            )


def main():
    try:
        return _suitec.main(globals(), limpar=limpar)
    finally:
        # O app do último bloco sai antes de a pasta de teste ser apagada.
        if app is not None:
            app.encerrar()


if __name__ == "__main__":
    sys.exit(main())
