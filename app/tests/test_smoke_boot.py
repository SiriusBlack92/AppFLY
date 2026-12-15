# ============================================================
# tests/test_smoke_boot.py — o app PRECISA abrir.
# ------------------------------------------------------------
# `import main` não constrói telas: um erro na montagem da primeira
# tela (a "tela branca" de versões antigas do app modelo) só aparece
# em execução. Este teste roda main() DE VERDADE, em processo, com uma
# página simulada, dados fictícios e rede bloqueada:
#   1) sem sessão salva  → a tela de login é montada;
#   2) com sessão salva  → o painel é montado.
# Falha se houver qualquer exceção, inclusive dentro de threads.
# ============================================================
import asyncio
import os
import sys
import threading
import traceback

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _isolated  # noqa: F401 — dados fictícios e rede bloqueada, ANTES dos serviços

import flet as ft

from _pagina import PaginaFalsa
import _suitec
import main as app_main
from services import device_key
from services import storage as storage_mod


def _aparelho_zerado():
    """Cada arranque começa com o "aparelho" sem nenhum arquivo, como num
    celular recém-instalado."""
    import shutil
    from pathlib import Path
    pasta = Path(_isolated._directory.name)
    if pasta.exists():
        for item in pasta.iterdir():
            shutil.rmtree(item, ignore_errors=True) if item.is_dir() else item.unlink()


def _subir(salvo=None):
    """Executa main() até a primeira tela; devolve (página, conteúdo, erros).

    `salvo` é uma sessão gravada no aparelho (tokens + usuário)."""
    pagina = PaginaFalsa()
    _isolated.session_scope.invalidate()
    _aparelho_zerado()
    erros = []

    def _gancho(args):
        erros.append("".join(traceback.format_exception(
            args.exc_type, args.exc_value, args.exc_traceback)))

    async def _rodar():
        asyncio.get_running_loop().set_exception_handler(
            lambda loop, ctx: erros.append(str(ctx.get("message") or ctx)))
        # O main() troca a chave de teste pela chave do "aparelho" (DPAPI na
        # Área de Trabalho). Prepara o cofre ANTES de gravar a sessão, para
        # ela ser cifrada com a mesma chave que o main() vai usar para ler.
        await device_key.initialize(pagina)
        if salvo:
            storage_mod.SessionStorage().save_session(salvo, "access-falso", "refresh-falso")
        await app_main.main(pagina)
        # init_app roda em thread e devolve a troca de tela pelo loop.
        await asyncio.sleep(1.5)

    anterior = threading.excepthook
    threading.excepthook = _gancho
    try:
        asyncio.run(_rodar())
    finally:
        threading.excepthook = anterior
    conteudo = None
    if pagina.adicionados:
        # _set embrulha a tela num Row centralizador de largura de celular.
        linha = pagina.adicionados[0].content
        conteudo = linha.controls[0].content if isinstance(linha, ft.Row) and linha.controls else linha
    return pagina, conteudo, erros


# Via(s) de tools/vias.py coberta(s) por cada bloco (lido por tools/testar_vias.py).
COBERTURA = {
    "test_arranque_sem_sessao": ["X03", "E01"],
    "test_arranque_com_sessao": ["X03", "E12"],
}

_verificacoes = 0


def ok(condicao, mensagem):
    global _verificacoes
    _verificacoes += 1
    if not condicao:
        raise AssertionError(mensagem)


def test_arranque_sem_sessao():
    _pagina, login, erros = _subir()
    ok(isinstance(login, ft.Container), f"tela de entrada montada (veio {type(login).__name__})")
    ok(not erros, f"nenhuma exceção no arranque sem sessão: {erros}")


def test_arranque_com_sessao():
    _pagina, painel, erros = _subir(
        salvo={"email": "criador@teste.com", "name": "Criador Teste",
               "email_verified": True})
    ok(isinstance(painel, ft.Column), f"painel montado com sessão salva (veio {type(painel).__name__})")
    ok(not erros, f"nenhuma exceção no arranque com sessão: {erros}")


def main():
    return _suitec.main(globals())


if __name__ == "__main__":
    sys.exit(main())
