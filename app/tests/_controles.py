# ============================================================
# tests/_controles.py — caminhada pela árvore de controles
# ------------------------------------------------------------
# Encontra campos, botões e textos numa tela montada, toca nos
# controles como o criador faria e espera algo assíncrono acontecer.
# Usado pelos testes de tela e pelos de ponta a ponta.
# ============================================================
import time

import flet as ft


def filhos(controle):
    for nome in ("controls", "actions"):
        valor = getattr(controle, nome, None)
        if isinstance(valor, (list, tuple)):
            for item in valor:
                if isinstance(item, ft.Control):
                    yield item
    for nome in ("content", "title", "trailing", "leading", "label"):
        valor = getattr(controle, nome, None)
        if isinstance(valor, ft.Control):
            yield valor


def todos(controle):
    yield controle
    for filho in filhos(controle):
        yield from todos(filho)


def textos(controle) -> list:
    return [c.value for c in todos(controle) if isinstance(c, ft.Text) and c.value]


def achar(controle, funcao):
    return next((c for c in todos(controle) if funcao(c)), None)


def campo(tela, rotulo: str) -> ft.TextField:
    """TextField com o rótulo exato."""
    achado = achar(tela, lambda c: isinstance(c, ft.TextField) and c.label == rotulo)
    assert achado is not None, f"campo {rotulo!r} não montado"
    return achado


def campo_com(tela, texto: str) -> ft.TextField:
    """TextField cujo rótulo (ou dica de busca) contém o texto."""
    achado = achar(tela, lambda c: isinstance(c, ft.TextField)
                   and (texto in str(c.label or "") or texto in str(c.hint_text or "")))
    assert achado is not None, f"campo com {texto!r} não montado"
    return achado


def botao(tela, rotulo: str):
    """Controle clicável com o texto `rotulo`: botão primário, pílula ou
    TextButton (que guarda o texto em `content`)."""
    for controle in todos(tela):
        if not getattr(controle, "on_click", None):
            continue
        if rotulo in (getattr(controle, "text", None), getattr(controle, "content", None)):
            return controle
        if any(isinstance(c, ft.Text) and c.value == rotulo for c in todos(controle)):
            return controle
    raise AssertionError(f"botão {rotulo!r} não montado")


def item_de_lista(tela, rotulo: str):
    """Item tocável (linha de menu, de lista) que contém o texto `rotulo`."""
    for controle in todos(tela):
        if not getattr(controle, "on_click", None):
            continue
        if any(isinstance(c, ft.Text) and rotulo in str(c.value or "") for c in todos(controle)):
            return controle
    raise AssertionError(f"item {rotulo!r} não montado")


def tocar(controle, e=None):
    controle.on_click(e)


def escrever(campo_texto, valor):
    """O criador digitou (o evento de mudança dispara o que depender dele)."""
    campo_texto.value = valor
    if getattr(campo_texto, "on_change", None):
        campo_texto.on_change(type("E", (), {"control": campo_texto})())


def esperar(condicao, limite=4.0) -> bool:
    fim = time.monotonic() + limite
    while time.monotonic() < fim:
        if condicao():
            return True
        time.sleep(0.01)
    return False


def avisos(pagina) -> list:
    """Texto dos avisos (snackbars) abertos na página, na ordem."""
    return [c.content.value for c in pagina.dialogos
            if isinstance(c, ft.SnackBar) and isinstance(c.content, ft.Text)]


def ultimo_aviso(pagina) -> str:
    return (avisos(pagina) or [""])[-1]
