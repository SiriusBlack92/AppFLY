"""Sair, sincronizar e sair, e excluir a conta."""

import threading

import components.flet_compat  # noqa: F401 — instala os aliases no import
import flet as ft
from components import shell
from components.form import confirmar_acao
from components.loading import snack_error, snack_info
from config import (
    COLOR_ERROR,
    COLOR_SNACK_SUCCESS,
    COLOR_SURFACE,
    COLOR_SURFACE_LIGHT,
    COLOR_TEXT_ON_DARK,
    COLOR_WHITE,
)
from services import app_state, diagnostico, session_scope, ui
from services.api_client import APIError, api, erro_autenticacao_definitivo
from services.i18n import t
from services.sync import sincronizar


def montar(ctx):
    """Monta as funções desta parte do app sobre o estado compartilhado `ctx`."""

    # ----------------------------------------------------------
    # Sair e excluir a conta
    # ----------------------------------------------------------
    def _sair_agora(mensagem=None):
        api.logout()
        ctx._fechar_conta()
        ctx.show_login(mensagem)

    def _sair(mensagem=None):
        def _run():
            _sair_agora(mensagem)

        threading.Thread(target=session_scope.serialized(_run), daemon=True).start()

    def handle_logout(e=None):
        store = ctx._plantel()
        pendentes = store.pendentes() if store else 0
        if not pendentes:
            ctx._sair()
            return
        acoes = [(t("Cancelar"), "#E4E4E7", None), (t("Sair"), COLOR_ERROR, lambda: ctx._sair())]
        if app_state.snapshot()["online"]:
            acoes.insert(1, (t("Sincronizar e sair"), COLOR_SNACK_SUCCESS, _sincronizar_e_sair))
        confirmar_acao(
            ctx.page,
            t("Sair da conta"),
            t(
                "Há {pendentes} alteração(ões) feitas neste aparelho e ainda sem enviar. Elas continuam salvas aqui e "
                "são enviadas quando você entrar de novo.",
                pendentes=pendentes,
            ),
            acoes,
        )

    def _sincronizar_e_sair():
        with diagnostico.fazendo("Sincronizar e sair"):

            def _run():
                try:
                    sincronizar(ctx._plantel())
                except Exception as err:
                    # Sem rede ou sessão encerrada: sair não depende do servidor.
                    diagnostico.erro(err, "sincronizar e sair")
                _sair_agora()

            threading.Thread(target=session_scope.serialized(_run), daemon=True).start()

    def handle_excluir_conta(erro_senha: str = None):
        """Diálogo de exclusão da conta. Ele só fecha quando a senha é
        aceita; a senha errada aparece no próprio campo, sem apagar nada."""
        holder = {}
        f_senha = ft.TextField(
            label=t("Senha da conta"),
            password=True,
            can_reveal_password=True,
            error=erro_senha or None,
            bgcolor=COLOR_SURFACE_LIGHT,
            border_color="#3F3F46",
            focused_border_color="#D4D4D8",
            text_style=ft.TextStyle(color=COLOR_TEXT_ON_DARK),
            border_radius=12,
            content_padding=ft.padding.symmetric(horizontal=14, vertical=14),
        )

        def _fechar():
            if holder["dlg"]:
                ctx.page.close(holder["dlg"])

        def _excluir(e=None):
            senha = f_senha.value or ""
            if not senha:
                f_senha.error = t("Informe sua senha")
                ctx.page.update()
                return
            _fechar()
            snack_info(ctx.page, t("Excluindo a conta..."))

            def _erro(err):
                def _na_tela():
                    if err.campos.get("password"):
                        # Senha errada: o diálogo volta, com o erro no campo.
                        ctx.handle_excluir_conta(err.campos["password"])
                    else:
                        snack_error(ctx.page, err.message)

                return _na_tela

            def _run():
                with diagnostico.fazendo("Excluir conta e dados"):
                    try:
                        api.delete_account(senha)
                    except APIError as err:
                        if erro_autenticacao_definitivo(err):
                            ctx._sessao_expirada()
                        else:
                            ui.post(ctx.page, _erro(err))
                        return
                    except Exception as err:
                        diagnostico.erro(err, "excluir a conta")
                        ui.post(ctx.page, _erro(APIError(t("Não foi possível concluir. Tente novamente."))))
                        return
                    store = ctx._plantel()
                    if store is not None:
                        try:
                            store.apagar_local()
                        except Exception as err:
                            # A conta já foi apagada no servidor; o arquivo local
                            # que sobrou fica registrado para o suporte achar.
                            diagnostico.erro(err, "apagar os dados do aparelho")
                    ctx._fechar_conta()
                    ctx.show_login(t("Conta excluída. Obrigado por usar o AppFLY."))

            threading.Thread(target=session_scope.serialized(_run), daemon=True).start()

        dlg = ft.AlertDialog(
            modal=True,
            title=ft.Text(t("Excluir conta e dados"), color=COLOR_WHITE, weight=ft.FontWeight.BOLD),
            bgcolor=COLOR_SURFACE,
            content=ft.Column(
                [
                    ft.Text(
                        t(
                            "Isto apaga a sua conta e TODOS os dados sincronizados dela no servidor, à vista de todos "
                            "os seus "
                            "aparelhos. Os dados deste aparelho também são removidos. Não tem como desfazer.",
                        ),
                        size=13.5,
                        color="#E4E4E7",
                    ),
                    f_senha,
                ],
                spacing=14,
                tight=True,
            ),
            actions=[
                ft.TextButton(t("Cancelar"), style=ft.ButtonStyle(color="#E4E4E7"), on_click=lambda e: _fechar()),
                ft.TextButton(t("Excluir conta e dados"), style=ft.ButtonStyle(color=COLOR_ERROR), on_click=_excluir),
            ],
        )
        holder["dlg"] = dlg
        ctx.page.open(dlg)

    def handle_bloqueio(ativo: bool):
        ctx.storage.save_bloqueio(ativo)
        shell.set_account_state(bloqueio=ativo)

    # O que o resto do app chama desta parte.
    ctx._sair = _sair
    ctx.handle_bloqueio = handle_bloqueio
    ctx.handle_excluir_conta = handle_excluir_conta
    ctx.handle_logout = handle_logout
