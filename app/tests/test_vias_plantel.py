# ============================================================
# tests/test_vias_plantel.py — o plantel e a sincronização, de ponta a ponta
# ------------------------------------------------------------
# O app inteiro (main() real) contra um servidor de mentira. Cada bloco
# percorre as vias do plantel pelo caminho do criador: painel, lista,
# cadastro e validações, pais, edição, saída, exclusão, o que chega de
# outro aparelho, o que acontece sem rede ou com o servidor fora e o
# que o menu Conta mostra para resolver.
# Uso: python tests/test_vias_plantel.py
# ============================================================
import contextlib
import os
import sys
import time
import uuid
from datetime import UTC, date, datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _app_e2e
import _controles
import _isolated  # noqa: F401 — dados fictícios, rede bloqueada, sessão de teste
import _suitec
import flet as ft
from _app_e2e import NOME_ENTRADA
from _servidor_falso import SENHA
from _via import Via
from components import shell
from fluxo import navegacao as fluxo_navegacao
from services import diagnostico, domain
from services.api_client import api

_contagem = {"n": 0}
app = None
servidor = None
EMAIL = "criador@teste.com"
ANO = date.today().year


# Via(s) de tools/vias.py coberta(s) por cada bloco (lido por tools/testar_vias.py).
COBERTURA = {
    "test_painel_e_navegacao": ["P01", "P02", "P12", "P13"],
    "test_botao_voltar_do_sistema": ["P12"],
    "test_cadastrar_ave_e_validacoes": ["P04", "P05"],
    "test_pais_e_edicao": ["P06", "P07"],
    "test_registrar_saida": ["P08"],
    "test_excluir_ave": ["P09", "P10"],
    "test_mudanca_de_outro_aparelho": ["S02", "S11"],
    "test_sem_rede_e_servidor_fora": ["S03", "S09", "S10"],
    "test_menu_conta": ["S05", "S08", "S15"],
}


def limpar():
    """Cada bloco começa com o celular na fábrica e o servidor vazio."""
    global app, servidor
    app, servidor = _app_e2e.recomecar(app)


def entrar_com_conta():
    """A conta já existe; o criador entra e a primeira sincronização termina."""
    servidor.criar_conta()
    app.entrar_na_conta()


def aves_no_servador() -> dict:
    return {r["anilha"]: r for r in servidor.registros_de(EMAIL, entity="bird")}


def do_outro_aparelho(anilha, **campos) -> dict:
    """Um registro como o de um segundo aparelho (que já sincronizou)."""
    agora = datetime.now(UTC) + timedelta(milliseconds=1)
    return {
        **domain.nova_ave(),
        "id": uuid.uuid4().hex,
        "updated_at": agora.isoformat(),
        "anilha": anilha,
        "ano": ANO,
        "sexo": "M",
        **campos,
    }


def mais_recente(registro: dict, **campos) -> dict:
    """A alteração feita depois no outro aparelho."""
    agora = datetime.now(UTC) + timedelta(seconds=1)
    return {**registro, **campos, "updated_at": agora.isoformat()}


def cor_do_ultimo_aviso() -> str:
    return str(app.pagina.dialogos[-1].bgcolor)


def abrir_menu_conta() -> list:
    app.aba("Conta")
    app.esperar(lambda: app.titulo_do_dialogo() == "Conta", "o menu Conta abrir")
    return app.textos_do_dialogo()


def salvar_ave_no_formulario():
    app.tocar_em("Salvar ave")


# ------------------------------------------------------------
# P01, P02, P12, P13 — painel e navegação
# ------------------------------------------------------------


def test_painel_e_navegacao():
    entrar_com_conta()
    app.cadastrar_ave("CIC054001", nome="Piolho")
    app.cadastrar_ave("CIC054002", nome="Gasolina", sexo="Fêmea")
    app.cadastrar_ave("CIC054101", nome="Filhota", sexo="Fêmea")
    app.cadastrar_ave("VELHA001", nome="Veterana", sexo="Fêmea", ano=ANO - 2)
    app.esperar_sincronizado()

    with Via("P01", _contagem) as via:
        with via.etapa("Abre o Painel: totais do plantel"):
            app.aba("Painel")
            app.esperar_tela("Painel")
            via.confere(app.valor_de("No plantel") == "4", "4 aves no plantel", obtido=app.valor_de("No plantel"))
            via.confere(
                app.valor_de("Machos") == "1" and app.valor_de("Fêmeas") == "3",
                "1 macho e 3 fêmeas no plantel",
                obtido=(app.valor_de("Machos"), app.valor_de("Fêmeas")),
            )
        with via.etapa("Filhotes do ano atual"):
            rotulo = f"Filhotes {ANO}"
            via.confere(app.valor_de(rotulo) == "3", "3 filhotes no ano atual", obtido=app.valor_de(rotulo))
            via.confere(
                app.valor_de("Fêmeas", vez=1) == "2", "2 fêmeas entre os filhotes", obtido=app.valor_de("Fêmeas", vez=1)
            )
        with via.etapa("Muda o ano com as setas; filhotes recalculam"):
            app.tocar_icone(ft.Icons.CHEVRON_LEFT)
            via.confere(
                app.valor_de(f"Filhotes {ANO - 1}") == "0",
                "ano anterior: 0 filhotes",
                obtido=app.valor_de(f"Filhotes {ANO - 1}"),
            )
            app.tocar_icone(ft.Icons.CHEVRON_RIGHT)
            via.confere(
                app.valor_de(f"Filhotes {ANO}") == "3",
                "de volta ao ano atual: 3",
                obtido=app.valor_de(f"Filhotes {ANO}"),
            )
        with via.etapa("Muda o ano pela lista"):
            app.tocar_em(str(ANO))
            via.confere(app.esperar_dialogo("Ano dos filhotes"), "lista de anos abre")
            app.responder(str(ANO - 2))
            via.confere(
                app.valor_de(f"Filhotes {ANO - 2}") == "1",
                "ano escolhido na lista: 1 filhote (a Veterana)",
                obtido=app.valor_de(f"Filhotes {ANO - 2}"),
            )
            app.tocar_icone(ft.Icons.CHEVRON_RIGHT)
            app.tocar_icone(ft.Icons.CHEVRON_RIGHT)

    with Via("P02", _contagem) as via:
        with via.etapa("Últimas aves listadas"):
            via.confere(
                app.contem("Últimas aves", "Piolho", "Gasolina", "Filhota"),
                "seção com as últimas aves",
                obtido=app.textos()[-14:],
            )
        with via.etapa("Toque numa → ficha"):
            app.abrir_card("Piolho")
            app.esperar_tela("Ficha da ave")
            via.confere(app.titulo() == "CIC054001/2026", "ficha da ave tocada", obtido=app.titulo())
            app.voltar()
            app.esperar_tela("Painel")
        with via.etapa("“Nova ave” → cadastro; “Ver todas” → lista"):
            app.tocar_em("Nova ave")
            app.esperar_tela("Cadastro de ave")
            app.voltar()
            app.esperar_tela("Painel")
            app.tocar_em("Ver todas")
            app.esperar_tela("Aves")
            via.confere(True, "atalhos levam ao cadastro e à lista")

    # Três gerações para a navegação: avô e avó → pai → filho.
    app.aba("Painel")
    app.cadastrar_ave("AVO-M-01", nome="Avô", ano=ANO - 6)
    app.cadastrar_ave("AVO-F-01", nome="Avó", sexo="Fêmea", ano=ANO - 6)
    app.tocar_em("Nova ave")
    app.esperar_tela("Cadastro de ave")
    app.escrever("Anilha", "PAI-001")
    app.escrever("Ano", str(ANO - 4))
    app.tocar_em("Macho")
    app.escolher_ave("Pai", "AVO-M-01")
    app.escolher_ave("Mãe", "AVO-F-01")
    app.tocar_e_ver_aviso("Salvar ave")
    app.esperar_tela("Painel")
    app.tocar_em("Nova ave")
    app.esperar_tela("Cadastro de ave")
    app.escrever("Anilha", "FILHO-001")
    app.tocar_em("Macho")
    app.escolher_ave("Pai", "PAI-001")
    app.tocar_e_ver_aviso("Salvar ave")
    app.esperar_tela("Painel")
    app.esperar_sincronizado()

    with Via("P12", _contagem) as via:
        with via.etapa("Barra inferior troca de aba"):
            for aba, tela in (
                ("Aves", "Aves"),
                ("Reprodução", "Reprodução"),
                ("Consulta", "Consulta"),
                ("Painel", "Painel"),
            ):
                app.aba(aba)
                via.confere(app.nome_da_tela == tela, f"aba {aba} abre a tela {tela}", obtido=app.nome_da_tela)
        with via.etapa("Lista → ficha → ficha do pai → ficha da avó"):
            app.aba("Aves")
            app.esperar_tela("Aves")
            app.abrir_card("FILHO-001")
            via.confere(app.titulo() == f"FILHO-001/{ANO}", "ficha do filho", obtido=app.titulo())
            app.tocar_linha("PAI-001")
            via.confere(app.titulo() == f"PAI-001/{ANO - 4}", "toque no pai abre a ficha do pai", obtido=app.titulo())
            app.tocar_linha("AVO-F-01")
            via.confere(app.titulo() == f"AVO-F-01/{ANO - 6}", "toque na avó abre a ficha dela", obtido=app.titulo())
        with via.etapa("Voltar desfaz uma por vez"):
            app.voltar()
            via.confere(app.titulo() == f"PAI-001/{ANO - 4}", "volta à ficha do pai", obtido=app.titulo())
            app.voltar()
            via.confere(app.titulo() == f"FILHO-001/{ANO}", "depois à do filho", obtido=app.titulo())
            app.voltar()
            via.confere(app.nome_da_tela == "Aves", "e por fim à lista", obtido=app.nome_da_tela)

    with Via("P13", _contagem) as via:
        with via.etapa("Lista aberta; dado muda; lista atualiza sem reabrir"):
            tela_aberta = id(app.tela)
            servidor.outra_alteracao(EMAIL, do_outro_aparelho("NOVA-999", nome="Vinda de fora"))
            via.confere(
                app.sincronizar_agora() == "Tudo sincronizado.",
                "a sincronização traz a alteração",
                obtido=app._ultimo_aviso(),
            )
            via.confere(
                id(app.tela) == tela_aberta and app.nome_da_tela == "Aves" and app.contem("Vinda de fora", "NOVA-999"),
                "a mesma lista, já com a ave nova — sem reabrir",
                obtido=app.textos()[-10:],
            )


# ------------------------------------------------------------
# P12 — o botão Voltar do Android
# ------------------------------------------------------------
# Sem intervenção do app, o sistema fecha o app em qualquer tela. O app
# responde ao sistema com o que a seta do cabeçalho faria naquela tela.


def test_botao_voltar_do_sistema():
    with Via("P12", _contagem) as via:
        with via.etapa("Na tela de entrada: não há para onde voltar"):
            via.confere(
                app.voltar_do_sistema() is True, "o app deixa o sistema agir (sair de cena)", obtido="resposta False"
            )
            via.confere(app.nome_da_tela == NOME_ENTRADA, "a entrada continua aberta", obtido=app.nome_da_tela)
        with via.etapa("Criar conta e Recuperar senha: Voltar volta para a entrada"):
            for botao, tela in (("Criar conta", "Criar conta"), ("Esqueci a senha", "Recuperar senha")):
                app.tocar_em(botao)
                app.esperar_tela(tela)
                via.confere(app.voltar_do_sistema() is False, "o app tratou o Voltar", obtido=f"{tela}: resposta True")
                app.esperar_tela(NOME_ENTRADA)
            via.confere(not api.has_token(), "sem conta criada pelo caminho")

        entrar_com_conta()
        with via.etapa("Numa aba: não há para onde voltar; o app segue aberto"):
            app.esperar_tela("Painel")
            app.aba("Aves")
            app.esperar_tela("Aves")
            via.confere(app.voltar_do_sistema() is True, "o app deixa o sistema agir")
            via.confere(app.nome_da_tela == "Aves", "voltando ao app, a aba está lá", obtido=app.nome_da_tela)
        with via.etapa("Empilhadas: desfaz uma por vez, como a seta"):
            app.cadastrar_ave("FILHO-900", nome="Filho")
            app.tocar_em("Nova ave")
            app.esperar_tela("Cadastro de ave")
            app.escrever("Nome", "Digitou e desistiu")
            via.confere(app.voltar_do_sistema() is False, "o app tratou o Voltar", obtido="resposta True")
            app.esperar_tela("Aves")
            app.abrir_card("FILHO-900")
            app.esperar_tela("Ficha da ave")
            app.tocar_em("Editar ave")
            app.esperar_tela("Editar ave")
            via.confere(app.voltar_do_sistema() is False, "o app tratou o Voltar", obtido="resposta True")
            app.esperar_tela("Ficha da ave")
            via.confere(app.titulo() == f"FILHO-900/{ANO}", "voltou à ficha", obtido=app.titulo())
            via.confere(app.voltar_do_sistema() is False, "e depois mais uma", obtido="resposta True")
            app.esperar_tela("Aves")
            via.confere(app.voltar_do_sistema() is True, "na lista não há para onde voltar")

        with via.etapa("Aba que não abre: fica a atual, e o Voltar continua certo"):
            app.aba("Painel")
            app.esperar_tela("Painel")
            with _quebrado(shell, "bottom_nav", OSError("disco cheio")):
                app.limpar_avisos()
                app.tocar_em("Aves")
                app.esperar(
                    lambda: any("Não foi possível abrir Aves" in a for a in app.avisos()),
                    "o aviso de que a aba não abriu",
                    4,
                )
                via.confere(
                    app.nome_da_tela == "Painel", "continua no painel, com a conta aberta", obtido=app.nome_da_tela
                )
                via.confere(
                    app.voltar_do_sistema() is True,
                    "no painel, o Voltar deixa o sistema agir — não vai para a entrada",
                    obtido=f"resposta False; tela {app.nome_da_tela}",
                )
                via.confere(
                    app.nome_da_tela == "Painel" and api.has_token(), "a aba que não abriu não bagunçou a navegação"
                )
            app.aba("Aves")
            app.esperar_tela("Aves")
            via.confere(
                app.voltar_do_sistema() is True, "passado o erro, a aba volta a funcionar", obtido="resposta False"
            )

        with via.etapa("A tela para onde se volta não abre: fica nesta, avisa e registra o erro"):
            diagnostico.limpar()
            app.tocar_em("Nova ave")
            app.esperar_tela("Cadastro de ave")
            with _quebrado(shell, "bottom_nav", OSError("disco cheio")):
                app.limpar_avisos()
                via.confere(app.voltar_do_sistema() is False, "o sistema recebeu resposta", obtido="resposta True")
                app.esperar(
                    lambda: any("Não foi possível abrir Aves" in a for a in app.avisos()),
                    "o aviso de que a lista não abriu",
                    4,
                )
                via.confere(
                    app.nome_da_tela == "Cadastro de ave", "o criador continua onde estava", obtido=app.nome_da_tela
                )
                registrado = diagnostico.erros()[-1:]
                via.confere(
                    registrado and registrado[0]["acao"] == "abrir Aves" and registrado[0]["tipo"] == "OSError",
                    "o erro ficou registrado, com a tela que não abriu",
                    obtido=registrado,
                )
            via.confere(
                app.voltar_do_sistema() is False, "passado o erro, o Voltar volta a funcionar", obtido="resposta True"
            )
            app.esperar_tela("Aves")

        with via.etapa("Se nem o aviso sair: o sistema ainda recebe resposta"):
            diagnostico.limpar()
            app.tocar_em("Nova ave")
            app.esperar_tela("Cadastro de ave")
            with (
                _quebrado(shell, "bottom_nav", OSError("disco cheio")),
                _quebrado(fluxo_navegacao, "snack_error", RuntimeError("a página fechou")),
            ):
                via.confere(
                    app.voltar_do_sistema(deixa_passar=RuntimeError) is False,
                    "o sistema recebeu resposta",
                    obtido="resposta True",
                )
            via.confere(
                diagnostico.erros()[-1]["tipo"] == "OSError",
                "o erro de abrir a tela ficou registrado antes do aviso cair",
                obtido=[e["tipo"] for e in diagnostico.erros()],
            )
            via.confere(app.nome_da_tela == "Cadastro de ave", "continua onde estava", obtido=app.nome_da_tela)
            via.confere(app.voltar_do_sistema() is False, "e o Voltar segue funcionando", obtido="resposta True")
            app.esperar_tela("Aves")

        with via.etapa("No bloqueio por digital: o Voltar não pula a digital"):
            digital = _app_e2e.DigitalFalsa(reconhece=True)
            digital.instalar()
            try:
                app.aba("Conta")
                app.esperar(lambda: app.titulo_do_dialogo() == "Conta", "o menu Conta abrir")
                app.liga("Pedir digital ao abrir", True)
                app.fechar_menu()
                app.reabrir()
                app.esperar_tela("Bloqueio")
                via.confere(app.voltar_do_sistema() is True, "o app deixa o sistema agir", obtido="resposta False")
                via.confere(
                    app.nome_da_tela == "Bloqueio" and not app.contem("Olá,"),
                    "voltando ao app, continua bloqueado e sem dados",
                    obtido=app.textos()[:6],
                )
                app.tocar_em("Desbloquear com digital")
                app.esperar_tela("Painel")
            finally:
                digital.desinstalar()

        with via.etapa("Logo depois de criar a conta: Voltar segue para o painel, como “Agora não”"):
            app.sair()
            app.tocar_em("Criar conta")
            app.esperar_tela("Criar conta")
            app.escrever("Seu nome", "Zé Novo")
            app.escrever("E-mail", "novo@teste.com")
            app.escrever("Senha", SENHA)
            app.escrever("Confirme a senha", SENHA)
            app.marcar("Li e aceito")
            app.tocar_em("Criar conta")
            app.esperar_tela("Verificar e-mail")
            via.confere(app.voltar_do_sistema() is False, "o app tratou o Voltar", obtido="resposta True")
            app.esperar_tela("Painel")
            via.confere(api.has_token(), "segue na conta, sem sair do app")


@contextlib.contextmanager
def _quebrado(modulo, nome, erro):
    """Troca uma função por outra que sempre cai com `erro`."""
    real = getattr(modulo, nome)

    def _cair(*_args, **_kwargs):
        raise erro

    setattr(modulo, nome, _cair)
    try:
        yield
    finally:
        setattr(modulo, nome, real)


# ------------------------------------------------------------
# P04, P05 — cadastrar e validar
# ------------------------------------------------------------


def test_cadastrar_ave_e_validacoes():
    entrar_com_conta()
    with Via("P04", _contagem) as via:
        with via.etapa("Abre o cadastro: a anilha do ano já é sugerida"):
            # O criador informou a sigla e o número no perfil.
            app.menu("Perfil do criador")
            app.esperar_tela("Perfil do criador")
            app.escrever("Nome do criador", "José")
            app.escrever("Sigla da anilha", "CIC")
            app.escrever("Nº do criador", "054")
            app.tocar_e_ver_aviso("Salvar")
            app.esperar_tela("Painel")
            app.tocar_em("Nova ave")
            app.esperar_tela("Cadastro de ave")
            via.confere(
                app.campo("Anilha").value == "CIC054001",
                "anilha sugerida com a sigla e o número do criador",
                obtido=app.campo("Anilha").value,
            )
            app.escrever("Nome", "Piolho")
            app.escrever("Cor", "Verde")
            app.tocar_em("Macho")
        with via.etapa("Salva: ave salva no aparelho"):
            # O servidor está fora: dá para ver a alteração ficar pendente.
            servidor.indisponivel = True
            via.confere(app.tocar_e_ver_aviso("Salvar ave") == "Ave cadastrada.", "aviso de ave cadastrada")
            app.esperar_tela("Painel")
        with via.etapa("Ave aparece no painel e na lista"):
            via.confere(
                app.valor_de("No plantel") == "1" and app.contem("Piolho"),
                "painel conta a ave e a lista entre as últimas",
                obtido=app.textos()[:14],
            )
            app.aba("Aves")
            via.confere(app.contem("1 ave(s)", "Piolho"), "lista com a ave", obtido=app.textos()[:8])
            app.aba("Painel")
        with via.etapa("Fica pendente e é enviada ao servidor"):
            app.esperar(lambda: app.contem("pendente(s)"), "o contador de pendentes", 15)
            via.confere(app.contem("1 alteração(ões) salva(s)"), "aviso de alteração aguardando o servidor")
            servidor.indisponivel = False
            app.esperar_sincronizado()
            via.confere(aves_no_servador()["CIC054001"]["nome"] == "Piolho", "ave no servidor com os campos digitados")
            via.confere(not app.contem("pendente(s)"), "contador zerado")

    with Via("P05", _contagem) as via:
        with via.etapa("Anilha vazia → campo"):
            app.tocar_em("Nova ave")
            app.esperar_tela("Cadastro de ave")
            app.escrever("Anilha", "")
            app.escrever("Ano", str(ANO - 1))
            salvar_ave_no_formulario()
            via.confere(
                app.campo("Anilha").error == "Preenchimento obrigatório",
                "campo Anilha apontado",
                obtido=app.campo("Anilha").error,
            )
        with via.etapa("Anilha repetida no ano → campo"):
            app.escrever("Anilha", "CIC054001")
            app.escrever("Ano", str(ANO))
            salvar_ave_no_formulario()
            via.confere(
                app.campo("Anilha").error == "Já existe uma ave com esta anilha neste ano",
                "anilha repetida apontada no campo",
                obtido=app.campo("Anilha").error,
            )
        with via.etapa("Ano inválido → campo"):
            app.escrever("Anilha", "CIC054002")
            app.escrever("Ano", "1899")
            salvar_ave_no_formulario()
            via.confere(
                app.campo("Ano").error == "Use entre 1900 e 2100", "campo Ano apontado", obtido=app.campo("Ano").error
            )
            via.confere(
                len(aves_no_servador()) == 1, "nenhuma ave inválida foi gravada", obtido=list(aves_no_servador())
            )
        with via.etapa("Saída antes do nascimento → campo (ao editar)"):
            app.voltar()
            app.esperar_tela("Painel")
            app.aba("Aves")
            app.abrir_card("Piolho")
            app.esperar_tela("Ficha da ave")
            app.tocar_em("Editar ave")
            app.esperar_tela("Editar ave")
            app.escolher_data("Data de nascimento", f"{ANO}-05-01")
            app.tocar_em("Venda")
            app.escolher_data("Data da saída", f"{ANO}-01-10")
            salvar_ave_no_formulario()
            via.confere(
                app.contem("A saída não pode ser antes do nascimento"),
                "mensagem no campo Data da saída",
                obtido=app.textos()[-12:],
            )
            via.confere(not aves_no_servador()["CIC054001"]["saida_tipo"], "nada foi gravado")


# ------------------------------------------------------------
# P06, P07 — pais e edição
# ------------------------------------------------------------


def test_pais_e_edicao():
    entrar_com_conta()
    app.cadastrar_ave("MACHO-01", nome="Reprodutor", ano=ANO - 3)
    app.cadastrar_ave("FEMEA-01", nome="Matriz", sexo="Fêmea", ano=ANO - 3)
    with Via("P06", _contagem) as via:
        with via.etapa("Abre o cadastro; toca em Pai → só machos"):
            app.tocar_em("Nova ave")
            app.esperar_tela("Cadastro de ave")
            app.escrever("Anilha", "FILHA-001")
            app.tocar_em("Fêmea")
            oferecidas = app.escolher_ave("Pai", "MACHO-01")
            via.confere(
                any("MACHO-01" in o for o in oferecidas) and not any("FEMEA-01" in o for o in oferecidas),
                "só machos para pai",
                obtido=oferecidas,
            )
        with via.etapa("Toca em Mãe → só fêmeas"):
            oferecidas = app.escolher_ave("Mãe", "FEMEA-01")
            via.confere(
                any("FEMEA-01" in o for o in oferecidas) and not any("MACHO-01" in o for o in oferecidas),
                "só fêmeas para mãe",
                obtido=oferecidas,
            )
        with via.etapa("Salva; ficha mostra os pais e a ficha do pai mostra os filhos"):
            via.confere(app.tocar_e_ver_aviso("Salvar ave") == "Ave cadastrada.", "ave com filiação salva")
            app.esperar_tela("Painel")
            app.aba("Aves")
            app.abrir_card("FILHA-001")
            via.confere(
                app.titulo() == f"FILHA-001/{ANO}"
                and app.contem(f"MACHO-01/{ANO - 3} · Reprodutor", f"FEMEA-01/{ANO - 3} · Matriz"),
                "ficha mostra pai e mãe",
                obtido=app.textos(),
            )
            app.tocar_linha("MACHO-01")
            via.confere(
                app.titulo() == f"MACHO-01/{ANO - 3}" and app.contem("Filhos (1)", "FILHA-001"),
                "ficha do pai lista a filha",
                obtido=app.textos(),
            )
        with via.etapa("Parentesco que fecharia ciclo é recusado"):
            # O pai não pode ter a própria filha como mãe.
            app.tocar_em("Editar ave")
            app.esperar_tela("Editar ave")
            app.escolher_ave("Mãe", "FILHA-001")
            salvar_ave_no_formulario()
            via.confere(
                app.contem("Este parentesco criaria um ciclo na genealogia"),
                "campo Mãe apontado",
                obtido=app.textos()[-10:],
            )
            app.voltar_ate("Aves")
            app.esperar_sincronizado()
            via.confere(
                not aves_no_servador()["MACHO-01"]["mae_id"],
                "nada foi gravado nem enviado",
                obtido=aves_no_servador()["MACHO-01"]["mae_id"],
            )

    with Via("P07", _contagem) as via:
        with via.etapa("Abre a ficha → Editar ave; altera um campo"):
            app.abrir_card("MACHO-01")
            app.esperar_tela("Ficha da ave")
            app.tocar_em("Editar ave")
            app.esperar_tela("Editar ave")
            app.escrever("Cor", "Azul")
        with via.etapa("Salva; volta para a tela de origem com o valor novo"):
            via.confere(app.tocar_e_ver_aviso("Salvar ave") == "Alterações salvas.", "aviso de alterações salvas")
            app.esperar_tela("Ficha da ave")
            via.confere(app.contem("Azul"), "ficha mostra a cor nova", obtido=app.textos()[:10])
        with via.etapa("Alteração é enviada"):
            app.voltar()
            app.esperar_tela("Aves")
            app.esperar_sincronizado()
            via.confere(aves_no_servador()["MACHO-01"]["cor"] == "Azul", "cor nova no servidor")


# ------------------------------------------------------------
# P08 — registrar a saída
# ------------------------------------------------------------


def test_registrar_saida():
    entrar_com_conta()
    app.cadastrar_ave("CIC054001", nome="Piolho", ano=ANO - 1)
    app.esperar_sincronizado()
    with Via("P08", _contagem) as via:
        with via.etapa("Edita a ave; escolhe o tipo de saída e a data"):
            app.aba("Aves")
            app.abrir_card("Piolho")
            app.esperar_tela("Ficha da ave")
            via.confere(app.contem("No plantel"), "antes: ave no plantel")
            app.tocar_em("Editar ave")
            app.esperar_tela("Editar ave")
            app.tocar_em("Venda")
            app.escolher_data("Data da saída", f"{ANO}-01-10")
        with via.etapa("Salva"):
            via.confere(app.tocar_e_ver_aviso("Salvar ave") == "Alterações salvas.", "aviso de alterações salvas")
            app.esperar_tela("Ficha da ave")
            via.confere(app.contem("Venda", f"10/01/{ANO}"), "ficha com a saída e a data", obtido=app.textos()[:18])
        with via.etapa("Total do plantel diminui"):
            app.voltar()
            app.esperar_tela("Aves")
            app.aba("Painel")
            via.confere(
                app.valor_de("No plantel") == "0", "ave deixou de contar no plantel", obtido=app.valor_de("No plantel")
            )
        with via.etapa("Ave aparece em Inativas"):
            app.aba("Aves")
            app.tocar_em("Inativas")
            via.confere(
                app.contem("1 ave(s)", "Piolho", "Venda"), "Inativas mostra a ave com a saída", obtido=app.textos()[:12]
            )
            app.tocar_em("Ativas")
            via.confere(
                app.contem("Nenhuma ave neste filtro"), "Ativas não mostra a ave que saiu", obtido=app.textos()[:12]
            )
        with via.etapa("A saída chega ao servidor"):
            app.esperar_sincronizado()
            via.confere(aves_no_servador()["CIC054001"]["saida_tipo"] == "VENDA", "saída no servidor")


# ------------------------------------------------------------
# P09, P10 — excluir
# ------------------------------------------------------------


def test_excluir_ave():
    entrar_com_conta()
    app.cadastrar_ave("SOLTA-001", nome="Solta")
    app.cadastrar_ave("PAI-001", nome="Pai", ano=ANO - 2)
    app.tocar_em("Nova ave")
    app.esperar_tela("Cadastro de ave")
    app.escrever("Anilha", "FILHA-001")
    app.tocar_em("Fêmea")
    app.escolher_ave("Pai", "PAI-001")
    app.tocar_e_ver_aviso("Salvar ave")
    app.esperar_tela("Painel")
    app.esperar_sincronizado()

    with Via("P09", _contagem) as via:
        with via.etapa("Abre a ficha → Excluir; Cancelar não faz nada"):
            app.aba("Aves")
            app.abrir_card("Solta")
            via.confere(app.titulo() == f"SOLTA-001/{ANO}", "ficha da ave", obtido=app.titulo())
            app.tocar_em("Excluir esta ave")
            via.confere(app.esperar_dialogo("Excluir esta ave?"), "pede confirmação")
            app.responder("Cancelar")
            via.confere(
                app.dialogo() is None and app.titulo() == f"SOLTA-001/{ANO}", "Cancelar: continua na ficha, ave intacta"
            )
        with via.etapa("Confirma: ave some e volta para a tela anterior"):
            app.tocar_em("Excluir esta ave")
            app.esperar_dialogo("Excluir esta ave?")
            app.limpar_avisos()
            app.responder("Excluir ave")
            app.esperar(app.avisos, "o aviso de ave excluída")
            via.confere(app._ultimo_aviso() == "Ave excluída.", "aviso de exclusão", obtido=app._ultimo_aviso())
            app.esperar_tela("Aves")
            via.confere(not app.contem("SOLTA-001"), "ave some da lista", obtido=app.textos()[:10])
        with via.etapa("Exclusão é enviada; servidor guarda só a marca"):
            app.esperar_sincronizado()
            via.confere(
                "SOLTA-001" not in aves_no_servador() and servidor.marcas_de(EMAIL) == ["SOLTA-001"],
                "no servidor sobra só a marca de exclusão",
                obtido=(list(aves_no_servador()), servidor.marcas_de(EMAIL)),
            )

    with Via("P10", _contagem) as via:
        with via.etapa("Abre a ficha de uma ave com filhos; toca em Excluir"):
            app.abrir_card("PAI-001")
            app.tocar_em("Excluir esta ave")
            via.confere(app.esperar_dialogo("Não é possível excluir esta ave"), "exclusão bloqueada")
            via.confere(
                any("registre a saída" in t for t in app.textos_do_dialogo()),
                "diálogo explica o motivo e orienta registrar a saída",
                obtido=app.textos_do_dialogo(),
            )
        with via.etapa("Ave continua lá (pela ficha e pelo formulário de edição)"):
            app.responder("Entendi")
            via.confere(
                app.titulo() == f"PAI-001/{ANO - 2}" and "PAI-001" in aves_no_servador(),
                "ave continua no aparelho e no servidor",
            )
            app.tocar_em("Editar ave")
            app.esperar_tela("Editar ave")
            app.tocar_em("Excluir esta ave")
            via.confere(app.esperar_dialogo("Não é possível excluir esta ave"), "mesmo bloqueio pelo formulário")
            app.responder("Entendi")
            via.confere(app.nome_da_tela == "Editar ave", "continua na edição")
            via.confere(
                servidor.marcas_de(EMAIL) == ["SOLTA-001"], "nenhuma exclusão nova", obtido=servidor.marcas_de(EMAIL)
            )


# ------------------------------------------------------------
# S02, S11 — o que mudou no outro aparelho
# ------------------------------------------------------------


def test_mudanca_de_outro_aparelho():
    servidor.criar_conta()
    original = do_outro_aparelho("OUTRO-001", nome="Do outro aparelho", cor="Verde")
    servidor.outra_alteracao(EMAIL, original)
    with Via("S02", _contagem) as via:
        with via.etapa("Entra na conta: o que está no servidor chega"):
            app.entrar()
            app.aba("Aves")
            app.esperar(lambda: app.contem("OUTRO-001"), "a ave do outro aparelho chegar", 15)
            via.confere(True, "aparelho novo recebe")
        with via.etapa("Outro aparelho altera uma ave"):
            renomeada = mais_recente(original, nome="Renomeada lá")
            servidor.outra_alteracao(EMAIL, renomeada)
        with via.etapa("Este aparelho sincroniza; registro vem na leitura"):
            via.confere(
                app.sincronizar_agora() == "Tudo sincronizado.", "sincronização sem erro", obtido=app._ultimo_aviso()
            )
        with via.etapa("Lista e ficha mostram o valor novo"):
            via.confere(
                app.contem("Renomeada lá") and not app.contem("Do outro aparelho"),
                "lista com o nome novo",
                obtido=app.textos()[:10],
            )
            app.abrir_card("Renomeada lá")
            via.confere(
                app.titulo() == f"OUTRO-001/{ANO}" and app.contem("Renomeada lá", "Verde"),
                "ficha com o nome novo e o resto igual",
                obtido=app.textos()[:8],
            )

    with Via("S11", _contagem) as via:
        with via.etapa("App fica em segundo plano; outro aparelho altera algo"):
            servidor.outra_alteracao(EMAIL, mais_recente(renomeada, cor="Preta"))
        with via.etapa("Usuário volta ao app: sincronização dispara"):
            leituras = len(servidor.chamadas_de("GET", "/sync/pull/"))
            app.retomar()
            app.esperar(
                lambda: len(servidor.chamadas_de("GET", "/sync/pull/")) > leituras,
                "a sincronização ao voltar ao app",
                10,
            )
            via.confere(True, "voltar ao app dispara a sincronização")
        with via.etapa("Mudança aparece"):
            app.esperar(lambda: app.contem("Preta"), "a ficha mostrar a cor nova", 10)
            via.confere(
                app.nome_da_tela == "Ficha da ave" and app.titulo() == f"OUTRO-001/{ANO}",
                "a ficha que estava aberta repintou",
                obtido=app.textos()[:10],
            )


# ------------------------------------------------------------
# S03, S09, S10 — sem rede, sincronizar agora, servidor fora
# ------------------------------------------------------------


def test_sem_rede_e_servidor_fora():
    entrar_com_conta()
    with Via("S03", _contagem) as via:
        with via.etapa("Fica sem sinal; cadastra aves"):
            servidor.fora_do_ar = True
            app.cadastrar_ave("SEM-001", nome="Primeira offline")
            app.cadastrar_ave("SEM-002", nome="Segunda offline")
        with via.etapa("Contador de pendentes aparece"):
            app.esperar(
                lambda: app.contem("Offline", "2 pendente(s)"), "o cabeçalho mostrar offline com 2 pendentes", 15
            )
            via.confere(
                app.contem("2 alteração(ões) salva(s)"),
                "aviso das alterações aguardando internet",
                obtido=app.textos()[:14],
            )
            via.confere(not servidor.registros_de(EMAIL), "nada chegou ao servidor sem sinal")
        with via.etapa("Sinal volta: envia sozinho; contador zera"):
            servidor.fora_do_ar = False
            app.esperar(
                lambda: len(aves_no_servador()) == 2 and not app.contem("pendente(s)"),
                "o envio sozinho quando o sinal volta",
                45,
            )
            via.confere(app.contem("Online"), "cabeçalho online, sem pendentes", obtido=app.textos()[:8])
            via.confere(
                sorted(aves_no_servador()) == ["SEM-001", "SEM-002"],
                "as duas aves no servidor",
                obtido=list(aves_no_servador()),
            )

    with Via("S09", _contagem) as via:
        with via.etapa("Abre Conta → Sincronizar agora (sucesso → aviso verde)"):
            via.confere(
                app.sincronizar_agora() == "Tudo sincronizado.",
                "aviso de tudo sincronizado",
                obtido=app._ultimo_aviso(),
            )
            via.confere(cor_do_ultimo_aviso() == "#43A047", "aviso verde", obtido=cor_do_ultimo_aviso())
        with via.etapa("Sem rede → aviso de erro"):
            servidor.fora_do_ar = True
            aviso = app.sincronizar_agora()
            via.confere(
                "Sem contato com o servidor" in aviso and "continuam salvos" in aviso,
                "aviso de falta de contato",
                obtido=aviso,
            )
            via.confere(cor_do_ultimo_aviso() == "#E53935", "aviso vermelho", obtido=cor_do_ultimo_aviso())
            via.confere(api.has_token(), "sem rede não encerra a sessão")
            servidor.fora_do_ar = False
            via.confere(app.sincronizar_agora() == "Tudo sincronizado.", "volta ao normal quando o sinal retorna")

    with Via("S10", _contagem) as via:
        with via.etapa("Servidor responde 5xx: erro não encerra a sessão; fila intacta"):
            servidor.indisponivel = True
            app.cadastrar_ave("FORA-001", nome="Com o servidor fora")
            app.esperar(
                lambda: servidor.chamadas_de("POST", "/sync/push/") and app.contem("pendente(s)"),
                "a tentativa de envio falhar",
                15,
            )
            via.confere(api.has_token() and app.nome_da_tela == "Painel", "erro do servidor não encerra a sessão")
            via.confere(
                app.contem("1 alteração(ões) salva(s)"), "a alteração continua na fila", obtido=app.textos()[:14]
            )
            aviso = app.sincronizar_agora()
            via.confere("Erro interno" in aviso, "erro do servidor aparece", obtido=aviso)
            via.confere(app.contem("pendente(s)"), "fila segue intacta depois do erro")
        with via.etapa("Tentativa posterior funciona"):
            servidor.indisponivel = False
            app.esperar_sincronizado()
            via.confere("FORA-001" in aves_no_servador(), "a ave chega ao servidor", obtido=list(aves_no_servador()))


# ------------------------------------------------------------
# S05, S08, S15 — o que o menu Conta mostra para resolver
# ------------------------------------------------------------


def editar_ave(anilha_card, **campos):
    app.abrir_card(anilha_card)
    app.esperar_tela("Ficha da ave")
    app.tocar_em("Editar ave")
    app.esperar_tela("Editar ave")
    for rotulo, valor in campos.items():
        app.escrever(rotulo, valor)
    app.tocar_e_ver_aviso("Salvar ave")
    app.esperar_tela("Ficha da ave")
    app.voltar()
    app.esperar_tela("Aves")


def test_menu_conta():
    entrar_com_conta()
    app.cadastrar_ave("CIC054001", nome="Piolho", cor="Verde")
    app.esperar_sincronizado()
    app.aba("Aves")
    app.esperar_tela("Aves")

    with Via("S15", _contagem) as via:
        with via.etapa("Sem nada a resolver: o menu não mostra as entradas"):
            menu = abrir_menu_conta()
            via.confere(
                not any("substituídas" in t or "não aceitos" in t for t in menu),
                "menu Conta sem as duas entradas",
                obtido=menu,
            )
            app.fechar_menu()

    # O mesmo registro alterado nos dois aparelhos (viu-se em S04).
    with Via("S05", _contagem) as via:
        with via.etapa("Este aparelho altera a ave sem sinal"):
            servidor.fora_do_ar = True
            editar_ave("Piolho", Cor="Azul")
        with via.etapa("Outro aparelho altera depois; o sinal volta"):
            servidor.outra_alteracao(EMAIL, mais_recente(aves_no_servador()["CIC054001"], cor="Preto"))
            servidor.fora_do_ar = False
            via.confere(
                app.sincronizar_agora() == "Tudo sincronizado.", "sincronização sem erro", obtido=app._ultimo_aviso()
            )
        with via.etapa("Menu Conta mostra «Alterações substituídas (1)»"):
            menu = abrir_menu_conta()
            via.confere(any("Alterações substituídas (1)" in t for t in menu), "entrada com a quantidade", obtido=menu)
            app.tocar(_controles.item_de_lista(app.dialogo(), "Alterações substituídas"))
            app.esperar_tela("Alterações substituídas")
            via.confere(app.contem("CIC054001", "Azul"), "tela mostra o que ficou de fora", obtido=app.textos()[:14])
        with via.etapa("Restaurar → volta a ser a vigente e sincroniza"):
            app.tocar_em("Restaurar esta versão")
            app.esperar_tela("Aves")
            app.esperar_sincronizado()
            via.confere(
                aves_no_servador()["CIC054001"]["cor"] == "Azul",
                "a versão daqui virou a mais recente no servidor",
                obtido=aves_no_servador()["CIC054001"]["cor"],
            )
            app.abrir_card("Piolho")
            via.confere(app.contem("Azul"), "e é a que aparece na ficha", obtido=app.textos())
            app.voltar()
            menu = abrir_menu_conta()
            via.confere(not any("substituídas" in t for t in menu), "resolvida: a entrada some do menu", obtido=menu)
            app.fechar_menu()
        with via.etapa("ou Abandonar → some da lista"):
            servidor.fora_do_ar = True
            editar_ave("Piolho", Cor="Branco")
            servidor.outra_alteracao(EMAIL, mais_recente(aves_no_servador()["CIC054001"], cor="Preto"))
            servidor.fora_do_ar = False
            app.sincronizar_agora()
            menu = abrir_menu_conta()
            via.confere(any("Alterações substituídas (1)" in t for t in menu), "uma substituída de novo", obtido=menu)
            app.tocar(_controles.item_de_lista(app.dialogo(), "Alterações substituídas"))
            app.esperar_tela("Alterações substituídas")
            app.tocar_em("Abandonar")
            app.esperar_tela("Aves")
            menu = abrir_menu_conta()
            via.confere(not any("substituídas" in t for t in menu), "abandonada: some da lista", obtido=menu)
            via.confere(aves_no_servador()["CIC054001"]["cor"] == "Preto", "e a de lá é a que fica")
            app.fechar_menu()

    with Via("S08", _contagem) as via:
        identidade = aves_no_servador()["CIC054001"]["id"]
        with via.etapa("Registro fora da regra é enviado; servidor devolve o motivo"):
            servidor.recusar.add(identidade)
            editar_ave("Piolho", Cor="Amarelo")
            app.esperar(lambda: servidor.chamadas_de("POST", "/sync/push/"), "o envio da alteração", 15)
        with via.etapa("Registro sai da fila; aparece em Conta com o motivo"):
            app.esperar(lambda: not app.contem("pendente(s)"), "sair da fila", 10)
            envios = len(servidor.chamadas_de("POST", "/sync/push/"))
            time.sleep(1.5)
            via.confere(
                len(servidor.chamadas_de("POST", "/sync/push/")) == envios, "não fica tentando de novo", obtido=envios
            )
            menu = abrir_menu_conta()
            via.confere(any("Registros não aceitos (1)" in t for t in menu), "entrada com a quantidade", obtido=menu)
            app.tocar(_controles.item_de_lista(app.dialogo(), "Registros não aceitos"))
            app.esperar_tela("Registros não aceitos")
            via.confere(
                app.contem("CIC054001", "Motivo:", "salve de novo para reenviar"),
                "tela mostra o registro e o motivo",
                obtido=app.textos()[:14],
            )
            via.confere(
                aves_no_servador()["CIC054001"]["cor"] == "Preto", "a alteração recusada não entrou no servidor"
            )
        with via.etapa("Salvar de novo volta à fila"):
            servidor.recusar.discard(identidade)
            app.voltar()
            app.esperar_tela("Aves")
            editar_ave("Piolho")
            app.esperar_sincronizado()
            via.confere(
                aves_no_servador()["CIC054001"]["cor"] == "Amarelo",
                "salvo de novo, chega ao servidor",
                obtido=aves_no_servador()["CIC054001"]["cor"],
            )
            menu = abrir_menu_conta()
            via.confere(not any("não aceitos" in t for t in menu), "entrada some do menu", obtido=menu)
            app.fechar_menu()
        with via.etapa("ou Apagar remove do aparelho"):
            servidor.recusar.add(identidade)
            editar_ave("Piolho", Cor="Roxo")
            app.esperar(lambda: not app.contem("pendente(s)"), "sair da fila", 10)
            abrir_menu_conta()
            app.tocar(_controles.item_de_lista(app.dialogo(), "Registros não aceitos"))
            app.esperar_tela("Registros não aceitos")
            app.tocar_em("Apagar deste aparelho")
            app.esperar_tela("Aves")
            via.confere(not app.contem("Piolho"), "ave some da lista", obtido=app.textos()[:10])
            app.esperar(lambda: servidor.marcas_de(EMAIL) == ["CIC054001"], "a exclusão chegar ao servidor", 15)
            via.confere(True, "exclusão propagada")


def main():
    try:
        return _suitec.main(globals(), limpar=limpar)
    finally:
        # O app do último bloco sai antes de a pasta de teste ser apagada.
        if app is not None:
            app.encerrar()


if __name__ == "__main__":
    sys.exit(main())
