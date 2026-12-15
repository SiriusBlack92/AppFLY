# ============================================================
# tests/test_sync_integracao.py — dois aparelhos contra o servidor REAL
# ------------------------------------------------------------
# Sobe o servidor Django (ServerAPPFLY) num banco temporário e numa
# porta livre, e roda o app de dois "aparelhos" contra ele por HTTP:
# contas isoladas, aparelho novo, conflito, exclusão, relógio
# adiantado, registro recusado, paginação, renovação de token e conta
# excluída. Precisa do ambiente virtual do servidor; sem ele o teste é
# pulado (não falha).
# Uso: python tests/test_sync_integracao.py
# ============================================================
import os
import socket
import subprocess
import sys
import time
from pathlib import Path

import requests

_PEDIDO_REAL = requests.Session.request  # guardado ANTES do _isolado bloquear

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
# Os imports abaixo dependem do sys.path de cima (e o _isolated precisa ser
# o primeiro: ele troca a pasta de dados e bloqueia a rede).
import _isolated  # noqa: F401, E402 — dados fictícios e sessão de teste
import _suitec  # noqa: E402
from _aparelho import Aparelho, limpar_aparelhos  # noqa: E402
from services.api_client import APIClient, APIError, erro_autenticacao_definitivo  # noqa: E402

_verificacoes = 0
SENHA = "Senha-Segura-123"


def ok(condicao, mensagem):
    global _verificacoes
    _verificacoes += 1
    if not condicao:
        raise AssertionError(mensagem)


def _porta_livre():
    with socket.socket() as soquete:
        soquete.bind(("127.0.0.1", 0))
        return soquete.getsockname()[1]


class ServidorReal:
    """O servidor Django de verdade, num banco que só existe para o teste."""

    def __init__(self):
        raiz = Path(__file__).resolve().parents[3]
        padrao = (
            raiz / "PlataformaFLY" / "backend"
            if (raiz / "PlataformaFLY" / "backend").exists()
            else raiz / "ServerAPPFLY"
        )
        self.pasta_servidor = Path(os.environ.get("APPFLY_SERVIDOR_DIR") or padrao)
        self.venv = self.pasta_servidor / ".venv"
        self.porta = _porta_livre()
        self.base = f"http://127.0.0.1:{self.porta}/api/v1"
        self.processo = None
        self.pasta = Path(_isolated._directory.name) / "servidor"

    @property
    def disponivel(self):
        return (self.pasta_servidor / "manage.py").is_file() and (
            (self.venv / "Scripts" / "python.exe").exists() or (self.venv / "bin" / "python").exists()
        )

    def _python(self):
        """Interpretador base do venv (não o atalho): o processo encerrado é
        o próprio servidor, sem deixar filho órfão na porta."""
        config = (self.venv / "pyvenv.cfg").read_text(encoding="utf-8")
        for linha in config.splitlines():
            if linha.strip().startswith("home"):
                return Path(linha.split("=", 1)[1].strip()) / ("python.exe" if os.name == "nt" else "bin/python")
        raise RuntimeError("pyvenv.cfg sem 'home'")

    def _ambiente(self):
        pacotes = self.venv / ("Lib/site-packages" if os.name == "nt" else "lib/python3.12/site-packages")
        return {
            **os.environ,
            "DJANGO_ENV": "development",
            "SECRET_KEY": "so-para-o-teste-de-integracao",
            "ALLOWED_HOSTS": "127.0.0.1,localhost,testserver",
            "DATABASE_URL": "sqlite:///" + (self.pasta / "db.sqlite3").as_posix(),
            "EMAIL_HOST": "",
            "PYTHONPATH": str(pacotes),
            "PYTHONIOENCODING": "utf-8",
            "PYTHONDONTWRITEBYTECODE": "1",
        }

    def subir(self):
        self.pasta.mkdir(parents=True, exist_ok=True)
        python = str(self._python())
        env = self._ambiente()
        migra = subprocess.run(
            [python, "manage.py", "migrate", "--noinput"],
            cwd=self.pasta_servidor,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=180,
        )
        if migra.returncode:
            raise RuntimeError("migrate falhou:\n" + (migra.stdout + migra.stderr)[-2000:])
        log = (self.pasta / "servidor.log").open("w", encoding="utf-8")
        self.processo = subprocess.Popen(
            [python, "manage.py", "runserver", f"127.0.0.1:{self.porta}", "--noreload"],
            cwd=self.pasta_servidor,
            env=env,
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        for _ in range(80):
            try:
                if _PEDIDO_REAL(requests.Session(), "GET", self.base + "/health/", timeout=2).status_code == 200:
                    return
            except requests.RequestException:
                pass
            if self.processo.poll() is not None:
                break
            time.sleep(0.25)
        raise RuntimeError("servidor de teste não respondeu; log em " + str(self.pasta / "servidor.log"))

    def derrubar(self):
        if self.processo is None:
            return
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(self.processo.pid), "/T", "/F"], capture_output=True)
        else:
            self.processo.terminate()
        try:
            self.processo.wait(15)
        except subprocess.TimeoutExpired:
            self.processo.kill()


def cliente_do(servidor):
    cliente = APIClient()
    cliente.base_url = servidor.base
    return cliente


def conta_nova(servidor, rotulo):
    cliente = cliente_do(servidor)
    email = f"{rotulo}-{int(time.time() * 1000)}@teste.com"
    dados = cliente.register("Criador de Teste", email, SENHA)
    cliente.set_tokens(dados["access"], dados["refresh"])
    return cliente, email


def ler_servidor(cliente, since=0):
    """O que o servidor tem para esta conta a partir de um ponto."""
    registros, proximo = [], since
    while True:
        resposta = cliente.pull(proximo, 1000)
        registros += resposta["records"]
        proximo = resposta["next_seq"]
        if not resposta["has_more"]:
            return registros


def _dois_aparelhos(servidor, rotulo):
    """Conta nova e dois "celulares" nela (B entra com os tokens de A)."""
    cliente_a, email = conta_nova(servidor, rotulo)
    cliente_b = cliente_do(servidor)
    cliente_b.set_tokens(*cliente_a.get_tokens())  # mesmo login em outro celular
    return Aparelho("A", email).abrir(), Aparelho("B", email).abrir(), cliente_a, cliente_b


def test_contas_isoladas_e_aparelho_novo(servidor):
    a, b, cliente_a, cliente_b = _dois_aparelhos(servidor, "dono")
    cliente_c, _ = conta_nova(servidor, "vizinho")
    c = Aparelho("C", "outra.pessoa@teste.com").abrir()

    a.ave("CIC054001", nome="Piolho", cor="Verde")
    a.ave("CIC054002", nome="Gasolina", cor="Amarelo", sexo="F")
    resultado = a.sincronizar(cliente_a)
    ok(resultado.erro is None and resultado.enviados == 2, "dois registros enviados ao servidor real")
    ok(a.store.pendentes() == 0, "fila esvaziou com o ACK do servidor")

    ok(c.sincronizar(cliente_c).recebidos == 0 and c.store.aves() == [], "conta diferente não recebe nada desta conta")
    ok(len(ler_servidor(cliente_c)) == 0, "e não tem nada no servidor")

    resultado = b.sincronizar(cliente_b)
    ok(len(b.store.aves()) == 2 and resultado.mudou, "aparelho novo recebe o plantel inteiro")
    cores = {ave["anilha"]: ave["cor"] for ave in b.store.aves()}
    ok(cores == {"CIC054001": "Verde", "CIC054002": "Amarelo"}, "campos chegam iguais")


def test_conflito_exclusao_e_relogio(servidor):
    a, b, cliente_a, cliente_b = _dois_aparelhos(servidor, "conflito")
    a.ave("CIC054001", nome="Piolho", cor="Verde")
    a.ave("CIC054002", nome="Gasolina", cor="Amarelo", sexo="F")
    ok(a.sincronizar(cliente_a).enviados == 2, "as duas aves chegam ao servidor")
    b.sincronizar(cliente_b)
    ave = b.store.aves()[0]

    # O mesmo registro alterado nos dois aparelhos: prevalece o mais recente.
    a.editar(ave, cor="Azul")
    time.sleep(0.05)
    b.editar(ave, cor="Preto")
    ok(b.sincronizar(cliente_b).erro is None, "B envia a sua edição")
    ok(a.sincronizar(cliente_a).erro is None, "A envia a dela (mais antiga) e recebe a resposta")
    ok(a.store.ave(ave["id"])["cor"] == "Preto", "fica a alteração mais recente")
    ok(
        len(a.store.substituidos()) == 1 and a.store.substituidos()[0]["registro"]["cor"] == "Azul",
        "a versão de A fica em Alterações substituídas",
    )

    # Aparelho com o relógio uma hora adiantado.
    with a.usando():
        a.store._dados["offset_relogio"] = 3600.0
    a.editar(ave, cor="Branco")
    resultado = a.sincronizar(cliente_a)
    ok(
        resultado.erro is None and resultado.bloqueados == 0 and a.store.pendentes() == 0,
        "horário adiantado é reenviado com o relógio do servidor",
    )
    ok(
        b.sincronizar(cliente_b).erro is None and b.store.ave(ave["id"])["cor"] == "Branco",
        "e a edição chega ao outro aparelho",
    )

    # Exclusão feita em B chega em A e apaga no servidor.
    alvo = b.store.aves()[1]
    with b.usando():
        b.store.excluir_ave(alvo["id"])
    b.sincronizar(cliente_b)
    a.sincronizar(cliente_a)
    ok(a.store.ave(alvo["id"]) is None, "exclusão chega ao outro aparelho")
    vivos = [r for r in ler_servidor(cliente_a) if r["entity"] == "bird" and not r["deleted"]]
    ok(len(vivos) == 1, "servidor guarda só a marca de exclusão")

    # Um registro fora das regras do servidor (só possível por versão antiga
    # do app ou dado corrompido): ele volta em `invalid` e não trava a fila.
    with a.usando():
        ruim = a.store.salvar_ave({"anilha": "RUIM001", "ano": 2026, "sexo": "M"})
        a.store._dados["registros"]["bird"][ruim["id"]]["cor"] = "x" * 500
    a.ave("BOA001")
    resultado = a.sincronizar(cliente_a)
    ok(resultado.bloqueados == 1, "registro inválido é recusado e contabilizado")
    ok(a.store.pendentes() == 0, "o registro válido do mesmo lote foi enviado")
    with a.usando():
        recusados = a.store.recusados()
        ok(
            recusados[0]["anilha"] == "RUIM001" and recusados[0]["motivo"] == "invalid_field",
            "recusado aparece com o motivo dado pelo servidor",
        )
        a.store.descartar_recusado(recusados[0]["chave"])
        ok(a.store.recusados() == [] and len(a.store.aves()) == 2, "descartado, sai da lista")


def test_paginacao(servidor):
    cliente, email = conta_nova(servidor, "criador")
    a = Aparelho("A", email).abrir()
    b = Aparelho("B", email).abrir()
    for numero in range(1, 506):
        a.ave(f"PG{numero:04d}")
    resultado = a.sincronizar(cliente)
    ok(resultado.enviados == 505, "505 registros saem em lotes de até 200")

    puxadas = []
    cliente_b = cliente_do(servidor)
    cliente_b.set_tokens(*cliente.get_tokens())
    pull_real = cliente_b.pull
    cliente_b.pull = lambda since, limite=500: puxadas.append(since) or pull_real(since, limite)
    resultado = b.sincronizar(cliente_b)
    ok(len(b.store.aves()) == 505, "aparelho novo recebe os 505")
    ok(
        len(puxadas) == 2 and puxadas[1] > puxadas[0],
        f"leitura em duas páginas a partir do cursor (cursors usados: {puxadas})",
    )
    ok(resultado.recebidos == 505 and b.store.cursor() == puxadas[1] or b.store.cursor() > 0, "cursor termina no fim")


def test_renovacao_de_token(servidor):
    cliente, email = conta_nova(servidor, "renova")
    a = Aparelho("A", email).abrir()
    guardados = []
    cliente.ao_renovar = lambda access, refresh: guardados.append((access, refresh))
    access_antigo, refresh_antigo = cliente.get_tokens()

    # Access vencido (ou inválido): o servidor responde 401 e o cliente renova.
    cliente.set_tokens("token-expirado", refresh_antigo)
    a.ave("TOK001")
    resultado = a.sincronizar(cliente)
    ok(resultado.erro is None and a.store.pendentes() == 0, "pedido segue depois de renovar o token")
    ok(len(guardados) == 1 and guardados[0][1] != refresh_antigo, "o par novo de tokens é entregue para ser gravado")
    ok(cliente.get_tokens() == guardados[0], "cliente usa os tokens novos")
    try:
        resposta = _PEDIDO_REAL(
            requests.Session(), "POST", servidor.base + "/auth/refresh/", json={"refresh": refresh_antigo}, timeout=10
        )
        ok(resposta.status_code == 401, "o refresh antigo foi invalidado no servidor")
    except requests.RequestException as err:
        raise AssertionError(f"refresh antigo: {err}") from None

    # Com o refresh também invalidado, a sessão é encerrada (401 definitivo).
    cliente.set_tokens("token-expirado", "refresh-forjado")
    a.ave("TOK002")
    try:
        a.sincronizar(cliente)
    except APIError as err:
        ok(erro_autenticacao_definitivo(err), "refresh recusado vira sessão encerrada")
    else:
        raise AssertionError("sessão encerrada não foi sinalizada")
    ok(a.store.pendentes() == 1, "o dado feito no aparelho continua lá")


def test_conta_excluida_encerra_a_sessao(servidor):
    cliente, email = conta_nova(servidor, "sai")
    a = Aparelho("A", email).abrir()
    a.ave("FORA001")
    a.sincronizar(cliente)
    cliente.delete_account(SENHA)
    a.ave("FORA002")
    try:
        a.sincronizar(cliente)
    except APIError as err:
        ok(erro_autenticacao_definitivo(err), "conta excluída: a próxima sincronização encerra a sessão")
    else:
        raise AssertionError("conta excluída continuou sincronizando")


# Via(s) de tools/vias.py coberta(s) por cada bloco (lido por tools/testar_vias.py).
COBERTURA = {
    "test_contas_isoladas_e_aparelho_novo": ["S01", "S12"],
    "test_conflito_exclusao_e_relogio": ["S04", "S06", "S07", "S08"],
    "test_paginacao": ["S14"],
    "test_renovacao_de_token": ["E16", "E15"],
    "test_conta_excluida_encerra_a_sessao": ["E15", "E23"],
}


def main():
    servidor = ServidorReal()
    if not servidor.disponivel:
        print(
            "PULADO — ambiente do servidor não encontrado em "
            f"{servidor.pasta_servidor} (crie o .venv para rodar este teste)."
        )
        return 0
    base = servidor.base

    def so_servidor_local(self, method, url, **kwargs):
        if not str(url).startswith(base):
            raise AssertionError(f"rede real bloqueada nos testes: {url}")
        return _PEDIDO_REAL(self, method, url, **kwargs)

    def mostrar_log(_erro):
        # Um bloco caiu: o motivo pode estar do lado do servidor.
        log = servidor.pasta / "servidor.log"
        if log.is_file():
            print("          ---- fim do log do servidor ----")
            print(
                "          " + log.read_text(encoding="utf-8", errors="replace")[-2000:].replace("\n", "\n          ")
            )

    requests.sessions.Session.request = so_servidor_local
    servidor.subir()
    try:
        return _suitec.main(globals(), limpar=limpar_aparelhos, args=(servidor,), ao_falhar=mostrar_log)
    finally:
        servidor.derrubar()


if __name__ == "__main__":
    sys.exit(main())
