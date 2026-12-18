# ============================================================
# tests/_servidor_falso.py — o servidor, de mentira, no lugar da rede
# ------------------------------------------------------------
# Ocupa o lugar do `requests` no cliente de API do app: cada pedido
# HTTP que o app faria chega aqui e volta uma resposta com o contrato
# do servidor real (ServerAPPFLY): rotas de conta, códigos de e-mail,
# tokens com rotação, limites de uso, sincronização com seq e relógio
# do servidor. Também simula o que não se controla: servidor fora do
# ar, instável, token vencido, erro ligado ao campo e o que "outro
# aparelho" salvou.
# ============================================================
import json
import re
import secrets
import threading
import time
from datetime import UTC, datetime, timedelta

import requests

SENHA = "Senha-Segura-123"
LIMITE = "Muitas tentativas. Aguarde alguns minutos e tente novamente."
LOGIN_RECUSADO = "E-mail ou senha incorretos."
CODIGO_INVALIDO = "Código inválido ou expirado."
EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
COMUNS = ("12345678", "senha123", "password", "123456789", "qwertyuiop")


class Resposta:
    def __init__(self, status, corpo=None, cabecalhos=None):
        self.status_code = status
        self._corpo = corpo
        self.headers = dict(cabecalhos or {})
        self.encoding = "utf-8"

    @property
    def text(self):
        return json.dumps(self._corpo, ensure_ascii=False) if self._corpo is not None else ""

    def json(self):
        if self._corpo is None:
            raise ValueError("sem JSON")
        return self._corpo


class ServidorFalso:
    def __init__(self):
        self._lock = threading.RLock()
        self.contas = {}  # e-mail → {id, name, email, senha, email_verified}
        self._proximo_id = 1
        self.access = {}  # token → [e-mail, expira_em]
        self.refresh = {}  # token → e-mail
        self.codigos = {}  # (e-mail, fim) → código
        self.plantel = {}  # e-mail → {"registros": {(entity, id): registro}, "log": [], "seq": n}
        self.chamadas = []  # (método, caminho, corpo) de cada pedido do app
        self.idiomas_vistos = []  # o valor de Accept-Language em cada pedido
        self.fora_do_ar = False  # sem sinal / servidor sem responder
        self.indisponivel = False  # responde 500
        self.vida_access = 3600.0
        self.recusar = set()  # ids de registro que o servidor recusa (campo inválido)
        self._janelas = {}  # limite de uso: chave → (abertura, contagem)

    # ----------------------------------------------------------
    # O lugar de requests.Session.request
    # ----------------------------------------------------------
    def instalar(self):
        # Função comum (não método já ligado): o Python liga a sessão do
        # `requests` como primeiro argumento, como no método verdadeiro.
        servidor = self

        def request(sessao, metodo, url, **kwargs):
            return servidor.atender(sessao, metodo, url, **kwargs)

        requests.sessions.Session.request = request

    def atender(self, sessao, metodo, url, timeout=None, **kwargs):
        caminho = url.split("/api/v1", 1)[1].split("?", 1)[0]
        corpo = kwargs.get("json")
        cabecalhos = dict(kwargs.get("headers") or {})
        with self._lock:
            self.chamadas.append((metodo.upper(), caminho, corpo))
            self.idiomas_vistos.append(cabecalhos.get("Accept-Language"))
        if self.fora_do_ar:
            raise requests.exceptions.ConnectionError("Sem contato com o servidor.")
        with self._lock:
            if self.indisponivel:
                return Resposta(500, {"detail": "Erro interno."})
            rota = self._ROTAS.get((metodo.upper(), caminho))
            if rota is None:
                return Resposta(404, {"detail": f"Rota não encontrada: {caminho}"})
            return rota(self, cabecalhos.get("Authorization", ""), corpo or {}, kwargs.get("params") or {})

    # ----------------------------------------------------------
    # Peças internas
    # ----------------------------------------------------------
    @property
    def hora(self):
        return datetime.now(UTC)

    def _agora(self):
        return {"server_time": self.hora.isoformat()}

    def _sem_autenticacao(self):
        return Resposta(401, {"detail": "As credenciais de autenticação não foram fornecidas."})

    def _limite(self, chave, maximo, segundos):
        """Janela fixa como a do servidor: devolve a espera quando estoura."""
        agora = time.time()
        abertura, contagem = self._janelas.get(chave, (agora, 0))
        if agora >= abertura + segundos:
            abertura, contagem = agora, 0
        contagem += 1
        self._janelas[chave] = (abertura, contagem)
        if contagem > maximo:
            return max(1, int(abertura + segundos - agora) + 1)
        return None

    @staticmethod
    def _estourou(espera):
        return Resposta(429, {"detail": LIMITE}, {"Retry-After": str(espera)})

    def _conta_do(self, autorizacao):
        """A conta do token no pedido (None se falta, venceu ou foi revogado)."""
        token = str(autorizacao or "").replace("Bearer ", "").strip()
        with self._lock:
            dado = self.access.get(token)
            if not dado or time.time() > dado[1]:
                return None
            return self.contas.get(dado[0])

    def _tokens(self, email):
        access, refresh = secrets.token_hex(16), secrets.token_hex(24)
        with self._lock:
            self.access[access] = [email, time.time() + self.vida_access]
            self.refresh[refresh] = email
        return {"access": access, "refresh": refresh, **self._agora()}

    @staticmethod
    def _publica(conta):
        return {
            "id": conta["id"],
            "name": conta["name"],
            "email": conta["email"],
            "email_verified": conta["email_verified"],
        }

    def _novo_codigo(self, email, fim):
        codigo = f"{secrets.randbelow(1000000):06d}"
        with self._lock:
            self.codigos[(email, fim)] = codigo
        return codigo

    def _codigo_certo(self, email, codigo, fim):
        with self._lock:
            return bool(codigo) and self.codigos.get((email, fim)) == str(codigo).strip()

    @staticmethod
    def _erro_senha(senha):
        if len(str(senha or "")) < 8:
            return "A senha precisa ter pelo menos 8 caracteres."
        if str(senha or "").lower() in COMUNS:
            return "Esta senha é muito comum."
        return ""

    # ----------------------------------------------------------
    # Contas
    # ----------------------------------------------------------
    def _register(self, auth, corpo, params):
        nome = str(corpo.get("name") or "").strip()
        email = str(corpo.get("email") or "").strip().lower()
        senha = corpo.get("password") or ""
        erros = {}
        if not EMAIL.match(email):
            erros["email"] = "Informe um endereço de e-mail válido."
        if not nome:
            erros["name"] = "Este campo é obrigatório."
        problema = self._erro_senha(senha)
        if problema:
            erros["password"] = problema
        with self._lock:
            if not corpo.get("accepted_terms"):
                erros["accepted_terms"] = "É preciso aceitar os Termos de Uso e a Política de Privacidade."
            if email in self.contas:
                erros["email"] = "Já existe uma conta com este e-mail."
            espera = self._limite("cadastro", 20, 3600)
            if espera:
                return self._estourou(espera)
            if erros:
                return Resposta(400, erros)
            conta = {"id": self._proximo_id, "name": nome, "email": email, "senha": senha, "email_verified": False}
            self._proximo_id += 1
            self.contas[email] = conta
            self.plantel.setdefault(email, {"registros": {}, "log": [], "seq": 0})
            self._novo_codigo(email, "verificacao")
        return Resposta(201, {**self._tokens(email), "user": self._publica(conta)})

    def _login(self, auth, corpo, params):
        email = str(corpo.get("email") or "").strip().lower()
        senha = corpo.get("password") or ""
        with self._lock:
            espera = self._limite(f"login:{email}", 10, 60)
            if espera:
                return self._estourou(espera)
            conta = self.contas.get(email)
            if conta is None or conta["senha"] != senha:
                return Resposta(401, {"detail": LOGIN_RECUSADO})
        return Resposta(200, {**self._tokens(email), "user": self._publica(conta)})

    def _refresh(self, auth, corpo, params):
        token = str(corpo.get("refresh") or "")
        with self._lock:
            email = self.refresh.pop(token, None)
            conta = self.contas.get(email) if email else None
            if conta is None:
                # Como o servidor real: token desconhecido, já usado ou de conta apagada.
                return Resposta(401, {"detail": "Refresh token inválido ou expirado."})
        return Resposta(200, self._tokens(email))

    def _logout(self, auth, corpo, params):
        with self._lock:
            self.refresh.pop(str(corpo.get("refresh") or ""), None)
        return Resposta(200, {})

    def _me(self, auth, corpo, params):
        conta = self._conta_do(auth)
        if conta is None:
            return self._sem_autenticacao()
        return Resposta(200, {**self._publica(conta), **self._agora()})

    def _verify_email(self, auth, corpo, params):
        conta = self._conta_do(auth)
        if conta is None:
            return self._sem_autenticacao()
        with self._lock:
            espera = self._limite(f"verificar:{conta['email']}", 10, 60)
            if espera:
                return self._estourou(espera)
            if not self._codigo_certo(conta["email"], corpo.get("code"), "verificacao"):
                return Resposta(400, {"code": CODIGO_INVALIDO})
            self.codigos.pop((conta["email"], "verificacao"), None)
            conta["email_verified"] = True
        return Resposta(200, {"email_verified": True})

    def _resend_code(self, auth, corpo, params):
        conta = self._conta_do(auth)
        if conta is None:
            return self._sem_autenticacao()
        with self._lock:
            espera = self._limite(f"reenviar:{conta['email']}", 1, 60)
            if espera:
                return self._estourou(espera)
            self._novo_codigo(conta["email"], "verificacao")
        return Resposta(200, {})

    def _forgot_password(self, auth, corpo, params):
        # Mesma resposta com ou sem conta com este e-mail.
        email = str(corpo.get("email") or "").strip().lower()
        with self._lock:
            espera = self._limite("recuperar", 10, 3600)
            if espera:
                return self._estourou(espera)
            if email in self.contas:
                self._novo_codigo(email, "recuperacao")
        return Resposta(200, {})

    def _reset_password(self, auth, corpo, params):
        email = str(corpo.get("email") or "").strip().lower()
        senha = corpo.get("new_password") or ""
        problema = self._erro_senha(senha)
        if problema:
            return Resposta(400, {"new_password": problema})
        with self._lock:
            conta = self.contas.get(email)
            if conta is None or not self._codigo_certo(email, corpo.get("code"), "recuperacao"):
                return Resposta(400, {"code": CODIGO_INVALIDO})
            self.codigos.pop((email, "recuperacao"), None)
            conta["senha"] = senha
            # Os outros aparelhos são desconectados (como no servidor real).
            self.refresh = {t: e for t, e in self.refresh.items() if e != email}
            self.access = {t: d for t, d in self.access.items() if d[0] != email}
        return Resposta(200, {})

    def _change_password(self, auth, corpo, params):
        conta = self._conta_do(auth)
        if conta is None:
            return self._sem_autenticacao()
        problema = self._erro_senha(corpo.get("new_password"))
        if problema:
            return Resposta(400, {"new_password": problema})
        with self._lock:
            espera = self._limite(f"trocar:{conta['email']}", 10, 60)
            if espera:
                return self._estourou(espera)
            if conta["senha"] != (corpo.get("old_password") or ""):
                return Resposta(400, {"old_password": "Senha atual incorreta."})
            conta["senha"] = corpo.get("new_password") or ""
            manter = str(corpo.get("refresh") or "")
            # As outras sessões são encerradas; a deste aparelho continua.
            self.refresh = {t: e for t, e in self.refresh.items() if e != conta["email"] or t == manter}
            self.access = {t: d for t, d in self.access.items() if d[0] != conta["email"]}
        return Resposta(200, {})

    def _delete_account(self, auth, corpo, params):
        conta = self._conta_do(auth)
        if conta is None:
            return self._sem_autenticacao()
        with self._lock:
            espera = self._limite(f"excluir:{conta['email']}", 5, 60)
            if espera:
                return self._estourou(espera)
            if conta["senha"] != (corpo.get("password") or ""):
                return Resposta(400, {"password": "Senha incorreta."})
            email = conta["email"]
            del self.contas[email]
            self.refresh = {t: e for t, e in self.refresh.items() if e != email}
            self.access = {t: d for t, d in self.access.items() if d[0] != email}
            self.plantel.pop(email, None)
            self.codigos = {k: v for k, v in self.codigos.items() if k[0] != email}
        return Resposta(204)

    # ----------------------------------------------------------
    # Sincronização (a mesma regra do servidor real: prevalece o
    # updated_at mais recente, cada mudança recebe um seq)
    # ----------------------------------------------------------
    def _dados_de(self, email):
        return self.plantel.setdefault(email, {"registros": {}, "log": [], "seq": 0})

    def aplicar(self, email, registro):
        """Aplica um registro como o servidor aplicaria. Devolve
        "aplicado", "stale" ou "invalid"."""
        dados = self._dados_de(email)
        try:
            carimbo = datetime.fromisoformat(registro["updated_at"])
            if carimbo.tzinfo is None:
                carimbo = carimbo.replace(tzinfo=UTC)
        except (KeyError, ValueError, TypeError):
            return "invalid"
        if carimbo > self.hora + timedelta(minutes=5):
            return "invalid"
        chave = (registro["entity"], registro["id"])
        atual = dados["registros"].get(chave)
        if atual is not None and atual["updated_at"] > registro["updated_at"]:
            return "stale"
        dados["seq"] += 1
        novo = {k: v for k, v in registro.items() if k != "seq"}
        dados["registros"][chave] = novo
        dados["log"].append((dados["seq"], dict(novo, seq=dados["seq"])))
        return "aplicado"

    def _push(self, auth, corpo, params):
        conta = self._conta_do(auth)
        if conta is None:
            return self._sem_autenticacao()
        email = conta["email"]
        aplicados, stale, invalid = [], [], []
        with self._lock:
            for registro in corpo.get("records") or []:
                # Como no servidor real: marca de exclusão não é conferida por campo.
                if registro.get("id") in self.recusar and not registro.get("deleted"):
                    invalid.append({"id": registro.get("id"), "reason": "invalid_field"})
                    continue
                resultado = self.aplicar(email, registro)
                if resultado == "invalid":
                    invalid.append({"id": registro.get("id"), "reason": "invalid_updated_at"})
                elif resultado == "stale":
                    stale.append(dict(self._dados_de(email)["registros"][(registro["entity"], registro["id"])]))
                else:
                    aplicados.append(registro["id"])
        return Resposta(
            200,
            {
                "applied": aplicados,
                "stale": stale,
                "invalid": invalid,
                "next_seq": self._dados_de(email)["seq"],
                **self._agora(),
            },
        )

    def _pull(self, auth, corpo, params):
        conta = self._conta_do(auth)
        if conta is None:
            return self._sem_autenticacao()
        with self._lock:
            dados = self._dados_de(conta["email"])
            desde = int(params.get("since") or 0)
            limite = int(params.get("limit") or 500)
            pagina = [dict(registro) for seq, registro in dados["log"] if seq > desde][:limite]
            fim = pagina[-1]["seq"] if pagina else desde
            return Resposta(200, {"records": pagina, "next_seq": fim, "has_more": dados["seq"] > fim, **self._agora()})

    @staticmethod
    def _health(auth, corpo, params):
        return Resposta(200, {"status": "ok"})

    _ROTAS = {
        ("POST", "/auth/register/"): _register,
        ("POST", "/auth/login/"): _login,
        ("POST", "/auth/refresh/"): _refresh,
        ("POST", "/auth/logout/"): _logout,
        ("GET", "/auth/me/"): _me,
        ("POST", "/auth/verify-email/"): _verify_email,
        ("POST", "/auth/resend-code/"): _resend_code,
        ("POST", "/auth/forgot-password/"): _forgot_password,
        ("POST", "/auth/reset-password/"): _reset_password,
        ("POST", "/auth/change-password/"): _change_password,
        ("DELETE", "/auth/account/"): _delete_account,
        ("POST", "/sync/push/"): _push,
        ("GET", "/sync/pull/"): _pull,
        ("GET", "/health/"): _health,
    }

    # ----------------------------------------------------------
    # O que os testes pedem ao "servidor"
    # ----------------------------------------------------------
    def criar_conta(self, email="criador@teste.com", senha=SENHA, nome="Criador Teste", verificada=True):
        """Uma conta que já existe (criada antes, noutro aparelho)."""
        with self._lock:
            if email not in self.contas:
                self.contas[email] = {
                    "id": self._proximo_id,
                    "name": nome,
                    "email": email,
                    "senha": senha,
                    "email_verified": verificada,
                }
                self._proximo_id += 1
                self.plantel.setdefault(email, {"registros": {}, "log": [], "seq": 0})
            return self.contas[email]

    def codigo_de(self, email, fim="verificacao"):
        with self._lock:
            return self.codigos.get((email, fim), "")

    def registros_de(self, email="criador@teste.com", entity=None):
        """Registros vivos de uma conta no servidor."""
        with self._lock:
            vivos = [
                dict(r)
                for (_e, _i), r in self._dados_de(email)["registros"].items()
                if not r.get("deleted") and (entity is None or r["entity"] == entity)
            ]
        return sorted(vivos, key=lambda r: r.get("anilha") or r.get("gaiola") or "")

    def marcas_de(self, email="criador@teste.com"):
        """Anilhas/gaiolas dos registros que só existem como marca de exclusão."""
        with self._lock:
            return sorted(
                (r.get("anilha") or r.get("gaiola") or "")
                for (_e, _i), r in self._dados_de(email)["registros"].items()
                if r.get("deleted")
            )

    def outra_alteracao(self, email, registro):
        """O que um segundo aparelho salvou e já está no servidor."""
        with self._lock:
            return self.aplicar(email, registro)

    def encerrar_sessoes(self, email):
        """Senha redefinida em outro aparelho / conta encerrada: todos os
        refresh tokens desta conta deixam de valer."""
        with self._lock:
            self.refresh = {t: e for t, e in self.refresh.items() if e != email}

    def vencer_todos_os_access(self):
        """O token de acesso venceu (passou uma hora): o próximo pedido dá 401."""
        with self._lock:
            for dado in self.access.values():
                dado[1] = time.time() - 1

    def sessao_de_outro_aparelho(self, email):
        """Tokens de um segundo aparelho que entrou nesta conta."""
        with self._lock:
            return self._tokens(email)

    def passar_tempo(self, segundos):
        """O relógio anda: fecha as janelas de limite de uso e vence tokens."""
        with self._lock:
            self._janelas = {k: (abertura - segundos, contagem) for k, (abertura, contagem) in self._janelas.items()}
            for dado in self.access.values():
                dado[1] -= segundos

    def chamadas_de(self, metodo, caminho):
        with self._lock:
            return [corpo for m, c, corpo in self.chamadas if m == metodo and c == caminho]

    def limpar_chamadas(self):
        with self._lock:
            self.chamadas.clear()
