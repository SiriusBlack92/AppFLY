# ============================================================
# tools/checa_flet_api.py — varredura estática de API do Flet
# ------------------------------------------------------------
# O Flet embutido no APK (0.86, linha nova) mudou nomes de parâmetro.
# Um parâmetro inválido só estoura QUANDO o código roda no aparelho.
# Este script cruza a AST de todo o app com a assinatura real do flet
# instalado na venv e lista TODO uso inválido de uma vez.
# Uso:  python tools/checa_flet_api.py
# ============================================================
import ast
import dataclasses
import importlib.metadata
import inspect
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

# Os aliases de compatibilidade (os MESMOS do main.py) entram no `flet` no
# import — por isso estes dois imports ficam depois do sys.path.
import components.flet_compat  # noqa: F401, E402
import flet as ft  # noqa: E402

PASTAS = ["screens", "components", "services", "fluxo", "main.py", "config.py"]


def _params_aceitos(cls):
    """Conjunto de kwargs aceitos por __init__ da classe."""
    try:
        sig = inspect.signature(cls.__init__)
        nomes = {p for p in sig.parameters if p not in ("self", "args", "kwargs")}
        if dataclasses.is_dataclass(cls):
            nomes |= {f.name for f in dataclasses.fields(cls)}
        return nomes, sig
    except (TypeError, ValueError):
        return None, None


def main():
    print(f"flet {importlib.metadata.version('flet')} em uso como referência\n")
    problemas = []
    arquivos = []
    for alvo in PASTAS:
        caminho = os.path.join(RAIZ, alvo)
        if os.path.isfile(caminho):
            arquivos.append(caminho)
        elif os.path.isdir(caminho):
            for raiz, _pastas, nomes in os.walk(caminho):
                for nome in sorted(nomes):
                    # vendor/ tem a própria extensão Dart/Python
                    if "vendor" in os.path.relpath(raiz, RAIZ).split(os.sep):
                        continue
                    if nome.endswith(".py"):
                        arquivos.append(os.path.join(raiz, nome))

    for arquivo in arquivos:
        with open(arquivo, encoding="utf-8-sig") as f:
            try:
                arvore = ast.parse(f.read())
            except SyntaxError as err:
                problemas.append((arquivo, f"SYNTAX ERROR: {err}"))
                continue
        for no in ast.walk(arvore):
            # --- enum/membros: ft.X.Y (ex.: ft.Icons.ACCOUNT_TREE) ---
            if isinstance(no, ast.Attribute) and isinstance(no.value, ast.Attribute):
                raiz = no.value
                if isinstance(raiz.value, ast.Name) and raiz.value.id == "ft":
                    try:
                        getattr(getattr(ft, raiz.attr), no.attr)
                    except AttributeError:
                        problemas.append(
                            (arquivo, f"ft.{raiz.attr}.{no.attr} NÃO EXISTE neste flet (linha {no.lineno})")
                        )
            if not isinstance(no, ast.Call):
                continue
            func = no.func
            # ft.XXX(...) — só chamadas qualificadas no namespace ft
            if not (isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) and func.value.id == "ft"):
                continue
            nome_cls = func.attr
            alvo = getattr(ft, nome_cls, None)
            if alvo is None:
                problemas.append((arquivo, f"ft.{nome_cls} NÃO EXISTE neste flet"))
                continue
            if inspect.isclass(alvo):
                aceitos, _ = _params_aceitos(alvo)
                if aceitos is None:
                    continue
                for kw in no.keywords:
                    if kw.arg is None:  # **kwargs — não dá para checar
                        continue
                    if kw.arg not in aceitos:
                        problemas.append(
                            (
                                arquivo,
                                f"ft.{nome_cls}(...) recebeu '{kw.arg}' — não está na assinatura (linha {no.lineno})",
                            )
                        )
            elif not (inspect.isfunction(alvo) or inspect.isbuiltin(alvo)):
                # enum/membro acessado como chamável — verifica existência
                continue

    if not problemas:
        print("OK — nenhum parâmetro inválido encontrado.")
        return 0
    for arquivo, msg in problemas:
        rel = os.path.relpath(arquivo, RAIZ)
        print(f"[X] {rel}: {msg}")
    print(f"\n{len(problemas)} problema(s).")
    return 1


if __name__ == "__main__":
    sys.exit(main())
