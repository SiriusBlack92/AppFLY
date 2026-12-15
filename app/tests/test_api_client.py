# ============================================================
# tests/test_api_client.py — cliente HTTP: erros, tokens e sessão
# ------------------------------------------------------------
# Sem rede: as respostas são simuladas. O que se garante aqui:
#   • erro de senha NÃO vira "sessão encerrada";
#   • access expirado renova UMA vez e o par novo de tokens é
#     entregue para ser gravado (o refresh troca a cada uso);
#   • falta de rede na renovação NÃO encerra a sessão;
#   • refresh recusado pelo servidor ENCERRA (definitivo).
# Uso: python tests/test_api_client.py
# ============================================================
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _isolated  # noqa: F401 — dados fictícios, rede bloqueada, sessão de teste
import _suitec
import requests
from services.api_client import RECUSADO, RENOVOU, SEM_REDE, APIClient, APIError, api, erro_autenticacao_definitivo

_verificacoes = 0


# Via(s) de tools/vias.py coberta(s) por cada bloco (lido por tools/testar_vias.py).
COBERTURA = {
    "test_login_ok_e_recusado": ["E02", "E03", "E04"],
    "test_erros_por_campo_e_limite": ["E08", "E06", "S10"],
    "test_renova_no_401_e_entrega_os_tokens_novos": ["E16"],
    "test_falta_de_rede_na_renovacao_nao_encerra_a_sessao": ["E05", "E16"],
    "test_refresh_recusado_encerra_a_sessao": ["E15"],
    "test_renovacao_concorrente_faz_uma_so_requisicao": ["E16"],
    "test_sem_rede_e_limite_de_tentativas": ["E18"],
    "test_sair_sem_rede_nao_bloqueia_o_logout_local": ["E21", "E22"],
    "test_dados_da_conta_e_sync": ["E10", "E11", "E17", "E19", "E23", "S01"],
    "test_verificacao_de_conectividade": ["E05"],
}


def ok(condicao, mensagem):
    global _verificacoes
    _verificacoes += 1
    if not condicao:
        raise AssertionError(mensagem)


class Resposta:
    def __init__(self, status, corpo=None, texto="", headers=None):
        self.status_code = status
        self._corpo = corpo
        self.text = texto
        self.headers = headers or {}

    def json(self):
        if self._corpo is None:
            raise ValueError("sem JSON")
        return self._corpo


class ServidorFalso:
    """Respostas em fila por rota; guarda cada chamada feita."""

    def __init__(self, cliente: APIClient):
        self.chamadas = []
        self.rotas = {}
        cliente._session.request = self.request

    def quando(self, metodo, caminho, *respostas):
        self.rotas[(metodo, caminho)] = list(respostas)

    def request(self, metodo, url, timeout=None, **kwargs):
        caminho = url.split("/api/v1", 1)[1]
        kwargs = dict(kwargs, headers=dict(kwargs.get("headers") or {}))
        self.chamadas.append({"metodo": metodo, "caminho": caminho, **kwargs})
        fila = self.rotas.get((metodo, caminho))
        if not fila:
            raise AssertionError(f"rota não programada: {metodo} {caminho}")
        item = fila.pop(0) if len(fila) > 1 else fila[0]
        if isinstance(item, Exception):
            raise item
        return item

    def cabecalhos(self, indice=-1):
        return self.chamadas[indice].get("headers") or {}


def novo():
    cliente = APIClient()
    servidor = ServidorFalso(cliente)
    return cliente, servidor


def test_login_ok_e_recusado():
    cliente, servidor = novo()
    servidor.quando(
        "POST",
        "/auth/login/",
        Resposta(200, {"access": "a1", "refresh": "r1", "user": {"email": "x@y.com"}, "server_time": "t"}),
        Resposta(401, {"detail": "E-mail ou senha incorretos."}),
    )
    dados = cliente.login("x@y.com", "senha")
    ok(dados["access"] == "a1" and dados["user"]["email"] == "x@y.com", "login devolve tokens e usuário")
    ok(servidor.cabecalhos().get("Authorization") == "", "entrada não manda token de outra conta")
    ok(servidor.chamadas[0]["json"] == {"email": "x@y.com", "password": "senha"}, "corpo do login")

    try:
        cliente.login("x@y.com", "errada")
    except APIError as err:
        ok(
            err.status_code == 401 and err.message == "E-mail ou senha incorretos.",
            "senha errada devolve a mensagem do servidor (e não tenta renovar token)",
        )
    else:
        raise AssertionError("senha errada foi aceita")


def test_erros_por_campo_e_limite():
    cliente, servidor = novo()
    servidor.quando(
        "POST",
        "/auth/register/",
        Resposta(
            400,
            {
                "password": ["Esta senha é muito comum."],
                "email": ["Informe um endereço de e-mail válido."],
            },
        ),
    )
    try:
        cliente.register("Zé", "email-sem-arroba", "12345678")
    except APIError as err:
        ok(
            err.campos == {"password": "Esta senha é muito comum.", "email": "Informe um endereço de e-mail válido."},
            "erros de validação chegam por campo",
        )
        ok(
            "E-mail: Informe um endereço" in err.message and "Senha: Esta senha é muito comum." in err.message,
            "mensagem única traduz os nomes dos campos",
        )
    else:
        raise AssertionError("cadastro inválido foi aceito")

    cliente, servidor = novo()
    servidor.quando("POST", "/auth/login/", Resposta(429, {"detail": "Qualquer coisa."}))
    try:
        cliente.login("a@b.com", "x")
    except APIError as err:
        ok(err.status_code == 429 and "Muitas tentativas" in err.message, "limite de tentativas tem mensagem própria")

    # O servidor diz quanto tempo falta (Retry-After): a mensagem informa.
    servidor.quando("POST", "/auth/login/", Resposta(429, {"detail": "x"}, headers={"Retry-After": "1800"}))
    try:
        cliente.login("a@b.com", "x")
    except APIError as err:
        ok("cerca de 30 minutos" in err.message, "tempo de espera informado pelo servidor aparece na mensagem")
    servidor.quando("POST", "/auth/login/", Resposta(429, {"detail": "x"}, headers={"Retry-After": "40"}))
    try:
        cliente.login("a@b.com", "x")
    except APIError as err:
        ok("cerca de 40 segundos" in err.message, "espera curta vem em segundos")

    servidor.quando("GET", "/auth/me/", Resposta(502, None, "<html>bad gateway</html>"))
    cliente.set_tokens("a", "r")
    try:
        cliente.me()
    except APIError as err:
        ok(
            err.status_code == 502 and not erro_autenticacao_definitivo(err) and not err.is_network,
            "erro do servidor não encerra a sessão nem vira offline",
        )


def test_renova_no_401_e_entrega_os_tokens_novos():
    cliente, servidor = novo()
    guardados = []
    cliente.ao_renovar = lambda access, refresh: guardados.append((access, refresh))
    cliente.set_tokens("velho", "refresh-1")
    servidor.quando(
        "GET", "/auth/me/", Resposta(401, {"detail": "token_not_valid"}), Resposta(200, {"email": "x@y.com"})
    )
    servidor.quando("POST", "/auth/refresh/", Resposta(200, {"access": "novo", "refresh": "refresh-2"}))

    dados = cliente.me()
    ok(dados["email"] == "x@y.com", "pedido repetido depois de renovar")
    chamadas = servidor.chamadas
    ok(
        [c["caminho"] for c in chamadas] == ["/auth/me/", "/auth/refresh/", "/auth/me/"],
        "ordem: pedido, renovação, novo pedido",
    )
    ok(
        chamadas[0]["headers"]["Authorization"] == "Bearer velho"
        and chamadas[2]["headers"]["Authorization"] == "Bearer novo",
        "o novo pedido já usa o access novo",
    )
    ok(chamadas[1]["json"] == {"refresh": "refresh-1"}, "renovação manda o refresh atual")
    ok(guardados == [("novo", "refresh-2")], "o par novo é entregue para ser gravado (o refresh antigo deixa de valer)")
    ok(cliente.get_tokens() == ("novo", "refresh-2"), "cliente passa a usar os tokens novos")


def test_falta_de_rede_na_renovacao_nao_encerra_a_sessao():
    cliente, servidor = novo()
    cliente.set_tokens("expirado", "refresh-1")
    servidor.quando("GET", "/auth/me/", Resposta(401, {"detail": "token_not_valid"}))
    servidor.quando("POST", "/auth/refresh/", requests.exceptions.ConnectionError("sem sinal"))

    try:
        cliente.me()
    except APIError as err:
        ok(
            err.is_network and not erro_autenticacao_definitivo(err),
            "refresh sem rede é falha de conexão, não fim de sessão",
        )
    else:
        raise AssertionError("deveria ter falhado")


def test_refresh_recusado_encerra_a_sessao():
    cliente, servidor = novo()
    cliente.set_tokens("expirado", "refresh-antigo")
    servidor.quando("GET", "/sync/pull/", Resposta(401, {"detail": "token_not_valid"}))
    servidor.quando("POST", "/auth/refresh/", Resposta(401, {"detail": "Token is invalid"}))

    try:
        cliente.pull(0)
    except APIError as err:
        ok(erro_autenticacao_definitivo(err), "refresh recusado é sessão encerrada")
    else:
        raise AssertionError("deveria ter falhado")


def test_renovacao_concorrente_faz_uma_so_requisicao():
    cliente, servidor = novo()
    servidor.quando("POST", "/auth/refresh/", Resposta(200, {"access": "n", "refresh": "r"}))
    ok(cliente.refresh_access_token() == RECUSADO, "sem refresh token não há o que renovar")

    cliente.set_tokens("a1", "r1")
    cliente.set_tokens("a2", "r2")  # outra thread já renovou enquanto isso
    ok(cliente.refresh_access_token(usado="a1") == RENOVOU, "aproveita a renovação da outra thread")
    ok(not servidor.chamadas, "nenhuma requisição a mais")

    servidor.quando("POST", "/auth/refresh/", Resposta(200, {"access": "a3", "refresh": "r3"}))
    ok(
        cliente.refresh_access_token(usado="a2") == RENOVOU and len(servidor.chamadas) == 1,
        "com o token ainda igual, renova de verdade",
    )

    cliente2, servidor2 = novo()
    cliente2.set_tokens("a", "r")
    servidor2.quando("POST", "/auth/refresh/", Resposta(503, {"detail": "indisponível"}))
    ok(cliente2.refresh_access_token() == SEM_REDE, "servidor instável não conta como recusa")


def test_sem_rede_e_limite_de_tentativas():
    cliente, servidor = novo()
    servidor.quando(
        "POST",
        "/auth/forgot-password/",
        requests.exceptions.ConnectionError("sem sinal"),
        requests.exceptions.Timeout("demorou"),
    )
    for esperado in ("Sem contato", "demorou"):
        try:
            cliente.forgot_password("x@y.com")
        except APIError as err:
            ok(err.is_network and esperado in err.message, f"falha de rede: {esperado}")
        else:
            raise AssertionError("deveria ter falhado")


def test_sair_sem_rede_nao_bloqueia_o_logout_local():
    cliente, servidor = novo()
    cliente.set_tokens("a", "refresh-1")
    servidor.quando("POST", "/auth/logout/", requests.exceptions.ConnectionError("sem sinal"))
    ok(cliente.logout() == {}, "logout sem rede devolve vazio (o aparelho sai assim mesmo")

    cliente2, servidor2 = novo()
    cliente2.set_tokens("a", "refresh-1")
    servidor2.quando("POST", "/auth/logout/", Resposta(200, {}))
    cliente2.logout()
    ok(servidor2.chamadas[0]["json"] == {"refresh": "refresh-1"}, "logout manda o refresh a invalidar")


def test_dados_da_conta_e_sync():
    cliente, servidor = novo()
    cliente.set_tokens("a", "r")
    servidor.quando("POST", "/auth/verify-email/", Resposta(200, {"email_verified": True}))
    servidor.quando("POST", "/auth/resend-code/", Resposta(200, {}))
    servidor.quando("POST", "/auth/reset-password/", Resposta(200, {}))
    servidor.quando("POST", "/auth/change-password/", Resposta(200, {}))
    servidor.quando("DELETE", "/auth/account/", Resposta(204))
    servidor.quando("POST", "/sync/push/", Resposta(200, {"applied": ["x"], "stale": [], "invalid": []}))
    servidor.quando("GET", "/sync/pull/", Resposta(200, {"records": [], "next_seq": 7, "has_more": False}))

    ok(cliente.verify_email("123456") == {"email_verified": True}, "verificação de e-mail")
    ok(servidor.chamadas[-1]["json"] == {"code": "123456"}, "código enviado como texto")
    cliente.resend_code()
    cliente.reset_password("x@y.com", "123456", "Nova-Senha-1")
    ok(
        servidor.chamadas[-1]["json"] == {"email": "x@y.com", "code": "123456", "new_password": "Nova-Senha-1"},
        "corpo da redefinição",
    )
    cliente.change_password("Atual-123", "Nova-Senha-1")
    ok(servidor.chamadas[-1]["json"]["refresh"] == "r", "troca de senha conserva a sessão deste aparelho")
    cliente.delete_account("Atual-123")
    ok(
        servidor.chamadas[-1]["metodo"] == "DELETE" and servidor.chamadas[-1]["json"] == {"password": "Atual-123"},
        "exclusão da conta pede a senha",
    )
    cliente.push([{"entity": "bird", "id": "x"}])
    resposta = cliente.pull(3)
    ok(resposta["next_seq"] == 7, "pull devolve o próximo ponto")
    ok(servidor.chamadas[-1]["params"] == {"since": 3, "limit": 500}, "pull manda o cursor e o limite")


def test_verificacao_de_conectividade():
    cliente, servidor = novo()
    servidor.quando(
        "GET",
        "/health/",
        Resposta(200, {"status": "ok"}),
        Resposta(302, None, "<html>portal</html>"),
        requests.exceptions.ConnectionError("sem sinal"),
    )
    ok(cliente.check_online() is True, "servidor de pé = online")
    ok(cliente.check_online() is False, "portal de wi-fi cativo não engana")
    ok(cliente.check_online() is False, "sem resposta = offline")
    ok(api.base_url.endswith("/api/v1"), "cliente único aponta para a API")


def main():
    return _suitec.main(globals())


if __name__ == "__main__":
    sys.exit(main())
