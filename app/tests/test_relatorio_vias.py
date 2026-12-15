# ============================================================
# tests/test_relatorio_vias.py — o relatório não esconde queda
# ------------------------------------------------------------
# O relatório por via (tools/testar_vias.py) responde onde caiu. Aqui os
# resultados dos arquivos de teste são montados, para conferir que nenhuma
# queda passa em silêncio: teste ligado só a uma via sob demanda (o build ou
# o servidor), teste sem via no mapa e arquivo que caiu fora de um bloco.
# Uso: python tests/test_relatorio_vias.py
# ============================================================
import contextlib
import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _isolated  # noqa: F401 — área de testes e rede bloqueada
import _suitec
from tools import testar_vias
from tools.vias import VIAS

_verificacoes = 0
LIMPO = {"ok": set(), "falhou": {}, "arquivo_falhou": "", "pulado": False}
SOB_DEMANDA = testar_vias.SOB_DEMANDA

cobertura = testar_vias.ler_cobertura()
# (arquivo, função) → vias a que o teste está ligado
VIAS_DO_TESTE = {}
for via, ligacoes in cobertura.items():
    for arquivo, funcao in ligacoes:
        VIAS_DO_TESTE.setdefault((arquivo, funcao), []).append(via)
ARQUIVOS = sorted({arquivo for arquivo, _ in VIAS_DO_TESTE})


def ok(condicao, mensagem):
    global _verificacoes
    _verificacoes += 1
    if not condicao:
        raise AssertionError(mensagem)


def tudo_passando() -> dict:
    """O resultado de uma rodada em que todo teste passou."""
    return {arquivo: {**LIMPO, "ok": {funcao for a, funcao in VIAS_DO_TESTE if a == arquivo}} for arquivo in ARQUIVOS}


def relatar(resultados, sob_demanda=None) -> tuple:
    """(o relatório deu a rodada como certo?, texto impresso)"""
    saida = io.StringIO()
    with contextlib.redirect_stdout(saida):
        certo = testar_vias.imprimir_relatorio(cobertura, resultados, sob_demanda or {})
    return certo, saida.getvalue()


def com_queda(arquivo, funcao, detalhe) -> dict:
    """A rodada limpa, com um teste que caiu."""
    resultados = tudo_passando()
    resultados[arquivo] = {
        **resultados[arquivo],
        "ok": resultados[arquivo]["ok"] - {funcao},
        "falhou": {funcao: detalhe},
    }
    return resultados


def linha(texto: str, inicio: str) -> str:
    return next((item.strip() for item in texto.splitlines() if item.startswith(inicio)), "")


def linhas_com(texto: str, trecho: str) -> list:
    return [item.strip() for item in texto.splitlines() if trecho in item]


def test_relatorio_limpo():
    certo, texto = relatar(tudo_passando())
    ok(certo, "tudo passando: a rodada é dada como certa")
    sob = sum(1 for v in VIAS.values() if v.codigo in SOB_DEMANDA)
    ok(
        f"PASSOU: {len(VIAS) - sob} · SOB DEMANDA: {sob}" in linha(texto, "RESUMO"),
        f"tudo passando: {len(VIAS) - sob} vias e {sob} sob demanda; saiu: {linha(texto, 'RESUMO')}",
    )
    ok("FORA DO MAPA" not in texto, "tudo passando: nenhuma queda fora do mapa")
    certo, texto = relatar(tudo_passando(), {codigo: (True, "passou") for codigo in SOB_DEMANDA})
    ok(
        certo and f"PASSOU: {len(VIAS)}" in linha(texto, "RESUMO"),
        f"com build e servidor certos fecham as {len(VIAS)} vias; saiu: {linha(texto, 'RESUMO')}",
    )


def test_queda_na_via_sob_demanda_aparece():
    alvo = next(((a, f) for (a, f), vias in VIAS_DO_TESTE.items() if vias == ["X01"]), None)
    ok(alvo is not None, "há um teste ligado só ao build (X01); tools/vias.py mudou?")
    arquivo, funcao = alvo
    certo, texto = relatar(com_queda(arquivo, funcao, "ValueError: exemplo"))
    ok(not certo, "teste ligado só ao build cai: a rodada não é dada como certa")
    ok(
        linha(texto, " X01 ").startswith("X01  [   FALHOU") and "ValueError: exemplo" in texto,
        f"a linha do X01 mostra a queda; saiu: {linha(texto, ' X01 ')}",
    )
    certo, texto = relatar(com_queda(arquivo, funcao, "AssertionError: de novo"), {"X01": (True, "APK gerado")})
    ok(
        not certo and linha(texto, " X01 ").startswith("X01  [   FALHOU"),
        f"com o build passado, a queda do teste comum continua; saiu: {linha(texto, ' X01 ')}",
    )


def test_queda_fora_do_mapa_aparece():
    resultados = tudo_passando()
    resultados["test_solto.py"] = {**LIMPO, "falhou": {"test_x": "TypeError: solto"}}
    certo, texto = relatar(resultados)
    ok(not certo, "teste sem via cai: a rodada não é dada como certa")
    ok(
        "QUEDAS FORA DO MAPA (1)" in texto and "test_solto.py::test_x (teste sem via no mapa)" in texto,
        f"aparece na seção de quedas fora do mapa; saiu: {linhas_com(texto, 'test_solto')}",
    )
    ok("FORA DO MAPA: 1" in linha(texto, "RESUMO"), "e entra no resumo")
    resultados = tudo_passando()
    resultados["test_quebrou.py"] = {**LIMPO, "arquivo_falhou": "ImportError: modulo"}
    certo, texto = relatar(resultados)
    ok(
        not certo and "caiu fora de um bloco: ImportError: modulo" in texto,
        f"arquivo que caiu na preparação aparece; saiu: {linhas_com(texto, 'test_quebrou')}",
    )


def main():
    return _suitec.main(globals())


if __name__ == "__main__":
    sys.exit(main())
