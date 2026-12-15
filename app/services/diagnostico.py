# ============================================================
# services/diagnostico.py — onde caiu, quando algo cai
# ------------------------------------------------------------
# Sabe o que o app estava fazendo (tela aberta, ação do criador) e
# guarda os últimos erros com esse contexto. Conta → Diagnóstico mostra
# a lista e entrega o relatório para copiar ou compartilhar com o
# suporte. Os registros ficam num arquivo cifrado e sobrevivem a
# reiniciar o app.
#
# Nada aqui pode derrubar o app: falha interna do próprio diagnóstico é
# engolida. Erro esperado (falta de rede, troca de conta no meio de uma
# tarefa) não é registrado — só o que não era para acontecer.
# ============================================================
import asyncio
import contextvars
import re
import sys
import threading
import time
import traceback
from contextlib import contextmanager
from functools import wraps
from pathlib import Path

from config import APP_NAME, APP_VERSION

from services import protected_files as files
from services import session_scope
from services.api_client import APIError
from services.data_paths import DATA_DIR

MAX_ERROS = 30  # guardados no aparelho (os mais recentes)
MAX_RASTRO = 14  # quadros do rastro em cada erro
_JANELA_REPETICAO = 600  # mesmo erro, mesma tela e ação: conta como repetição
_MAX_TEXTO = 400
_LINHA_DO_RASTRO = re.compile(r'^\s*File "(.*)", line (\d+), in (.*)$')
_CHAVE = ("tela", "acao", "tipo", "mensagem")

_lock = threading.RLock()
_tela = ""  # tela aberta agora
# (ação, tela) do que o criador pediu — vale também na thread em que roda.
_contexto = contextvars.ContextVar("appfly_contexto", default=None)
_erros = []  # do mais recente ao mais antigo
_plataforma = ""
_instalado = {"thread": False, "sys": False}
_anteriores = {}
_ultimo = [None, 0.0]  # a exceção registrada há um instante (ver erro())


def _arquivo() -> Path:
    return Path(DATA_DIR) / "diagnostico.json"


# ------------------------------------------------------------
# O que o app estava fazendo
# ------------------------------------------------------------


def tela(nome: str) -> None:
    """Registra a tela que está sendo aberta agora."""
    global _tela
    _tela = str(nome or "")


def tela_atual() -> str:
    return _tela


def contexto() -> tuple:
    """(ação, tela) do que o criador pediu; sem ação em curso, a tela aberta."""
    marcado = _contexto.get()
    return marcado if marcado else ("", _tela)


@contextmanager
def fazendo(acao: str, tela_de: str = None):
    """Marca a ação do criador enquanto o bloco roda — inclusive numa thread
    de rede, quando o contexto é levado por `marcar()`/`no_contexto()`."""
    marcador = _contexto.set((str(acao or ""), _tela if tela_de is None else str(tela_de)))
    try:
        yield
    finally:
        _contexto.reset(marcador)


def marcar(acao: str) -> tuple:
    """O contexto de agora, para levar até a thread em que a ação roda
    (veja `no_contexto`)."""
    return str(acao or ""), _tela


def no_contexto(marcado: tuple):
    """Entra no contexto marcado antes por `marcar()`."""
    return fazendo(*marcado)


# ------------------------------------------------------------
# Registro de erros
# ------------------------------------------------------------


def _quadro(arquivo: str, linha, funcao: str) -> str:
    partes = Path(arquivo).parts
    nome = "/".join(partes[-2:]) if len(partes) > 1 else partes[-1]
    return f"{nome}:{linha} em {funcao}"


def _rastro(exc) -> list:
    """Últimos quadros do rastro, do mais externo ao mais interno. Só
    arquivo, linha e função (nenhum valor de variável). Quadros dentro de
    bibliotecas ficam de fora, menos o último — onde a exceção nasceu."""
    causa = exc
    while causa is not None and getattr(causa, "__traceback__", None) is None:
        causa = getattr(causa, "__cause__", None)
    rastro = getattr(causa, "__traceback__", None) if causa is not None else None
    quadros = traceback.extract_tb(rastro) if rastro is not None else []
    saida = []
    for indice, quadro in enumerate(quadros):
        biblioteca = "site-packages" in quadro.filename
        if biblioteca and indice != len(quadros) - 1:
            continue
        saida.append(_quadro(quadro.filename, quadro.lineno, quadro.name))
    return saida[-MAX_RASTRO:]


def _guardar(registro: dict) -> None:
    with _lock:
        primeiro = _erros[0] if _erros else None
        repetido = (
            primeiro is not None
            and registro["quando"] - primeiro.get("quando", 0) < _JANELA_REPETICAO
            and all(primeiro.get(chave) == registro[chave] for chave in _CHAVE)
        )
        if repetido:
            primeiro["vezes"] = primeiro.get("vezes", 1) + 1
            primeiro["quando"] = registro["quando"]
            registro.clear()
            registro.update(primeiro)
        else:
            registro["vezes"] = 1
            _erros.insert(0, registro)
            del _erros[MAX_ERROS:]
        try:
            files.write(_arquivo(), _erros)
        except Exception:
            pass  # cofre ainda fechado ou disco cheio: fica só na memória


def erro(exc: BaseException, origem: str = "") -> dict:
    """Registra uma exceção com o contexto de agora. Devolve o registro
    ({} quando não era erro a registrar). Nunca levanta."""
    try:
        if isinstance(exc, session_scope.SessionChanged):
            return {}
        if isinstance(exc, APIError) and exc.is_network:
            return {}
        # A mesma exceção costuma passar por dois ganchos (thread e depois
        # processo): conta uma vez só.
        recente = time.time() - _ultimo[1] < 1 and exc is _ultimo[0]
        if recente:
            return {}
        try:
            mensagem = str(exc)
        except Exception:
            mensagem = ""
        acao, tela_agora = contexto()
        registro = {
            "quando": time.time(),
            "origem": str(origem or ""),
            "tela": tela_agora,
            "acao": acao,
            "tipo": type(exc).__name__,
            "mensagem": (mensagem[:_MAX_TEXTO] or "(sem mensagem)"),
            "rastro": _rastro(exc),
        }
        _ultimo[0], _ultimo[1] = exc, registro["quando"]
        _guardar(registro)
        print(
            f"[DIAG] {' › '.join(p for p in (tela_agora, acao, origem) if p)}: {registro['tipo']}: {mensagem[:200]}",
            flush=True,
        )
        return dict(registro)
    except Exception:
        return {}


def texto(mensagem: str, origem: str = "") -> dict:
    """Registra um erro já formatado: o texto de queda que o Flet envia ao
    cliente (a exceção na última linha, precedida do rastro). A mesma
    exceção registrada um instante antes por outra camada não duplica."""
    try:
        linhas = [linha for linha in str(mensagem or "").splitlines() if linha.strip()]
        if not linhas:
            return {}
        tipo, _, detalhe = linhas[-1].strip().partition(": ")
        with _lock:
            recente = dict(_erros[0]) if _erros else None
        if (
            recente
            and time.time() - recente.get("quando", 0) < 2
            and recente.get("tipo") == tipo
            and recente.get("mensagem") == detalhe
        ):
            return {}
        acao, tela_agora = contexto()
        registro = {
            "quando": time.time(),
            "origem": str(origem or ""),
            "tela": tela_agora,
            "acao": acao,
            "tipo": tipo[:80] or "Erro",
            "mensagem": detalhe[:_MAX_TEXTO],
            "rastro": [_quadro(a.group(1), a.group(2), a.group(3)) for a in map(_LINHA_DO_RASTRO.match, linhas) if a][
                -MAX_RASTRO:
            ],
        }
        _guardar(registro)
        return dict(registro)
    except Exception:
        return {}


def proteger(funcao, origem: str = ""):
    """funcao com registro de erro: anota a exceção e a relança intacta."""

    @wraps(funcao)
    def run(*args, **kwargs):
        try:
            return funcao(*args, **kwargs)
        except Exception as err:
            erro(err, origem)
            raise

    return run


def carregar() -> None:
    """Lê os registros de execuções anteriores (sobrevivem a reiniciar)."""
    global _erros
    with _lock:
        try:
            guardados = files.read(_arquivo(), [])
        except Exception:
            guardados = []  # ilegível ou cofre ainda fechado: começa limpo
        limpos = [dict(item) for item in guardados if isinstance(item, dict)]
        limpos.sort(key=lambda item: item.get("quando") or 0, reverse=True)
        _erros = limpos[:MAX_ERROS]


def erros() -> list:
    """Cópias dos registros, do mais recente ao mais antigo."""
    with _lock:
        return [dict(item) for item in _erros]


def limpar() -> None:
    """Apaga os registros (o criador pediu, ou o teste recomeça)."""
    global _erros
    with _lock:
        _erros = []
        try:
            _arquivo().unlink()
        except OSError:
            pass


# ------------------------------------------------------------
# Relatório
# ------------------------------------------------------------


def quando(instante: float) -> str:
    """Data e hora no fuso do aparelho, como no resto do app."""
    return time.strftime("%d/%m/%Y %H:%M:%S", time.localtime(instante))


def situacao() -> str:
    """Como está a sincronização agora (vale para o relatório e para
    o diálogo do Diagnóstico)."""
    from services import app_state

    estado = app_state.snapshot()
    partes = ["online" if estado["online"] else "offline", f"{estado['pending']} pendente(s)"]
    if estado.get("last_sync_at"):
        partes.append("última sincronização " + time.strftime("%d/%m %H:%M", time.localtime(estado["last_sync_at"])))
    return " · ".join(partes)


def relatorio() -> str:
    """Texto do diagnóstico, para copiar ou compartilhar com o suporte."""
    with _lock:
        lista = [dict(item) for item in _erros]
    acao, tela_agora = contexto()
    linhas = [
        f"{APP_NAME} {APP_VERSION} · {_plataforma or 'aparelho'} · {quando(time.time())}",
        f"Tela aberta: {tela_agora or '—'}",
    ]
    if acao:
        linhas.append(f"Ação em curso: {acao}")
    try:
        sincronia = situacao()
    except Exception:
        sincronia = "indisponível"
    linhas.append(f"Sincronização: {sincronia}")
    if not lista:
        return "\n".join(linhas + ["", "Nenhum erro registrado."])
    linhas += ["", f"ERROS — {len(lista)} (do mais recente ao mais antigo)"]
    for item in lista:
        onde = " › ".join(p for p in (item.get("tela"), item.get("acao")) if p) or "—"
        vezes = item.get("vezes", 1)
        if vezes > 1:
            onde += f" (repetiu {vezes}×)"
        linhas += [
            "",
            f"[{quando(item.get('quando') or 0)}] {onde}",
            f"  {item.get('tipo', 'Erro')}: {item.get('mensagem', '')}",
        ]
        linhas += [f"    {quadro}" for quadro in item.get("rastro") or []]
    return "\n".join(linhas)


# ------------------------------------------------------------
# Exceções que ninguém tratou
# ------------------------------------------------------------


def instalar(plataforma: str = "") -> None:
    """Lê os registros de execuções anteriores e passa a anotar as exceções
    que escaparem de qualquer tratamento: em thread em segundo plano, no
    loop da interface e no próprio processo."""
    global _plataforma
    _plataforma = str(plataforma or "").strip().capitalize()
    carregar()
    try:
        loop = asyncio.get_running_loop()
        anterior = loop.get_exception_handler()

        def _no_loop(_loop, ctx):
            erro(ctx.get("exception") or RuntimeError(str(ctx.get("message") or "erro")), "loop da interface")
            if anterior:
                anterior(_loop, ctx)
            else:
                _loop.default_exception_handler(_loop, ctx)

        loop.set_exception_handler(_no_loop)
    except Exception:
        pass

    if not _instalado["thread"]:
        # O gancho anterior vai como argumento padrão: se fosse variável
        # livre, o segundo bloco trocaria o gancho chamado pelo primeiro.
        def _na_thread(args, _anterior=threading.excepthook):
            if args.exc_type is not SystemExit:
                erro(
                    args.exc_value if isinstance(args.exc_value, BaseException) else RuntimeError(str(args.exc_value)),
                    "thread em segundo plano",
                )
            if _anterior:
                _anterior(args)

        _anteriores["thread"], _instalado["thread"] = threading.excepthook, True
        threading.excepthook = _na_thread

    if not _instalado["sys"]:

        def _no_processo(tipo, valor, rastro, _anterior=sys.excepthook):
            # Assinatura do gancho do processo: (tipo, valor, rastro).
            if tipo is not SystemExit:
                erro(valor if isinstance(valor, BaseException) else RuntimeError(str(valor)), "processo")
            if _anterior:
                _anterior(tipo, valor, rastro)
            else:
                sys.__excepthook__(tipo, valor, rastro)

        _anteriores["sys"], _instalado["sys"] = sys.excepthook, True
        sys.excepthook = _no_processo


def desinstalar() -> None:
    """Desfaz `instalar` (usado pelos testes)."""
    for nome in ("thread", "sys"):
        if _instalado[nome]:
            if nome == "thread":
                threading.excepthook = _anteriores["thread"]
            else:
                sys.excepthook = _anteriores["sys"]
            _instalado[nome] = False
