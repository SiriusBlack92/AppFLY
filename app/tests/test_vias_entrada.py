# ============================================================
# tests/test_vias_entrada.py — entrar na conta, de ponta a ponta
# ------------------------------------------------------------
# O app inteiro (main() real) contra um servidor de mentira com o
# contrato do real. Cada bloco percorre as vias da conta pelo caminho
# do criador: primeiro uso, entrar, criar conta, verificar e-mail,
# recuperar e trocar a senha, bloqueio por digital, sessão encerrada,
# sair, excluir a conta e o que acontece quando algo dá errado.
# Uso: python tests/test_vias_entrada.py
# ============================================================
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _app_e2e
import _controles
import _isolated  # noqa: F401 — dados fictícios, rede bloqueada, sessão de teste
import _suitec
import flet as ft
from _app_e2e import NOME_ENTRADA, DigitalFalsa
from _servidor_falso import CODIGO_INVALIDO, LOGIN_RECUSADO, SENHA
from _via import Via
from config import COOKIES_URL, PRIVACY_URL, TERMOS_URL
from fluxo import telas as fluxo_telas
from services import diagnostico
from services import storage as storage_mod
from services.api_client import api

_contagem = {"n": 0}
app = None
servidor = None
EMAIL = "criador@teste.com"
NOVA_SENHA = "Nova-Senha-456"


# Via(s) de tools/vias.py coberta(s) por cada bloco (lido por tools/testar_vias.py).
COBERTURA = {
    "test_entrada_recusada": ["E01", "E03", "E04"],
    "test_entrar_e_reabrir": ["E02", "E12"],
    "test_entrar_sem_internet": ["E05"],
    "test_limite_de_tentativas": ["E06"],
    "test_criar_conta": ["E07", "E08", "E09"],
    "test_verificar_email": ["E10", "E11"],
    "test_bloqueio_por_digital": ["E13", "E14"],
    "test_sessao_encerrada": ["E15"],
    "test_token_vence": ["E16"],
    "test_recuperar_senha": ["E17", "E18"],
    "test_alterar_senha": ["E19"],
    "test_perfil_do_criador": ["E20"],
    "test_sair": ["E21"],
    "test_sair_com_pendencias": ["E22"],
    "test_excluir_conta": ["E23", "E24"],
    "test_politica_de_privacidade": ["E25"],
    "test_erro_fica_registrado": ["X04"],
}


def limpar():
    """Cada bloco começa com o celular na fábrica e o servidor vazio."""
    global app, servidor
    app, servidor = _app_e2e.recomecar(app)


# ------------------------------------------------------------
# O que o criador faz, em mais de um bloco
# ------------------------------------------------------------


def registrar(email="novo@teste.com", senha=SENHA, nome="Zé Novo"):
    """Criar conta pelo caminho do criador: termina em Verificar e-mail."""
    app.tocar_em("Criar conta")
    app.esperar_tela("Criar conta")
    app.escrever("Seu nome", nome)
    app.escrever("E-mail", email)
    app.escrever("Senha", senha)
    app.escrever("Confirme a senha", senha)
    app.marcar("Li e aceito")
    app.tocar_em("Criar conta")
    app.esperar_tela("Verificar e-mail")


def codigo_errado(email, fim="verificacao"):
    verdadeiro = servidor.codigo_de(email, fim)
    return "000000" if verdadeiro != "000000" else "000001"


# ------------------------------------------------------------
# E01, E03, E04 — primeiro uso e entrada recusada
# ------------------------------------------------------------


def test_entrada_recusada():
    with Via("E01", _contagem) as via:
        with via.etapa("Abre o app sem sessão salva"):
            via.confere(app.nome_da_tela == NOME_ENTRADA, "tela de entrada", obtido=app.nome_da_tela)
            via.confere(
                app.campo("E-mail") is not None and app.campo("Senha") is not None and "Entrar" in app.textos(),
                "campos E-mail, Senha e o botão Entrar",
                obtido=app.textos()[:8],
            )
            via.confere(not app.tem_sessao_salva(), "nenhuma sessão gravada", obtido=app.arquivos())

        with via.etapa("Toca em Entrar sem preencher"):
            app.limpar_avisos()
            app.tocar_em("Entrar")
            via.confere(
                app.campo("E-mail").error == "Informe seu e-mail" and app.campo("Senha").error == "Informe sua senha",
                "cada campo vazio é apontado",
            )
            via.confere(not servidor.chamadas_de("POST", "/auth/login/"), "nada vai ao servidor com o formulário vazio")

    servidor.criar_conta()
    for codigo, email, senha in (("E03", EMAIL, "senha-errada"), ("E04", "ninguem@teste.com", SENHA)):
        with Via(codigo, _contagem) as via:
            with via.etapa("Digita e-mail e senha errada e toca em Entrar"):
                app.escrever("E-mail", email)
                app.escrever("Senha", senha)
                app.limpar_avisos()
                app.tocar_em("Entrar")
                app.esperar(lambda: app.campo("Senha").error is not None, "o erro aparecer no campo Senha")
            with via.etapa("Servidor responde 401 e o erro aparece no campo Senha"):
                via.confere(
                    app.campo("Senha").error == LOGIN_RECUSADO,
                    "mensagem do servidor no campo Senha",
                    obtido=app.campo("Senha").error,
                )
                via.confere(app.campo("E-mail").error is None, "campo E-mail sem erro")
                via.confere(
                    "Entrar" in app.textos() and not app.avisos(),
                    "botão volta ao normal, sem aviso extra",
                    obtido=app.textos()[:6],
                )
            with via.etapa("Continua na tela de entrada e nenhuma sessão é criada"):
                via.confere(app.nome_da_tela == NOME_ENTRADA, "continua na entrada")
                via.confere(not app.tem_sessao_salva(), "nenhuma sessão gravada", obtido=app.arquivos())
                via.confere(not api.has_token(), "nenhum token guardado no app")


def test_entrar_e_reabrir():
    servidor.criar_conta()
    with Via("E02", _contagem) as via:
        with via.etapa("Digita e-mail e senha e toca em Entrar"):
            app.entrar()
            via.confere(True, "painel abre", obtido=app.nome_da_tela)
        with via.etapa("Servidor devolve tokens e dados da conta"):
            chamadas = servidor.chamadas_de("POST", "/auth/login/")
            via.confere(
                len(chamadas) == 1 and chamadas[0] == {"email": EMAIL, "password": SENHA},
                "um pedido de login com e-mail e senha",
                obtido=chamadas,
            )
            via.confere(app.tem_sessao_salva(), "sessão é gravada cifrada no aparelho", obtido=app.arquivos())
        with via.etapa("Painel abre com os totais"):
            via.confere(
                app.contem("Olá, Criador", "No plantel"), "cabeçalho com o nome e os totais", obtido=app.textos()[:8]
            )
        with via.etapa("Sincronização inicial roda em segundo plano (sem o criador pedir)"):
            app.esperar(lambda: servidor.chamadas_de("GET", "/sync/pull/"), "a sincronização logo depois de entrar", 15)
            via.confere(app.contem("Online"), "status Online no cabeçalho", obtido=app.textos()[:6])
            via.confere(
                any(n.startswith("plantel/") for n in app.arquivos()), "plantel local criado", obtido=app.arquivos()
            )

    # E12: fecha o app e abre de novo — com sessão salva, abre direto.
    with Via("E12", _contagem) as via:
        with via.etapa("Abre o app de novo"):
            logins = len(servidor.chamadas_de("POST", "/auth/login/"))
            leituras = len(servidor.chamadas_de("GET", "/sync/pull/"))
            app.reabrir()
            via.confere(app.nome_da_tela == "Painel", "painel abre direto, sem pedir senha", obtido=app.nome_da_tela)
            via.confere(len(servidor.chamadas_de("POST", "/auth/login/")) == logins, "nenhum novo login foi preciso")
            app.esperar(
                lambda: len(servidor.chamadas_de("GET", "/sync/pull/")) > leituras, "a sincronização de abrir o app", 15
            )
            via.confere(True, "com internet: sincroniza ao abrir")


def test_entrar_sem_internet():
    servidor.criar_conta()
    with Via("E05", _contagem) as via:
        servidor.fora_do_ar = True
        with via.etapa("Abre o app sem sinal"):
            app.reabrir()
            via.confere(app.nome_da_tela == NOME_ENTRADA, "tela de entrada")
            app.esperar(lambda: app.contem("Sem internet"), "o aviso «Sem internet» aparecer", 10)
            via.confere(
                app.contem("Entrar numa conta exige conexão"),
                "aviso de que entrar exige conexão",
                obtido=app.textos()[:12],
            )
        with via.etapa("Tenta entrar: falha de rede, não de senha"):
            app.escrever("E-mail", EMAIL)
            app.escrever("Senha", SENHA)
            aviso = app.tocar_e_ver_aviso("Entrar")
            via.confere(
                "Sem contato com o servidor" in aviso and "continuam salvos" in aviso,
                "erro do botão diz que os dados continuam no aparelho",
                obtido=aviso,
            )
            via.confere(app.campo("Senha").error is None, "a senha certa não aparece como errada")
        with via.etapa("Nada é gravado e continua na entrada"):
            via.confere(
                app.nome_da_tela == NOME_ENTRADA and not app.tem_sessao_salva(),
                "sem sessão, na entrada",
                obtido=app.arquivos(),
            )
            servidor.fora_do_ar = False


def test_limite_de_tentativas():
    servidor.criar_conta()
    with Via("E06", _contagem) as via:
        with via.etapa("Erra a senha 10 vezes"):
            app.escrever("E-mail", EMAIL)
            app.escrever("Senha", "errada")
            for _ in range(10):
                app.campo("Senha").error = None
                app.tocar_em("Entrar")
                app.esperar(lambda: app.campo("Senha").error == LOGIN_RECUSADO, "a recusa da senha", 8)
            pedidos = servidor.chamadas_de("POST", "/auth/login/")
            via.confere(len(pedidos) == 10, "dez pedidos de login", obtido=len(pedidos))
        with via.etapa("11.ª tentativa recebe 429"):
            app.campo("Senha").error = None
            app.escrever("Senha", SENHA)  # nem a senha certa passa agora
            aviso = app.tocar_e_ver_aviso("Entrar")
            via.confere(
                "Muitas tentativas" in aviso and "Aguarde cerca de" in aviso,
                "mensagem de aguardar, com o tempo que falta",
                obtido=aviso,
            )
            via.confere(app.campo("Senha").error is None, "erro de limite não suja o campo Senha")
        with via.etapa("Nenhuma sessão é criada"):
            via.confere(app.nome_da_tela == NOME_ENTRADA and not api.has_token(), "continua na entrada, sem sessão")


# ------------------------------------------------------------
# E07, E08, E09 — criar conta
# ------------------------------------------------------------


def test_criar_conta():
    servidor.criar_conta(email="jaexiste@teste.com")
    with Via("E09", _contagem) as via:
        with via.etapa("Toca em Criar conta"):
            app.tocar_em("Criar conta")
            via.confere(app.nome_da_tela == "Criar conta", "formulário de cadastro", obtido=app.nome_da_tela)
        with via.etapa("Senhas diferentes → campo de confirmação"):
            app.escrever("Seu nome", "Zé Novo")
            app.escrever("E-mail", "novo@teste.com")
            app.escrever("Senha", SENHA)
            app.escrever("Confirme a senha", "outra-coisa")
            app.tocar_em("Criar conta")
            via.confere(
                app.campo("Confirme a senha").error == "As senhas não coincidem",
                "campo de confirmação apontado",
                obtido=app.campo("Confirme a senha").error,
            )
            via.confere(
                not servidor.chamadas_de("POST", "/auth/register/"), "o que o app já detecta não vai ao servidor"
            )
        with via.etapa("Senha curta → campo Senha"):
            app.escrever("Senha", "123")
            app.escrever("Confirme a senha", "123")
            app.tocar_em("Criar conta")
            via.confere(
                app.campo("Senha").error == "Use pelo menos 8 caracteres",
                "campo Senha apontado",
                obtido=app.campo("Senha").error,
            )
        with via.etapa("Sem aceitar os Termos e a Política → aviso"):
            app.escrever("Senha", SENHA)
            app.escrever("Confirme a senha", SENHA)
            aviso = app.tocar_e_ver_aviso("Criar conta")
            via.confere(
                "aceitar os Termos de Uso e a Política de Privacidade" in aviso,
                "aviso pedindo os Termos e a Política",
                obtido=aviso,
            )
            via.confere(not servidor.chamadas_de("POST", "/auth/register/"), "nada foi ao servidor")
        with via.etapa("Senha comum → servidor recusa → campo Senha"):
            app.marcar("Li e aceito")
            app.escrever("Senha", "senha123")
            app.escrever("Confirme a senha", "senha123")
            app.tocar_em("Criar conta")
            app.esperar(lambda: app.campo("Senha").error is not None, "o servidor recusar a senha comum")
            via.confere(
                app.campo("Senha").error == "Esta senha é muito comum.",
                "motivo do servidor no campo Senha",
                obtido=app.campo("Senha").error,
            )
            via.confere(app.nome_da_tela == "Criar conta", "continua no cadastro")

    with Via("E08", _contagem) as via:
        with via.etapa("Preenche com e-mail já cadastrado e toca em Criar conta"):
            app.escrever("E-mail", "jaexiste@teste.com")
            app.escrever("Senha", SENHA)
            app.escrever("Confirme a senha", SENHA)
            app.campo("E-mail").error = None
            app.tocar_em("Criar conta")
            app.esperar(lambda: app.campo("E-mail").error is not None, "o erro no campo E-mail")
        with via.etapa("Servidor responde 400 e o erro aparece no campo E-mail"):
            via.confere(
                app.campo("E-mail").error == "Já existe uma conta com este e-mail.",
                "motivo no campo E-mail",
                obtido=app.campo("E-mail").error,
            )
            via.confere(
                app.nome_da_tela == "Criar conta" and not api.has_token(), "continua no cadastro, sem conta criada"
            )

    with Via("E07", _contagem) as via:
        with via.etapa("Preenche nome, e-mail, senha e confirmação; marca a Política; toca em Criar conta"):
            app.escrever("E-mail", "novo@teste.com")
            app.campo("E-mail").error = None
            app.campo("Senha").error = None
            app.tocar_em("Criar conta")
            app.esperar_tela("Verificar e-mail")
            pedidos = servidor.chamadas_de("POST", "/auth/register/")
            via.confere(
                pedidos
                and pedidos[-1]
                == {"name": "Zé Novo", "email": "novo@teste.com", "password": SENHA, "accepted_terms": True},
                "pedido de cadastro completo",
                obtido=pedidos[-1:],
            )
        with via.etapa("Servidor devolve tokens"):
            via.confere(
                "novo@teste.com" in servidor.contas
                and not servidor.contas["novo@teste.com"]["email_verified"]
                and api.has_token()
                and app.tem_sessao_salva(),
                "conta criada (e-mail ainda sem confirmar) e sessão no aparelho",
            )
            via.confere(bool(servidor.codigo_de("novo@teste.com")), "código de verificação gerado")
        with via.etapa("Tela Verificar e-mail mostra o endereço"):
            via.confere(
                app.contem("novo@teste.com", "código de 6 dígitos"),
                "endereço e pedido do código na tela",
                obtido=app.textos()[:8],
            )


# ------------------------------------------------------------
# E10, E11 — verificar o e-mail
# ------------------------------------------------------------


def test_verificar_email():
    registrar()
    email = "novo@teste.com"
    with Via("E11", _contagem) as via:
        with via.etapa("Código errado → erro no campo"):
            app.escrever("Código de 6 dígitos", codigo_errado(email))
            app.tocar_em("Confirmar e-mail")
            app.esperar(lambda: app.campo("Código de 6 dígitos").error == CODIGO_INVALIDO, "a recusa do código")
            via.confere(
                app.nome_da_tela == "Verificar e-mail" and not servidor.contas[email]["email_verified"],
                "nada muda: continua na verificação",
            )
        with via.etapa("Toca em Reenviar → novo código"):
            antigo = servidor.codigo_de(email)
            app.limpar_avisos()
            app.tocar_em("Reenviar código")
            app.esperar(lambda: any("novo código" in a for a in app.avisos()), "o aviso de reenvio")
            via.confere(servidor.codigo_de(email) != antigo, "o código mudou no servidor")
            via.confere(
                "Confirmar e-mail" in app.textos(),
                "o botão de confirmar não entra em «Aguarde» por causa do reenvio",
                obtido=app.textos()[:6],
            )
        with via.etapa("Reenviar de novo em menos de 1 minuto → mensagem de aguardar"):
            aviso = app.tocar_e_ver_aviso("Reenviar código")
            via.confere(
                "Muitas tentativas" in aviso and "Aguarde cerca de" in aviso, "mensagem de aguardar", obtido=aviso
            )
        with via.etapa("Toca em Agora não → painel com aviso de confirmar e-mail"):
            app.tocar_em("Agora não")
            app.esperar_tela("Painel")
            via.confere(
                app.contem("Confirme o seu e-mail"), "painel com o aviso de confirmar e-mail", obtido=app.textos()[:12]
            )

    with Via("E10", _contagem) as via:
        with via.etapa("Toca em Verificar agora e informa o código de 6 dígitos"):
            app.tocar_em("Verificar agora")
            app.esperar_tela("Verificar e-mail")
            app.escrever("Código de 6 dígitos", servidor.codigo_de(email))
            app.tocar_em("Confirmar e-mail")
            app.esperar_tela("Painel")
        with via.etapa("Servidor confirma; painel abre sem o aviso de confirmar"):
            via.confere(servidor.contas[email]["email_verified"], "e-mail marcado como verificado")
            via.confere(not app.contem("Confirme o seu e-mail"), "sem aviso de confirmar e-mail")
            app.aba("Conta")
            app.esperar(lambda: app.titulo_do_dialogo() == "Conta", "o menu Conta abrir")
            via.confere(
                not any("Verificar e-mail" in t for t in app.textos_do_dialogo()),
                "menu Conta sem «Verificar e-mail»",
                obtido=app.textos_do_dialogo(),
            )
            app.fechar_menu()


# ------------------------------------------------------------
# E13, E14 — bloqueio por digital
# ------------------------------------------------------------


def test_bloqueio_por_digital():
    servidor.criar_conta()
    app.entrar()
    digital = DigitalFalsa(reconhece=True)
    digital.instalar()
    try:
        with Via("E14", _contagem) as via:
            with via.etapa("Abre Conta e liga «Pedir digital ao abrir»"):
                app.aba("Conta")
                app.esperar(lambda: app.titulo_do_dialogo() == "Conta", "o menu Conta abrir")
                via.confere(
                    any("Pedir digital ao abrir" in t for t in app.textos_do_dialogo()),
                    "a opção aparece quando o aparelho tem digital",
                    obtido=app.textos_do_dialogo(),
                )
                app.liga("Pedir digital ao abrir", True)
                app.fechar_menu()
            with via.etapa("Fecha o app e abre de novo: tela de bloqueio aparece"):
                app.reabrir()
                app.esperar_tela("Bloqueio")
                via.confere(
                    app.contem("está bloqueado", "Confirme sua digital"),
                    "tela de bloqueio, sem dados do plantel",
                    obtido=app.textos()[:6],
                )
                via.confere(not app.contem("Olá,"), "nenhum dado do plantel é montado")

        with Via("E13", _contagem) as via:
            with via.etapa("Digital recusada → continua bloqueado"):
                digital.reconhece = False
                app.limpar_avisos()
                app.tocar_em("Desbloquear com digital")
                app.esperar(
                    lambda: any("Digital não reconhecida" in a for a in app.avisos()), "o aviso de digital recusada"
                )
                via.confere(app.nome_da_tela == "Bloqueio" and not app.contem("Olá,"), "continua bloqueado, sem dados")
            with via.etapa("Digital certa → painel"):
                digital.reconhece = True
                app.limpar_avisos()
                app.tocar_em("Desbloquear com digital")
                app.esperar_tela("Painel")
                via.confere(digital.pedidos == 2, "o leitor foi chamado a cada toque", obtido=digital.pedidos)
            with via.etapa("«Entrar com a senha» → tela de entrada, sessão encerrada"):
                app.reabrir()
                app.esperar_tela("Bloqueio")
                logouts = len(servidor.chamadas_de("POST", "/auth/logout/"))
                app.tocar_em("Entrar com a senha")
                app.esperar_tela(NOME_ENTRADA)
                via.confere(not app.tem_sessao_salva(), "sessão encerrada no aparelho", obtido=app.arquivos())
                via.confere(len(servidor.chamadas_de("POST", "/auth/logout/")) > logouts, "servidor recebeu o logout")

        with Via("E14", _contagem) as via:
            with via.etapa("Desliga em Conta → próxima abertura é direta"):
                app.entrar()
                app.aba("Conta")
                app.esperar(lambda: app.titulo_do_dialogo() == "Conta", "o menu Conta abrir")
                app.liga("Pedir digital ao abrir", False)
                app.fechar_menu()
                app.reabrir()
                via.confere(app.nome_da_tela == "Painel", "abre direto, sem bloqueio", obtido=app.nome_da_tela)
    finally:
        digital.desinstalar()


# ------------------------------------------------------------
# E15, E16 — sessão encerrada e token que vence
# ------------------------------------------------------------


def test_sessao_encerrada():
    servidor.criar_conta()
    app.entrar()
    app.esperar_sincronizado()
    plantel = [n for n in app.arquivos() if n.startswith("plantel/")]
    with Via("E15", _contagem) as via:
        with via.etapa("Senha redefinida em outro aparelho: as sessões desta conta são encerradas"):
            servidor.encerrar_sessoes(EMAIL)
            servidor.vencer_todos_os_access()
        with via.etapa("App abre com a sessão salva; sincronização recebe 401 e o refresh é recusado"):
            app.reabrir()
            app.esperar_tela(NOME_ENTRADA, limite=15)
        with via.etapa("Sessão é encerrada: entrada com aviso"):
            via.confere(
                app.contem("A sessão foi encerrada", "Entre novamente"),
                "entrada com o aviso de sessão encerrada",
                obtido=app.textos()[:10],
            )
            via.confere(not api.has_token() and not app.tem_sessao_salva(), "sessão encerrada no aparelho")
        with via.etapa("Arquivo do plantel preservado; basta entrar de novo"):
            via.confere(
                plantel and all(n in app.arquivos() for n in plantel),
                "plantel local continua no aparelho",
                obtido=app.arquivos(),
            )
            app.entrar()
            via.confere(app.nome_da_tela == "Painel", "entra de novo normalmente")


def test_token_vence():
    servidor.criar_conta()
    app.entrar()
    app.esperar_sincronizado()
    with Via("E16", _contagem) as via:
        with via.etapa("Token de acesso vence; pedido recebe 401"):
            servidor.vencer_todos_os_access()
            servidor.limpar_chamadas()
            aviso = app.sincronizar_agora()
        with via.etapa("App renova com o refresh e o pedido é repetido: o criador não percebe"):
            via.confere(aviso == "Tudo sincronizado.", "resultado normal, sem erro", obtido=aviso)
            via.confere(
                len(servidor.chamadas_de("POST", "/auth/refresh/")) == 1,
                "uma renovação",
                obtido=len(servidor.chamadas_de("POST", "/auth/refresh/")),
            )
        with via.etapa("Novos tokens são gravados"):
            salvos = storage_mod.SessionStorage().load_session()
            via.confere(
                salvos["access"] in servidor.access and salvos["refresh"] in servidor.refresh,
                "o par novo de tokens está no aparelho",
            )


# ------------------------------------------------------------
# E17, E18 — esqueci a senha
# ------------------------------------------------------------


def test_recuperar_senha():
    servidor.criar_conta()
    with Via("E18", _contagem) as via:
        with via.etapa("Toca em Esqueci a senha e informa um e-mail sem conta → mesma resposta"):
            app.tocar_em("Esqueci a senha")
            app.esperar_tela("Recuperar senha")
            app.escrever("E-mail", "ninguem@teste.com")
            app.tocar_em("Enviar código")
            app.esperar(lambda: app.visivel("Se existir uma conta"), "a confirmação de envio (igual com ou sem conta)")
            via.confere(
                len(servidor.chamadas_de("POST", "/auth/forgot-password/")) == 1
                and servidor.codigo_de("ninguem@teste.com") == "",
                "mesma resposta; nenhum código para quem não tem conta",
            )
            app.tocar_em("Usar outro e-mail")
            app.esperar_tela(NOME_ENTRADA)
        with via.etapa("Código errado → erro; senha não é alterada"):
            app.tocar_em("Esqueci a senha")
            app.esperar_tela("Recuperar senha")
            app.escrever("E-mail", EMAIL)
            app.tocar_em("Enviar código")
            app.esperar(lambda: app.visivel("Se existir uma conta"), "a confirmação de envio")
            app.escrever("Código de 6 dígitos", codigo_errado(EMAIL, "recuperacao"))
            app.escrever("Nova senha", NOVA_SENHA)
            app.escrever("Confirme a nova senha", NOVA_SENHA)
            app.tocar_em("Redefinir senha")
            app.esperar(lambda: app.campo("Código de 6 dígitos").error == CODIGO_INVALIDO, "a recusa do código")
            via.confere(
                servidor.contas[EMAIL]["senha"] == SENHA and app.nome_da_tela == "Recuperar senha",
                "senha não foi alterada e pode tentar de novo",
            )

    with Via("E17", _contagem) as via:
        with via.etapa("Informa código e senha nova; app pede /auth/reset-password/"):
            app.escrever("Código de 6 dígitos", servidor.codigo_de(EMAIL, "recuperacao"))
            pedidos = len(servidor.chamadas_de("POST", "/auth/reset-password/"))
            aviso = app.tocar_e_ver_aviso("Redefinir senha")
            via.confere(aviso == "Senha redefinida. Entre com a nova senha.", "aviso de senha redefinida", obtido=aviso)
            via.confere(
                len(servidor.chamadas_de("POST", "/auth/reset-password/")) == pedidos + 1,
                "pedido de redefinição enviado",
            )
        with via.etapa("Volta para a entrada e entra com a senha nova"):
            via.confere(app.nome_da_tela == NOME_ENTRADA, "de volta à entrada")
            app.entrar(senha=NOVA_SENHA)
            via.confere(app.nome_da_tela == "Painel", "entra com a senha nova")


# ------------------------------------------------------------
# E19 — alterar a senha
# ------------------------------------------------------------


def test_alterar_senha():
    servidor.criar_conta()
    app.entrar()
    app.esperar_sincronizado()
    outro = servidor.sessao_de_outro_aparelho(EMAIL)  # um segundo aparelho na conta
    with Via("E19", _contagem) as via:
        with via.etapa("Abre Conta → Alterar senha; senha atual errada → erro"):
            app.menu("Alterar senha")
            app.esperar_tela("Alterar senha")
            app.escrever("Senha atual", "errada")
            app.escrever("Nova senha", NOVA_SENHA)
            app.escrever("Confirme a nova senha", NOVA_SENHA)
            app.tocar_em("Alterar senha")
            app.esperar(lambda: app.campo("Senha atual").error is not None, "o erro no campo Senha atual")
            via.confere(
                app.campo("Senha atual").error == "Senha atual incorreta.",
                "erro no campo Senha atual",
                obtido=app.campo("Senha atual").error,
            )
            via.confere(
                app.nome_da_tela == "Alterar senha" and servidor.contas[EMAIL]["senha"] == SENHA,
                "senha não foi trocada",
            )
        with via.etapa("Senha atual certa e senha nova → senha trocada"):
            app.escrever("Senha atual", SENHA)
            aviso = app.tocar_e_ver_aviso("Alterar senha")
            via.confere(aviso == "Senha alterada.", "aviso de senha alterada", obtido=aviso)
            app.esperar_tela("Painel")
            via.confere(servidor.contas[EMAIL]["senha"] == NOVA_SENHA, "senha trocada no servidor")
        with via.etapa("Este aparelho continua conectado"):
            via.confere(app.sincronizar_agora() == "Tudo sincronizado.", "a sessão deste aparelho segue valendo")
        with via.etapa("Outro aparelho com a conta é desconectado"):
            via.confere(
                outro["refresh"] not in servidor.refresh,
                "a sessão do outro aparelho foi encerrada",
                obtido=list(servidor.refresh),
            )


# ------------------------------------------------------------
# E20 — perfil do criador
# ------------------------------------------------------------


def test_perfil_do_criador():
    servidor.criar_conta()
    app.entrar()
    app.esperar_sincronizado()
    with Via("E20", _contagem) as via:
        with via.etapa("Abre Conta → Perfil do criador e preenche"):
            app.menu("Perfil do criador")
            app.esperar_tela("Perfil do criador")
            app.escrever("Nome do criador", "José")
            app.escrever("Nome do canaril", "Canaril Boa Vista")
            app.escrever("Sigla da anilha", "CIC")
            app.escrever("Nº do criador", "054")
        with via.etapa("Salva; nome do cabeçalho muda"):
            aviso = app.tocar_e_ver_aviso("Salvar")
            via.confere(aviso == "Perfil do criador salvo.", "aviso de salvo", obtido=aviso)
            app.esperar_tela("Painel")
            via.confere(app.contem("Olá, José"), "cabeçalho com o nome do criador", obtido=app.textos()[:6])
        with via.etapa("Nova ave já sugere a anilha com a sigla"):
            app.tocar_em("Nova ave")
            app.esperar_tela("Cadastro de ave")
            via.confere(
                app.campo("Anilha").value == "CIC054001",
                "anilha sugerida pelo perfil",
                obtido=app.campo("Anilha").value,
            )
            app.voltar()
            app.esperar_tela("Painel")
        with via.etapa("Chega ao servidor"):
            app.esperar(
                lambda: any(r.get("sigla_anilha") == "CIC" for r in servidor.registros_de(EMAIL)),
                "o perfil do criador no servidor",
                10,
            )
            via.confere(True, "perfil sincronizado")


# ------------------------------------------------------------
# E21, E22 — sair
# ------------------------------------------------------------


def test_sair():
    servidor.criar_conta()
    app.entrar()
    app.cadastrar_ave("CIC054001", nome="Piolho")
    app.esperar_sincronizado()
    plantel = [n for n in app.arquivos() if n.startswith("plantel/")]
    with Via("E21", _contagem) as via:
        with via.etapa("Abre Conta → Sair; sem pendências, sai direto"):
            logouts = len(servidor.chamadas_de("POST", "/auth/logout/"))
            app.menu("Sair")
            app.esperar_tela(NOME_ENTRADA)
            via.confere(
                len(servidor.chamadas_de("POST", "/auth/logout/")) == logouts + 1,
                "servidor recebe /auth/logout/",
                obtido=servidor.chamadas_de("POST", "/auth/logout/")[-1:],
            )
        with via.etapa("Tela de entrada; sessão encerrada; arquivo do plantel preservado"):
            via.confere(
                not app.tem_sessao_salva() and not api.has_token(),
                "sessão encerrada no aparelho",
                obtido=app.arquivos(),
            )
            via.confere(
                plantel and all(n in app.arquivos() for n in plantel), "plantel fica no aparelho", obtido=app.arquivos()
            )
        with via.etapa("Abre o app de novo: volta à entrada e entra com o plantel em dia"):
            app.reabrir()
            via.confere(app.nome_da_tela == NOME_ENTRADA, "tela de entrada")
            app.entrar()
            via.confere(app.contem("Piolho"), "plantel de volta no painel", obtido=app.textos()[-8:])


def test_sair_com_pendencias():
    servidor.criar_conta()
    app.entrar()
    app.esperar_sincronizado()
    servidor.fora_do_ar = True
    with Via("E22", _contagem) as via:
        with via.etapa("Fica sem internet e cadastra uma ave"):
            app.cadastrar_ave("CIC054001", nome="Piolho")
            app.esperar(
                lambda: app.contem("Offline", "pendente(s)"), "o cabeçalho mostrar offline com a alteração pendente", 15
            )
            via.confere(
                app.contem("1 alteração(ões) salva(s)"),
                "aviso de alteração aguardando internet",
                obtido=app.textos()[:12],
            )
        with via.etapa("Abre Conta → Sair: diálogo com Cancelar e Sair"):
            app.menu("Sair")
            via.confere(app.esperar_dialogo("Sair da conta"), "diálogo de saída com pendências")
            via.confere(
                any("1 alteração(ões)" in t and "continuam salvas aqui" in t for t in app.textos_do_dialogo()),
                "diálogo explica que as alterações continuam salvas",
                obtido=app.textos_do_dialogo(),
            )
            botoes = app.botoes_do_dialogo()
            via.confere(
                "Cancelar" in botoes and "Sair" in botoes and "Sincronizar e sair" not in botoes,
                "opções Cancelar e Sair (sem rede, não há «Sincronizar e sair»)",
                obtido=botoes,
            )
        with via.etapa("Cancelar fica"):
            app.responder("Cancelar")
            via.confere(app.nome_da_tela == "Painel" and api.has_token(), "continua na conta")
        with via.etapa("Sair mantém as alterações para a próxima entrada"):
            app.menu("Sair")
            app.esperar_dialogo("Sair da conta")
            app.responder("Sair")
            app.esperar_tela(NOME_ENTRADA)
            servidor.fora_do_ar = False
            via.confere(not servidor.registros_de(EMAIL), "a ave ainda não chegou ao servidor")
            app.reabrir()
            via.confere(app.nome_da_tela == NOME_ENTRADA, "sem sessão: entrada")
            app.entrar()
            via.confere(
                app.contem("1 alteração(ões) salva(s)") or app.contem("Piolho"),
                "a alteração feita offline continua no aparelho",
            )
            app.esperar_sincronizado(15)
            via.confere(
                [r["anilha"] for r in servidor.registros_de(EMAIL)] == ["CIC054001"], "e é enviada quando entra de novo"
            )

        # Sincronizar e sair: o servidor estava com problema (a alteração ficou
        # pendente com o app online), voltou, e o criador pede para enviar antes.
        servidor.indisponivel = True
        app.cadastrar_ave("CIC054002", nome="Gasolina", sexo="Fêmea")
        app.esperar(
            lambda: servidor.chamadas_de("POST", "/sync/push/") and app.contem("pendente(s)"),
            "a tentativa de envio falhar",
            15,
        )
        servidor.indisponivel = False
        with via.etapa("Servidor volta; «Sincronizar e sair» envia antes de sair"):
            app.menu("Sair")
            via.confere(app.esperar_dialogo("Sair da conta"), "diálogo de saída com pendências")
            via.confere(
                "Sincronizar e sair" in app.botoes_do_dialogo(),
                "opção «Sincronizar e sair» quando há internet",
                obtido=app.botoes_do_dialogo(),
            )
            logouts = len(servidor.chamadas_de("POST", "/auth/logout/"))
            app.responder("Sincronizar e sair")
            app.esperar_tela(NOME_ENTRADA, limite=15)
            via.confere(
                [r["anilha"] for r in servidor.registros_de(EMAIL)] == ["CIC054001", "CIC054002"],
                "as duas aves chegaram ao servidor",
                obtido=[r["anilha"] for r in servidor.registros_de(EMAIL)],
            )
            via.confere(
                len(servidor.chamadas_de("POST", "/auth/logout/")) == logouts + 1,
                "e a sessão foi encerrada no servidor",
            )


# ------------------------------------------------------------
# E23, E24 — excluir a conta
# ------------------------------------------------------------


def test_excluir_conta():
    servidor.criar_conta()
    app.entrar()
    app.cadastrar_ave("CIC054001", nome="Piolho")
    app.esperar_sincronizado()
    with Via("E24", _contagem) as via:
        with via.etapa("Abre Conta → Excluir conta e dados; lê o aviso de que não tem volta"):
            app.menu("Excluir conta e dados")
            via.confere(app.esperar_dialogo("Excluir conta e dados"), "diálogo de exclusão")
            via.confere(
                any("Não tem como desfazer" in t for t in app.textos_do_dialogo()),
                "aviso de que não tem volta",
                obtido=app.textos_do_dialogo(),
            )
        with via.etapa("Toca em excluir sem informar a senha: o diálogo fica, campo apontado"):
            app.tocar_no_dialogo("Excluir conta e dados")
            via.confere(
                app.dialogo() is not None and app.campo_do_dialogo("Senha da conta").error == "Informe sua senha",
                "campo da senha apontado, diálogo continua aberto",
            )
            via.confere(not servidor.chamadas_de("DELETE", "/auth/account/"), "nada foi ao servidor")
        with via.etapa("Informa a senha errada: erro e nada é apagado"):
            app.campo_do_dialogo("Senha da conta").value = "errada"
            app.tocar_no_dialogo("Excluir conta e dados")
            app.esperar(
                lambda: (
                    app.dialogo() is not None and app.campo_do_dialogo("Senha da conta").error == "Senha incorreta."
                ),
                "o diálogo voltar com o erro no campo",
            )
            via.confere(api.has_token() and app.nome_da_tela == "Painel", "continua na conta, com os dados")
            via.confere(
                EMAIL in servidor.contas and len(servidor.registros_de(EMAIL)) == 1, "nada foi apagado no servidor"
            )
        with via.etapa("Depois de 5 erros em 1 minuto, o próximo recebe 429 → mensagem de aguardar"):
            for _ in range(4):  # 2.º ao 5.º erro: diálogo volta com o erro
                app.campo_do_dialogo("Senha da conta").value = "errada"
                app.tocar_no_dialogo("Excluir conta e dados")
                app.esperar(
                    lambda: (
                        app.dialogo() is not None and app.campo_do_dialogo("Senha da conta").error == "Senha incorreta."
                    ),
                    "o diálogo voltar com o erro no campo",
                )
            app.limpar_avisos()
            app.campo_do_dialogo("Senha da conta").value = "errada"  # 6.ª tentativa
            app.tocar_no_dialogo("Excluir conta e dados")
            app.esperar(app.avisos, "o aviso de limite")
            via.confere(
                "Muitas tentativas" in app._ultimo_aviso(),
                "depois de 5 erros o servidor manda aguardar",
                obtido=app._ultimo_aviso(),
            )
            via.confere(EMAIL in servidor.contas, "continua sem apagar nada")

    with Via("E23", _contagem) as via:
        with via.etapa("Informa a senha certa e confirma; app pede DELETE /auth/account/"):
            servidor.passar_tempo(61)  # fecha a janela do limite de tentativas
            if app.dialogo() is None:
                app.menu("Excluir conta e dados")
            app.esperar(lambda: app.dialogo() is not None, "o diálogo de exclusão", 5)
            app.campo_do_dialogo("Senha da conta").value = SENHA
            app.tocar_no_dialogo("Excluir conta e dados")
            app.esperar_tela(NOME_ENTRADA, limite=12)
            via.confere(EMAIL not in servidor.contas, "conta e registros apagados no servidor")
        with via.etapa("Plantel local é apagado; entrada com aviso"):
            via.confere(
                not any(n.startswith("plantel/") for n in app.arquivos()) and not app.tem_sessao_salva(),
                "dados do aparelho removidos",
                obtido=app.arquivos(),
            )
            via.confere(
                app.contem("Conta excluída. Obrigado por usar o AppFLY."),
                "entrada com o aviso de conta excluída",
                obtido=app.textos()[:10],
            )
            app.reabrir()
            via.confere(app.nome_da_tela == NOME_ENTRADA, "não há sessão: entrada")


# ------------------------------------------------------------
# E25 — Termos de Uso, Política de Privacidade e Política de Cookies
# ------------------------------------------------------------


def test_politica_de_privacidade():
    urls = []
    real = ft.UrlLauncher.launch_url

    async def launch_url(self, url, **kwargs):
        urls.append(url)

    ft.UrlLauncher.launch_url = launch_url
    try:
        servidor.criar_conta()
        with Via("E25", _contagem) as via:
            # O navegador do aparelho não manda o idioma do app: o endereço é que o leva.
            idioma = "?lang=pt-BR"
            with via.etapa("Toca em Termos de Uso e em Política de Privacidade na entrada"):
                for rotulo, endereco in (("Termos de Uso", TERMOS_URL), ("Política de Privacidade", PRIVACY_URL)):
                    urls.clear()
                    app.tocar_em(rotulo)
                    app.esperar(lambda: urls, "o navegador receber o endereço", 5)
                    via.confere(urls == [endereco + idioma], f"navegador abre {rotulo}", obtido=urls)
            with via.etapa("No cadastro, o aceite traz os dois documentos"):
                urls.clear()
                app.tocar_em("Criar conta")
                app.esperar_tela("Criar conta")
                via.confere(
                    app.contem("Li e aceito os ", " e a "),
                    "a frase do aceite em volta dos dois links",
                    obtido=app.textos()[:12],
                )
                app.tocar_em("Termos de Uso")
                app.esperar(lambda: urls, "o navegador receber o endereço", 5)
                via.confere(urls == [TERMOS_URL + idioma], "o link dos Termos dentro do aceite", obtido=urls)
                app.voltar()
                app.esperar_tela(NOME_ENTRADA)
            with via.etapa("…e os três documentos pelo menu Conta"):
                urls.clear()
                app.entrar()
                for rotulo, endereco in (
                    ("Termos de Uso", TERMOS_URL),
                    ("Política de Privacidade", PRIVACY_URL),
                    ("Política de Cookies", COOKIES_URL),
                ):
                    app.menu(rotulo)
                    app.esperar(lambda: urls, "o navegador receber o endereço", 5)
                    via.confere(urls == [endereco + idioma], f"menu Conta abre {rotulo}", obtido=urls)
                    urls.clear()
    finally:
        ft.UrlLauncher.launch_url = real


# ------------------------------------------------------------
# X04 — erro inesperado fica registrado
# ------------------------------------------------------------


def test_erro_fica_registrado():
    servidor.criar_conta()
    with Via("X04", _contagem) as via:
        with via.etapa("Ação do criador falha por erro de programação"):
            real = api.login
            api.login = lambda *a, **k: (_ for _ in ()).throw(TypeError("resposta sem campos"))
            try:
                app.escrever("E-mail", EMAIL)
                app.escrever("Senha", SENHA)
                aviso = app.tocar_e_ver_aviso("Entrar")
            finally:
                api.login = real
            via.confere(aviso == "Não foi possível entrar. Tente novamente.", "mensagem amigável aparece", obtido=aviso)
            via.confere(app.nome_da_tela == NOME_ENTRADA, "o app não fecha")
        with via.etapa("Erro é registrado com tela e ação"):
            erros = diagnostico.erros()
            via.confere(
                len(erros) == 1
                and erros[0]["tela"] == NOME_ENTRADA
                and erros[0]["acao"] == "Entrar"
                and erros[0]["tipo"] == "TypeError"
                and erros[0]["mensagem"] == "resposta sem campos",
                "registro: tela Entrada, ação Entrar, TypeError",
                obtido=[(e["tela"], e["acao"], e["tipo"], e["mensagem"]) for e in erros],
            )
        with via.etapa("Diagnóstico lista o erro — mesmo antes de entrar — e sobrevive a reiniciar"):
            copiados = []
            real_set = ft.Clipboard.set

            async def _set(self, value):
                copiados.append(value)

            ft.Clipboard.set = _set
            try:
                app.tocar_em("Diagnóstico")
                app.esperar(lambda: app.titulo_do_dialogo() == "Diagnóstico", "o diálogo Diagnóstico abrir")
                via.confere(
                    app.contem_no_dialogo("Tela aberta: Entrada", "Entrada › Entrar", "TypeError: resposta sem campos"),
                    "o erro na lista, com tela, ação e mensagem",
                    obtido=app.textos_do_dialogo()[:14],
                )
                app.tocar_no_dialogo("Copiar relatório")
                app.esperar(lambda: copiados, "o relatório ir para a área de transferência", 5)
                via.confere(
                    "Tela aberta: Entrada" in copiados[0] and "TypeError: resposta sem campos" in copiados[0],
                    "Copiar entrega o relatório",
                    obtido=copiados[:1],
                )
                app.responder("Fechar")
                via.confere(
                    app.dialogo() is None and app.nome_da_tela == NOME_ENTRADA,
                    "Fechar deixa a tela de entrada como estava",
                )
                app.reabrir()
                app.tocar_em("Diagnóstico")
                app.esperar(lambda: app.titulo_do_dialogo() == "Diagnóstico", "o diálogo Diagnóstico abrir")
                via.confere(
                    app.contem_no_dialogo("TypeError: resposta sem campos"),
                    "depois de fechar e abrir o app, o erro continua lá",
                    obtido=app.textos_do_dialogo()[:14],
                )
                app.responder("Fechar")
            finally:
                ft.Clipboard.set = real_set

        with via.etapa("Dentro da conta: tela que não abre fica registrada e o app segue"):
            app.entrar()
            app.cadastrar_ave("CIC054001", nome="Piolho")
            real_ficha = fluxo_telas.AveFichaScreen

            def ficha_quebrada(*args, **kwargs):
                raise ValueError("ficha não montada")

            fluxo_telas.AveFichaScreen = ficha_quebrada
            try:
                app.aba("Aves")
                app.esperar_tela("Aves")
                app.limpar_avisos()
                app.abrir_card("Piolho")
                app.esperar(app.avisos, "o aviso de tela que não abriu", 5)
            finally:
                fluxo_telas.AveFichaScreen = real_ficha
            via.confere(
                "Não foi possível abrir Ficha da ave" in app._ultimo_aviso() and "Diagnóstico" in app._ultimo_aviso(),
                "aviso amigável aponta para o Diagnóstico",
                obtido=app._ultimo_aviso(),
            )
            via.confere(app.nome_da_tela == "Aves", "fica na tela anterior, sem fechar")
        with via.etapa("Conta → Diagnóstico mostra o erro com a quantidade no menu"):
            app.aba("Conta")
            app.esperar(lambda: app.titulo_do_dialogo() == "Conta", "o menu Conta abrir")
            via.confere(
                any("Diagnóstico (2 erro(s))" in t for t in app.textos_do_dialogo()),
                "menu mostra a quantidade de erros",
                obtido=app.textos_do_dialogo(),
            )
            app.tocar(_controles.item_de_lista(app.dialogo(), "Diagnóstico"))
            app.esperar(lambda: app.titulo_do_dialogo() == "Diagnóstico", "o diálogo Diagnóstico abrir")
            via.confere(
                app.contem_no_dialogo(
                    "Tela aberta: Aves", "Aves › abrir Ficha da ave", "ValueError: ficha não montada"
                ),
                "o erro com a tela e a ação",
                obtido=app.textos_do_dialogo()[:14],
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
