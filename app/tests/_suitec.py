# ============================================================
# tests/_suitec.py — roda os blocos de um arquivo de teste
# ------------------------------------------------------------
# Cada arquivo de teste tem funções test_* e uma conferência própria
# (`ok()` com o contador `_verificacoes`, ou `Via(..., _contagem)`).
# Este runner executa os blocos um a um:
#   • um bloco que cai não impede os seguintes;
#   • a falha diz ONDE caiu: via, etapa, arquivo:linha e a conferência.
# O formato das linhas é lido por tools/testar_vias.py:
#     ok  <bloco>
#     FALHOU  <bloco>
#         via: E03 · etapa «...»
#         onde caiu: <arquivo:linha>
#         esperado: ...
#         obtido: ...
#         <TipoDoErro>: <mensagem>
# ============================================================
import os
import sys
import traceback as _traceback

# Prefixos que o runner reconhece mesmo quando o arquivo imprime outras coisas.
ROTULO_OK = "  ok  "
ROTULO_FALHOU = "  FALHOU  "


def _preparar_saida():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass


def main(escopo: dict, limpar=None, args=(), ao_falhar=None) -> int:
    """Roda as funções test_* de `escopo` (o globals() do arquivo).

    `limpar`, se dado, roda antes de cada bloco (cada bloco começa do zero).
    `args` vai para cada bloco (por exemplo, o servidor de teste) e
    `ao_falhar(erro)` é chamado depois de uma queda (mostrar o log do
    servidor, por exemplo)."""
    _preparar_saida()
    arquivo = os.path.abspath(escopo["__file__"])
    testes = [(nome, valor) for nome, valor in sorted(escopo.items())
              if nome.startswith("test_") and callable(valor)]
    falhas = []
    for nome, teste in testes:
        if limpar is not None:
            limpar()
        try:
            teste(*args)
        except Exception as err:
            ponto = _onde_caiu(err, arquivo)
            etapa = getattr(err, "etapa", None)
            esperado = getattr(err, "esperado", None)
            obtido = getattr(err, "obtido", "")
            print(f"{ROTULO_FALHOU}{nome}")
            if getattr(err, "via", None):
                print(f"          via: {err.via} · etapa «{etapa}»")
                if getattr(err, "etapas_feitas", None):
                    print(f"          já tinha passado por: {' → '.join(err.etapas_feitas)}")
            elif etapa:
                print(f"          etapa: {etapa}")
            print(f"          onde caiu: {ponto}")
            if esperado:
                print(f"          esperado: {esperado}")
            if obtido:
                print(f"          obtido: {obtido}")
            print(f"          {type(err).__name__}: {err}")
            falhas.append(nome)
            if ao_falhar is not None:
                ao_falhar(err)
        else:
            print(f"{ROTULO_OK}{nome}")
    contagem = escopo.get("_contagem")
    verificados = escopo.get("_verificacoes", 0) or (contagem["n"] if contagem else 0)
    if falhas:
        print(f"\nRESULTADO: FALHOU — {len(falhas)} de {len(testes)} blocos caíram: "
              f"{', '.join(falhas)}")
        return 1
    print(f"\nRESULTADO: {verificados} verificações passaram em {len(testes)} blocos")
    return 0


def _onde_caiu(err: BaseException, arquivo: str) -> str:
    """A última linha do arquivo de teste no rastro da exceção (fora do
    `ok()` do próprio teste, que é quem levanta a conferência falha).
    Segue a causa: um erro embrulhado pela via guarda o rastro original."""
    quadros = []
    atual = err
    vistos = set()
    while atual is not None and id(atual) not in vistos:
        vistos.add(id(atual))
        try:
            quadros += _traceback.extract_tb(atual.__traceback__)
        except Exception:
            pass
        atual = getattr(atual, "__cause__", None)
    quadro = next((q for q in reversed(quadros)
                   if os.path.abspath(q.filename) == arquivo and q.name != "ok"), None)
    if quadro is None:
        return os.path.basename(arquivo)
    return f"{os.path.basename(arquivo)}:{quadro.lineno}"
