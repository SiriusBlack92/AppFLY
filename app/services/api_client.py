# ============================================================
# services/api_client.py — Cliente HTTP com JWT automático
# ============================================================
# Mesma infraestrutura do app modelo: erros traduzidos (APIError),
# renovação do token no 401 e checagem leve de conectividade.
# Aqui ficam também as chamadas de conta e de sincronização — as únicas
# rotas que o app conhece (ver ServerAPPFLY/README.md).
import threading

import requests
from config import API_BASE_URL, APP_VERSION

from services.i18n import Rotulos, idioma_ativo, t

# Resultado da tentativa de renovar o access token.
RENOVOU = "renovou"
SEM_REDE = "sem_rede"  # sem contato: NÃO é falha de sessão
RECUSADO = "recusado"  # o servidor recusou: a sessão terminou

# Como cada campo aparece na mensagem de erro ("Senha: use pelo menos 8 caracteres").
_ROTULOS = Rotulos(
    {
        "name": "Nome",
        "email": "E-mail",
        "password": "Senha",
        "old_password": "Senha atual",
        "new_password": "Nova senha",
        "code": "Código",
        "refresh": "Sessão",
        "records": "Registros",
    }
)


class APIError(Exception):
    def __init__(self, message: str, status_code: int = 0, is_network: bool = False, campos: dict = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        # True quando o motivo foi falta de conexão (não é erro de login
        # nem de permissão — o app pode seguir em modo offline).
        self.is_network = is_network
        # Erros de validação por campo, para marcar o formulário:
        # {"email": "Já existe uma conta com este e-mail."}
        self.campos = campos or {}


def erro_autenticacao_definitivo(err) -> bool:
    """True apenas quando o SERVIDOR respondeu (com internet) que a
    sessão é inválida (401/403). Falha de rede e instabilidade (5xx)
    NÃO deslogam — o criador pode estar no canaril sem conexão."""
    return isinstance(err, APIError) and not err.is_network and err.status_code in (401, 403)


def _mensagem_de_erro(payload) -> tuple[str, dict]:
    """Texto para o criador + erros por campo, a partir do corpo do erro.

    O servidor responde com {"detail": "..."} ou com a lista de problemas de
    cada campo ({"password": ["..."], ...})."""
    if not isinstance(payload, dict):
        return t("Não foi possível concluir. Tente novamente."), {}
    detail = payload.get("detail")
    if isinstance(detail, str) and detail.strip():
        return detail.strip(), {}
    if isinstance(detail, (list, tuple)) and detail:
        return " ".join(str(item) for item in detail), {}
    campos = {}
    for chave, valor in payload.items():
        if isinstance(valor, (list, tuple)):
            textos = [item for item in valor if isinstance(item, str)] or [str(valor)]
        elif isinstance(valor, str):
            textos = [valor]
        else:
            continue
        campos[str(chave)] = textos[0]
    if not campos:
        return t("Não foi possível concluir. Tente novamente."), {}
    partes = [
        texto if chave in ("non_field_errors", "detail") else f"{_ROTULOS.get(chave, chave)}: {texto}"
        for chave, texto in campos.items()
    ]
    return "; ".join(partes), campos


def _mensagem_de_limite(resp) -> str:
    """429: o servidor informa em Retry-After quanto tempo falta. Dizer o
    tempo real evita o criador tentar de novo sem parar (a espera pode ser
    de até uma hora)."""
    try:
        espera = int((getattr(resp, "headers", None) or {}).get("Retry-After") or 0)
    except (TypeError, ValueError):
        espera = 0
    if espera >= 120:
        minutos = max(1, round(espera / 60))
        return t(
            "Muitas tentativas. Aguarde cerca de {minutos} {a0} e tente novamente.",
            minutos=minutos,
            a0=t("minuto") if minutos == 1 else t("minutos"),
        )
    if espera >= 5:
        return t(
            "Muitas tentativas. Aguarde cerca de {espera} {a0} e tente novamente.",
            espera=espera,
            a0=t("segundo") if espera == 1 else t("segundos"),
        )
    return t("Muitas tentativas. Aguarde alguns minutos e tente novamente.")


class APIClient:
    def __init__(self):
        self.base_url = API_BASE_URL
        self._access_token: str | None = None
        self._refresh_token: str | None = None
        self._lock = threading.RLock()
        # Chamado com (access, refresh) toda vez que os tokens mudarem.
        # O refresh troca a cada uso: quem não guardar o novo perde a sessão.
        self.ao_renovar = None
        self._session = requests.Session()
        self._session.headers.update(
            {
                "Content-Type": "application/json",
                "Accept": "application/json",
                "User-Agent": f"AppFLY/{APP_VERSION}",
            }
        )

    def set_tokens(self, access: str, refresh: str):
        with self._lock:
            self._access_token = access or None
            self._refresh_token = refresh or None
            if self._access_token:
                self._session.headers["Authorization"] = f"Bearer {access}"
            else:
                self._session.headers.pop("Authorization", None)

    def clear_tokens(self):
        self.set_tokens(None, None)

    def has_token(self) -> bool:
        return bool(self._access_token)

    def get_tokens(self):
        """(access, refresh) atuais."""
        return self._access_token, self._refresh_token

    # ----------------------------------------------------------
    # Transporte
    # ----------------------------------------------------------

    def refresh_access_token(self, usado=None) -> str:
        """Renova o access token. `usado` é o token que recebeu o 401: se
        outra thread já renovou enquanto isso, reaproveita a renovação."""
        with self._lock:
            if usado is not None and self._access_token != usado and self._access_token:
                return RENOVOU
            if not self._refresh_token:
                return RECUSADO
            try:
                resp = self._session.post(
                    f"{self.base_url}/auth/refresh/",
                    json={"refresh": self._refresh_token},
                    headers={"Authorization": "", "Accept-Language": idioma_ativo()},
                    timeout=10,
                )
            except requests.RequestException:
                return SEM_REDE
            if resp.status_code != 200:
                return RECUSADO if resp.status_code in (401, 403) else SEM_REDE
            data = {}
            try:
                data = resp.json()
            except ValueError:
                pass
            novo = data.get("access")
            if not novo:
                return RECUSADO
            # O servidor troca o refresh a cada uso e invalida o anterior.
            self.set_tokens(novo, data.get("refresh") or self._refresh_token)
            if self.ao_renovar:
                try:
                    self.ao_renovar(self._access_token, self._refresh_token)
                except Exception as err:
                    # Sem gravar o par novo, a sessão morre quando o access
                    # vencer: o suporte precisa ver esse erro.
                    from services import diagnostico

                    diagnostico.erro(err, "guardar os tokens renovados")
                    print(f"[API] ao_renovar: {type(err).__name__}: {err}", flush=True)
            return RENOVOU

    def _request(self, method: str, endpoint: str, public: bool = False, **kwargs) -> dict:
        url = f"{self.base_url}{endpoint}"
        cabecalhos = dict(kwargs.pop("headers", {}) or {})
        # O idioma do app: as mensagens de erro do servidor vêm nele.
        cabecalhos.setdefault("Accept-Language", idioma_ativo())
        if public:
            cabecalhos["Authorization"] = ""
        try:
            with self._lock:
                if not public:
                    cabecalhos.setdefault("Authorization", f"Bearer {self._access_token}" if self._access_token else "")
                usado = self._access_token
            resp = self._session.request(method, url, timeout=20, headers=cabecalhos, **kwargs)

            if resp.status_code == 401 and not public and self._refresh_token:
                resultado = self.refresh_access_token(usado)
                if resultado == SEM_REDE:
                    raise APIError(
                        t(
                            "Sem contato com o servidor. Verifique sua conexão; seus dados continuam salvos neste "
                            "aparelho.",
                        ),
                        is_network=True,
                    )
                if resultado == RENOVOU:
                    with self._lock:
                        token_novo = self._access_token
                    cabecalhos["Authorization"] = f"Bearer {token_novo}"
                    resp = self._session.request(method, url, timeout=20, headers=cabecalhos, **kwargs)

            if resp.status_code >= 400:
                try:
                    corpo = resp.json()
                except ValueError:
                    corpo = None
                if resp.status_code == 429:
                    mensagem, campos = _mensagem_de_limite(resp), {}
                else:
                    mensagem, campos = _mensagem_de_erro(corpo)
                raise APIError(mensagem, resp.status_code, campos=campos)

            if resp.status_code == 204:
                return {}
            return resp.json()

        except APIError:
            raise
        except requests.exceptions.ConnectionError as exc:
            raise APIError(
                t("Sem contato com o servidor. Verifique sua conexão; seus dados continuam salvos neste aparelho."),
                is_network=True,
            ) from exc
        except requests.exceptions.Timeout as exc:
            raise APIError(
                t(
                    "O servidor demorou para responder. Tente novamente em instantes.",
                ),
                is_network=True,
            ) from exc
        except Exception as e:
            raise APIError(t("Erro inesperado: {a0}", a0=str(e))) from e

    # ----------------------------------------------------------
    # Conta
    # ----------------------------------------------------------

    def register(self, nome: str, email: str, senha: str) -> dict:
        return self._request(
            "POST",
            "/auth/register/",
            public=True,
            json={"name": nome, "email": email, "password": senha, "accepted_terms": True},
        )

    def login(self, email: str, senha: str) -> dict:
        return self._request("POST", "/auth/login/", public=True, json={"email": email, "password": senha})

    def me(self) -> dict:
        return self._request("GET", "/auth/me/")

    def verify_email(self, codigo: str) -> dict:
        return self._request("POST", "/auth/verify-email/", json={"code": codigo})

    def resend_code(self) -> dict:
        return self._request("POST", "/auth/resend-code/", json={})

    def forgot_password(self, email: str) -> dict:
        return self._request("POST", "/auth/forgot-password/", public=True, json={"email": email})

    def reset_password(self, email: str, codigo: str, nova_senha: str) -> dict:
        return self._request(
            "POST",
            "/auth/reset-password/",
            public=True,
            json={"email": email, "code": codigo, "new_password": nova_senha},
        )

    def change_password(self, senha_atual: str, nova_senha: str) -> dict:
        """Troca a senha e invalida as outras sessões; a deste aparelho continua."""
        with self._lock:
            refresh = self._refresh_token
        return self._request(
            "POST",
            "/auth/change-password/",
            json={"old_password": senha_atual, "new_password": nova_senha, "refresh": refresh},
        )

    def logout(self) -> dict:
        with self._lock:
            refresh = self._refresh_token
        if not refresh:
            return {}
        try:
            return self._request("POST", "/auth/logout/", json={"refresh": refresh})
        except APIError:
            # Sem contato ou token já inválido: sair do aparelho não depende
            # do servidor. A sessão expira sozinha lá.
            return {}

    def delete_account(self, senha: str) -> dict:
        return self._request("DELETE", "/auth/account/", json={"password": senha})

    # ----------------------------------------------------------
    # Sincronização
    # ----------------------------------------------------------

    def push(self, registros: list) -> dict:
        return self._request("POST", "/sync/push/", json={"records": registros})

    def pull(self, since: int, limite: int = 500) -> dict:
        return self._request("GET", "/sync/pull/", params={"since": since, "limit": limite})

    # ----------------------------------------------------------
    # Conectividade
    # ----------------------------------------------------------

    def check_online(self) -> bool:
        """Online = o servidor respondeu à verificação de saúde. Portal de
        wi-fi cativo (responde qualquer coisa) e falta de sinal contam como
        offline; não passa por _request para nunca tentar renovar token."""
        try:
            resp = self._session.get(
                f"{self.base_url}/health/", timeout=6, headers={"Authorization": ""}, allow_redirects=False
            )
            return resp.status_code == 200
        except requests.RequestException:
            return False


api = APIClient()
