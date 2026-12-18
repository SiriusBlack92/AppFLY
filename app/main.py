# ============================================================
# main.py — Ponto de entrada do AppFLY (Flet 0.86)
# ============================================================
# Navegação no padrão do app modelo: cada tela é uma função-fábrica que
# devolve um controle; `_set` troca o conteúdo da coluna central (largura
# de celular). A pilha guarda (tela, argumentos) do fundo até o topo:
# "voltar" desempilha e remonta a tela de baixo já com dados novos.
#
# Conta e sessão — o app é offline-first: quem já entrou uma vez abre
# direto (sessão salva e cifrada) e a sincronização roda sozinha quando
# há internet. A senha nunca fica guardada no aparelho; a proteção de
# abertura é o bloqueio por digital. A tela de entrada só aparece na
# primeira vez, depois de "Sair", ou quando o servidor encerra a sessão.
#
# Diagnóstico: cada tela aberta e cada ação do criador são anotados em
# services/diagnostico.py; quando algo cai, o registro diz a tela, a
# ação e por onde o erro passou (Conta → Diagnóstico).
#
# O que era tudo dentro desta função mora em fluxo/: cada módulo monta em
# `ctx` (um SimpleNamespace com a página e o estado do app) as funções da sua
# parte, e o main só põe as partes na ordem e dá o arranque.
import os
import threading
from types import SimpleNamespace

import components.flet_compat  # noqa: F401 — instala os aliases no import
import flet as ft
from components import idioma, shell
from config import COLOR_TEXT, COLOR_TEXT_SOFT
from fluxo import base, conta, entrada, navegacao, plantel, sair, sincronizacao, telas
from fluxo.nomes import NOME_ENTRADA  # noqa: F401 — lido pelos testes
from services import biometria, diagnostico, i18n
from services.i18n import t


def _remontar_no_idioma(ctx):
    """Depois de trocar o idioma: a tela aberta de novo, já no idioma novo.

    Toda tela é montada de novo quando abre (as da pilha, por ctx.remontar(); a de entrada
    e a de bloqueio, por quem as abriu). O cabeçalho Online/Offline é repintado também.
    """

    def remontar():
        if ctx.nav_stack:
            ctx.remontar()
        elif ctx.estado.get("refazer_tela"):
            ctx.estado["refazer_tela"]()
        shell.refresh_status()

    return remontar


async def main(page: ft.Page):
    ctx = SimpleNamespace(page=page)
    i18n.carregar_idioma()  # o idioma guardado, antes de qualquer texto ser montado
    base.montar(ctx)
    conta.montar(ctx)
    navegacao.montar(ctx)
    entrada.montar(ctx)
    telas.montar(ctx)
    sincronizacao.montar(ctx)
    plantel.montar(ctx)
    sair.montar(ctx)
    shell.set_nav_callbacks(
        ctx.show_home,
        ctx.show_aves,
        lambda: ctx.ir_para("reproducao", limpar=True),
        ctx.show_consulta,
        ctx.handle_logout,
    )
    shell.set_account_callbacks(
        perfil=lambda: ctx.ir_para("perfil"),
        sincronizar=ctx._sincronizar_agora,
        senha=lambda: ctx.ir_para("senha"),
        excluir=ctx.handle_excluir_conta,
        verificar=lambda: ctx.ir_para("verify"),
        substituidos=lambda: ctx.ir_para("substituidos"),
        recusados=lambda: ctx.ir_para("recusados"),
        bloqueio=ctx.handle_bloqueio,
        diagnostico=ctx.abrir_diagnostico,
    )
    idioma.set_ao_trocar(_remontar_no_idioma(ctx))

    # O diagnóstico entra antes do cofre: um erro ao abrir os dados
    # protegidos também precisa ficar registrado.
    diagnostico.instalar(str(getattr(ctx.page, "platform", "") or ""))
    try:
        from services import device_key

        await device_key.initialize(ctx.page)
    except Exception as err:
        diagnostico.erro(err, "abrir os dados protegidos")
        print(f"[STORAGE] inicialização interrompida: {type(err).__name__}", flush=True)
        ctx._set(
            ft.Container(
                expand=True,
                padding=24,
                alignment=ft.alignment.center,
                content=ft.Column(
                    [
                        ft.Text(
                            t("Não foi possível abrir os dados protegidos deste aparelho."),
                            size=16,
                            weight=ft.FontWeight.BOLD,
                            color=COLOR_TEXT,
                            text_align=ft.TextAlign.CENTER,
                        ),
                        ft.Text(
                            t(
                                "Seus arquivos foram preservados. Reinicie o aplicativo; se persistir, contate o "
                                "suporte.",
                            ),
                            size=13.5,
                            color=COLOR_TEXT_SOFT,
                            text_align=ft.TextAlign.CENTER,
                        ),
                        ft.TextButton(t("Diagnóstico"), on_click=lambda e: ctx.abrir_diagnostico()),
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=14,
                    tight=True,
                ),
            ),
            t("Dados protegidos"),
        )
        return
    diagnostico.carregar()  # cofre aberto: lê os erros de execuções anteriores
    threading.Thread(target=ctx.init_app, daemon=True).start()

    biometria.iniciar(ctx.page)


if __name__ == "__main__":
    # Android: app nativo. Desktop (desenvolvimento): navegador na 8550.
    if os.environ.get("ANDROID_ROOT"):
        ft.run(main, assets_dir="assets")
    else:
        ft.run(main, view=ft.AppView.WEB_BROWSER, port=8550, assets_dir="assets")
