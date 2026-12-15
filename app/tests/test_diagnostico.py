# ============================================================
# tests/test_diagnostico.py — o registro de onde caiu
# ------------------------------------------------------------
# Quando algo falha no aparelho, Conta → Diagnóstico precisa dizer a
# tela, a ação do criador e o erro. Aqui se garante que:
#   • o registro traz tela, ação, tipo, mensagem e o rastro (só com
#     arquivo, linha e função — nenhum valor de variável);
#   • erro esperado (falta de rede, troca de conta) não polui o registro;
#   • o registro sobrevive a reiniciar o app e não duplica quando repete;
#   • exceção que ninguém tratou (thread, loop, processo) é capturada;
#   • falha interna do próprio diagnóstico nunca derruba o app;
#   • o diálogo (menu Conta) mostra a lista, copia, compartilha e apaga.
# Uso: python tests/test_diagnostico.py
# ============================================================
import asyncio
import contextlib
import io
import os
import re
import sys
import threading
import traceback
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _controles
import _isolated  # noqa: F401 — dados fictícios, rede bloqueada, sessão de teste
import _suitec
import flet as ft
from _pagina import PaginaFalsa
from config import APP_NAME, APP_VERSION
from services import crypto, diagnostico, session_scope
from services.api_client import APIError

# Via(s) de tools/vias.py coberta(s) por cada bloco (lido por tools/testar_vias.py).
COBERTURA = {
    "test_registro_traz_tela_acao_e_rastro": ["X04"],
    "test_erro_esperado_nao_e_registrado": ["X04"],
    "test_repeticao_conta_e_limite_guarda_os_recentes": ["X04"],
    "test_registro_sobrevive_a_reiniciar": ["X04"],
    "test_excecao_que_ninguem_tratou": ["X04"],
    "test_falha_interna_nunca_derruba": ["X04"],
    "test_dialogo_mostra_lista_e_entrega_relatorio": ["X04"],
}

_verificacoes = 0


def ok(condicao, mensagem):
    global _verificacoes
    _verificacoes += 1
    if not condicao:
        raise AssertionError(mensagem)


def limpar():
    diagnostico.desinstalar()
    diagnostico.limpar()
    diagnostico.tela("")
    diagnostico.instalar("android")
    diagnostico.limpar()


def _falar_com_banco():
    raise KeyError("id")


def _acao_do_criador():
    try:
        _falar_com_banco()
    except KeyError as err:
        return err
    raise AssertionError("a exceção não foi levantada")


def _levantada(exc: BaseException) -> BaseException:
    """A mesma exceção, mas com rastro (como chega quando cai de verdade)."""
    try:
        raise exc
    except BaseException as capturada:
        return capturada


_QUADRO = re.compile(r"^\S+\.py:\d+ em .+$")


def test_registro_traz_tela_acao_e_rastro():
    diagnostico.tela("Ficha da ave")
    erro = _acao_do_criador()
    with diagnostico.fazendo("Excluir ave"):
        registro = diagnostico.erro(erro, "ação")
    ok(registro["tela"] == "Ficha da ave", f"tela no registro: {registro.get('tela')}")
    ok(registro["acao"] == "Excluir ave", f"ação no registro: {registro.get('acao')}")
    ok(
        registro["tipo"] == "KeyError" and registro["mensagem"] == "'id'",
        f"tipo e mensagem: {registro.get('tipo')}: {registro.get('mensagem')}",
    )
    rastro = registro["rastro"]
    ok(
        re.search(r"tests/test_diagnostico\.py:\d+ em _falar_com_banco$", rastro[-1]) is not None,
        f"o rastro termina onde a exceção nasceu: {rastro}",
    )
    ok(all(_QUADRO.match(quadro) for quadro in rastro), f"só arquivo, linha e função: {rastro}")
    ok("id" not in " ".join(quadro.split(" em ")[0] for quadro in rastro), "nenhum valor de variável no rastro")

    # O contexto levado para a thread em que a ação roda (marcar/no_contexto).
    diagnostico.tela("Cadastro de ave")
    marcado = diagnostico.marcar("Salvar")
    diagnostico.tela("Painel")
    resultados = []

    def _na_thread():
        with diagnostico.no_contexto(marcado):
            resultados.append(diagnostico.erro(ValueError("gravar"), "ação"))

    threading.Thread(target=_na_thread).start()
    _controles.esperar(lambda: len(resultados) == 1)
    ok(
        resultados[0]["tela"] == "Cadastro de ave" and resultados[0]["acao"] == "Salvar",
        "a thread da ação enxerga a tela e o botão do momento do toque",
    )

    # Fora de uma ação, vale a tela aberta agora.
    registro = diagnostico.erro(ValueError("dado errado"), "sincronização")
    ok(registro["tela"] == "Painel" and registro["acao"] == "", "sem ação em curso, só a tela")


def test_erro_esperado_nao_e_registrado():
    diagnostico.tela("Entrada")
    ok(
        diagnostico.erro(APIError("Sem contato com o servidor.", is_network=True)) == {},
        "falta de rede não é erro a registrar",
    )
    ok(
        diagnostico.erro(session_scope.SessionChanged("A sessão mudou")) == {},
        "troca de conta no meio de uma tarefa não é erro a registrar",
    )
    ok(diagnostico.erros() == [], "nada foi registrado")
    ok(diagnostico.erro(APIError("Erro interno.", 503))["tipo"] == "APIError", "erro do servidor é registrado")
    ok(
        diagnostico.erro(APIError("Falha na sincronização: TypeError: x"))["tipo"] == "APIError",
        "falha convertida pela sincronização é registrada",
    )


def test_repeticao_conta_e_limite_guarda_os_recentes():
    for _ in range(3):
        diagnostico.erro(ValueError("mesmo erro"), "ação")
    lista = diagnostico.erros()
    ok(len(lista) == 1 and lista[0]["vezes"] == 3, f"o mesmo erro repetido conta como um: {len(lista)}")
    diagnostico.erro(OSError("outro erro"), "ação")
    ok(len(diagnostico.erros()) == 2, "erro diferente entra na lista")

    for numero in range(diagnostico.MAX_ERROS + 10):
        diagnostico.erro(ValueError(f"erro {numero}"), "ação")
    lista = diagnostico.erros()
    ok(len(lista) == diagnostico.MAX_ERROS, f"fica só os últimos {diagnostico.MAX_ERROS}")
    ok(lista[0]["mensagem"] == f"erro {diagnostico.MAX_ERROS + 9}", "o mais recente vem primeiro")

    # A mesma exceção passando por duas camadas (funil da ação e aviso do Flet).
    diagnostico.limpar()
    err = _acao_do_criador()
    diagnostico.erro(err, "ação")
    diagnostico.texto("".join(traceback.format_exception(type(err), err, err.__traceback__)), "toque")
    ok(len(diagnostico.erros()) == 1, "a queda que o Flet reporta não duplica o registro")
    diagnostico.texto(
        'Traceback (most recent call last):\n  File "x.py", line 3, in f\nRuntimeError: outra coisa', "toque"
    )
    lista = diagnostico.erros()
    ok(
        len(lista) == 2 and lista[0]["tipo"] == "RuntimeError" and lista[0]["rastro"] == ["x.py:3 em f"],
        f"texto de queda do Flet vira registro: {lista[0] if lista else lista}",
    )


def test_registro_sobrevive_a_reiniciar():
    diagnostico.tela("Painel")
    diagnostico.erro(_levantada(TypeError("'NoneType' object is not subscriptable")), "sincronização")
    caminho = Path(diagnostico._arquivo())
    ok(caminho.exists(), "o registro é gravado no aparelho")
    ok(crypto.e_cifrado(caminho.read_text(encoding="utf-8")), "e cifrado, como os demais arquivos")

    diagnostico.carregar()  # o que acontece ao abrir o app de novo
    lista = diagnostico.erros()
    ok(
        len(lista) == 1 and lista[0]["tela"] == "Painel" and lista[0]["tipo"] == "TypeError",
        "o erro de uma execução anterior aparece depois de reiniciar",
    )

    relatorio = diagnostico.relatorio()
    ok("AppFLY" in relatorio and "Tela aberta: Painel" in relatorio, "cabeçalho com versão e tela")
    ok(
        re.search(r"\[\d{2}/\d{2}/\d{4} \d{2}:\d{2}:\d{2}\] Painel\n", relatorio) is not None,
        f"cada erro com data, hora e tela: {relatorio!r}",
    )
    ok("TypeError: 'NoneType' object is not subscriptable" in relatorio, "o erro aparece no relatório")
    ok("Android" in relatorio, "plataforma informada no relatório")
    ok("test_diagnostico.py:" in relatorio, "o rastro vai no relatório")

    diagnostico.limpar()
    ok(not caminho.exists() and diagnostico.erros() == [], "limpar apaga o arquivo e a lista")
    ok("Nenhum erro registrado." in diagnostico.relatorio(), "relatório vazio explica")


def test_excecao_que_ninguem_tratou():
    # Thread em segundo plano (o gancho original do Python também imprime o
    # rastro; aqui ele é silenciado, como no processo, mais abaixo).
    with contextlib.redirect_stderr(io.StringIO()):
        thread = threading.Thread(target=_falar_com_banco)
        thread.start()
        thread.join(5)
    lista = diagnostico.erros()
    ok(
        len(lista) == 1 and lista[0]["origem"] == "thread em segundo plano" and lista[0]["tipo"] == "KeyError",
        f"exceção em thread é registrada: {lista}",
    )

    # Loop da interface (o que roda depois de um toque ou de uma resposta).
    caidos = []

    async def _rodar():
        loop = asyncio.get_running_loop()

        def _anterior(_loop, ctx):
            caidos.append(ctx.get("exception"))

        loop.set_exception_handler(_anterior)
        diagnostico.instalar("android")

        def _tarefa():
            raise ValueError("durante a atualização da tela")

        loop.call_soon(_tarefa)
        await asyncio.sleep(0.05)

    asyncio.run(_rodar())
    ok(len(caidos) == 1 and isinstance(caidos[0], ValueError), "o handler que já estava no loop continua sendo chamado")
    lista = diagnostico.erros()
    ok(
        lista[0]["origem"] == "loop da interface" and lista[0]["tipo"] == "ValueError",
        f"exceção no loop é registrada: {lista[0] if lista else lista}",
    )

    # Processo (o gancho do interpretador); o handler original só imprime.
    with contextlib.redirect_stderr(io.StringIO()):
        sys.excepthook(ZeroDivisionError, ZeroDivisionError("divisão"), None)
    ok(diagnostico.erros()[0]["tipo"] == "ZeroDivisionError", "exceção no processo é registrada")


def test_falha_interna_nunca_derruba():
    class Estranho:
        def __str__(self):
            raise RuntimeError("não sei me descrever")

    registro = diagnostico.erro(Estranho(), "ação")
    ok(registro["mensagem"] == "(sem mensagem)", "exceção que não se descreve é registrada")

    real = crypto.cifrar_texto
    crypto.cifrar_texto = lambda *a, **k: (_ for _ in ()).throw(OSError("disco cheio"))
    try:
        registro = diagnostico.erro(ValueError("com o disco cheio"), "ação")
    finally:
        crypto.cifrar_texto = real
    ok(
        registro["tipo"] == "ValueError" and len(diagnostico.erros()) == 2,
        "sem conseguir gravar, o registro fica na memória e o app segue",
    )

    guardar = diagnostico._guardar
    diagnostico._guardar = lambda registro: 1 / 0
    try:
        ok(
            diagnostico.erro(ValueError("registro quebrado"), "ação") == {},
            "falha dentro do diagnóstico não vira exceção",
        )
        ok(diagnostico.texto("ValueError: x", "toque") == {}, "idem no texto de queda")
    finally:
        diagnostico._guardar = guardar

    ok(diagnostico.texto(None) == {} and diagnostico.texto("   ") == {}, "texto vazio não registra")

    # proteger(): registra e relança a MESMA exceção.
    diagnostico.limpar()
    try:
        diagnostico.proteger(_falar_com_banco, "abrir tela")()
    except KeyError as err:
        ok(str(err) == "'id'", "a exceção original chega intacta")
        ok(
            len(diagnostico.erros()) == 1 and diagnostico.erros()[0]["origem"] == "abrir tela",
            "e fica registrada com a origem",
        )
    else:
        raise AssertionError("proteger engoliu a exceção")
    ok(diagnostico.proteger(lambda: 7, "x")() == 7, "sem erro, devolve o resultado")


def test_dialogo_mostra_lista_e_entrega_relatorio():
    import components.diagnostics_dialog as dlg_mod

    diagnostico.tela("Painel")
    diagnostico.erro(_levantada(ValueError("primeiro")), "ação")
    diagnostico.erro(_levantada(TypeError("segundo")), "ação")

    copiados, compartilhados, limpos = [], [], []

    async def _copiar(page, texto):
        copiados.append(texto)

    async def _compartilhar(texto):
        compartilhados.append(texto)

    real_copiar, real_compartilhar = dlg_mod._copiar, dlg_mod._compartilhar
    dlg_mod._copiar, dlg_mod._compartilhar = _copiar, _compartilhar
    try:

        async def _cenario():
            # Os toques acontecem dentro de um loop (como no app): o que
            # o manipulador aguarda roda em seguida.
            page = PaginaFalsa()
            dialog = dlg_mod.open_diagnostico(page, ao_limpar=lambda: limpos.append(1))
            aviso = dialog.content.content.controls[0]

            async def _tocar_em(rotulo):
                # Como no Flet: o manipulador é uma corrotina e é aguardado.
                await _controles.botao(dialog, rotulo).on_click(None)
                await asyncio.sleep(0.02)

            def _texto():
                return "\n".join(_controles.textos(dialog))

            ok(page.dialogos == [dialog], "o diálogo abre na página")
            ok(dialog.bgcolor == "#1F2937" and dialog.scrollable, "no formato do app modelo: diálogo escuro, que rola")
            ok("Tela aberta: Painel" in _texto(), f"a tela aberta aparece: {_texto()[:120]}")
            ok(f"Versão: {APP_NAME} {APP_VERSION}" in _texto(), "a versão do app aparece")
            ok("online" in _texto() or "offline" in _texto(), "a situação da sincronização aparece")
            ok(aviso.value.startswith("Confira antes de compartilhar."), "avisa o que o relatório traz")
            textos = _controles.textos(dialog)
            ok(
                any("ValueError: primeiro" in t for t in textos) and any("TypeError: segundo" in t for t in textos),
                "os erros estão na lista",
            )
            ok(textos.index("TypeError: segundo") < textos.index("ValueError: primeiro"), "o mais recente vem primeiro")
            ok(any("test_diagnostico.py:" in t for t in textos), "o rastro aparece (dobrado) em cada erro")

            await _tocar_em("Copiar relatório")
            ok(
                len(copiados) == 1 and "TypeError: segundo" in copiados[0] and "ValueError: primeiro" in copiados[0],
                "copiar entrega o relatório com os erros",
            )
            ok(aviso.value == "Relatório copiado. Cole na conversa com o suporte.", "aviso de copiado aparece")

            await _tocar_em("Compartilhar")
            ok(
                len(compartilhados) == 1 and "ValueError: primeiro" in compartilhados[0],
                "compartilhar entrega o relatório",
            )

            _controles.tocar(_controles.botao(dialog, "Apagar registros"))
            ok(limpos == [1] and diagnostico.erros() == [], "apagar limpa os registros")
            ok("Sem erros" in _texto() and "Nenhum erro registrado" in _texto(), "e o diálogo remonta sem os erros")
            ok(not _controles.botao(dialog, "Apagar registros").visible, "sem erros, o botão de apagar some")

            _controles.tocar(_controles.botao(dialog, "Fechar"))
            ok(page.dialogos == [], "Fechar fecha o diálogo")
            await _tocar_em("Copiar relatório")
            ok(len(copiados) == 1, "toque que chega depois de fechado não faz nada")

            # Falha ao entregar: o diálogo explica, e o erro entra no
            # próprio diagnóstico.
            async def _quebrar(page, texto):
                raise RuntimeError("sem área de transferência")

            dlg_mod._copiar = _quebrar
            diagnostico.limpar()
            dialog = dlg_mod.open_diagnostico(page)
            aviso = dialog.content.content.controls[0]
            await _tocar_em("Copiar relatório")
            ok(
                aviso.value == "Não foi possível copiar. Selecione o texto acima e copie.",
                "falha ao copiar aparece no diálogo",
            )
            ok(
                len(diagnostico.erros()) == 1 and diagnostico.erros()[0]["origem"] == "copiar o diagnóstico",
                "e fica registrada",
            )
            # Aberto sem ao_limpar (antes de entrar): não oferece apagar.
            ok(not _controles.botao(dialog, "Apagar registros").visible, "sem ao_limpar, o diálogo não oferece apagar")

        asyncio.run(_cenario())
    finally:
        dlg_mod._copiar, dlg_mod._compartilhar = real_copiar, real_compartilhar

    # O caminho de verdade do serviço: o Clipboard fica guardado na página.
    async def _pela_area_de_transferencia():
        guardados = []
        real = ft.Clipboard.set

        async def set(self, value):
            guardados.append(value)

        ft.Clipboard.set = set
        try:
            page = PaginaFalsa()
            await dlg_mod._copiar(page, "texto do relatório")
            ok(guardados == ["texto do relatório"], "o texto vai para a área de transferência")
            clipboard = page.services[0]
            ok(
                isinstance(clipboard, ft.Clipboard) and page._appfly_clipboard is clipboard,
                "o serviço fica guardado na página",
            )
            await dlg_mod._copiar(page, "de novo")
            ok(
                len(page.services) == 1 and guardados == ["texto do relatório", "de novo"],
                "e é reaproveitado no toque seguinte",
            )
        finally:
            ft.Clipboard.set = real

    asyncio.run(_pela_area_de_transferencia())

    # Sem erros, o diálogo explica; sem on_limpar, não oferece apagar.
    diagnostico.limpar()
    dialog = dlg_mod.open_diagnostico(PaginaFalsa())
    textos = _controles.textos(dialog)
    ok("Nenhum erro registrado desde a última limpeza." in textos, "diz que não há erros")
    ok(not _controles.botao(dialog, "Apagar registros").visible, "sem erros não oferece apagar")


def main():
    return _suitec.main(globals(), limpar=limpar)


if __name__ == "__main__":
    sys.exit(main())
