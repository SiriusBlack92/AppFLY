"""Escritas locais do plantel e da reprodução (o envio é agendado em seguida)."""

import components.flet_compat  # noqa: F401 — instala os aliases no import
from components import shell
from components.form import confirmar_acao, leitura_falhou, rodar_acao
from components.loading import snack_success
from config import (
    COLOR_ERROR,
)
from services import app_state, domain
from services.i18n import t


def montar(ctx):
    """Monta as funções desta parte do app sobre o estado compartilhado `ctx`."""

    # ----------------------------------------------------------
    # Plantel: escritas locais (o envio ao servidor é agendado em seguida)
    # ----------------------------------------------------------
    def _agendar_envio():
        app_state.notify("data")
        shell.refresh_status()
        ctx._atualizar_menu()  # as quantidades do menu Conta podem ter mudado
        worker = ctx.estado.get("worker")
        if worker:
            worker.pedir(atraso=0.5)

    def handle_salvar_ave(dados):
        registro = ctx._plantel().salvar_ave(dados)
        _agendar_envio()
        return registro

    def handle_excluir_ave(ave_id):
        ctx._plantel().excluir_ave(ave_id)
        _agendar_envio()

    def _confirmar_excluir_ave(ave):
        """Ave com filhos ou em acasalamento não pode ser excluída: o app
        orienta a registrar a saída, para o pedigree não se perder."""
        try:
            motivo = domain.pode_excluir_ave(ave, ctx._plantel().aves(), ctx._plantel().acasalamentos())
        except Exception as err:
            # Sem o motivo, o diálogo comum segue (a exclusão de verdade
            # reconfere a regra lá dentro); o porquê fica registrado.
            leitura_falhou(err, "conferir a exclusão da ave")
            motivo = ""
        if motivo:
            confirmar_acao(ctx.page, t("Não é possível excluir esta ave"), motivo, [(t("Entendi"), "#E5E7EB", None)])
            return

        def _pronto(_):
            snack_success(ctx.page, t("Ave excluída."))
            ctx.go_back()

        confirmar_acao(
            ctx.page,
            t("Excluir esta ave?"),
            t(
                "A ave some de todos os seus aparelhos. Se ela foi vendida, doada, trocada ou morreu, prefira "
                "registrar a saída: o histórico dela fica guardado.",
            ),
            [
                (t("Cancelar"), "#E5E7EB", None),
                (
                    t("Excluir ave"),
                    COLOR_ERROR,
                    lambda: rodar_acao(
                        ctx.page,
                        None,
                        ctx._na_sessao(ctx.estado["token"], lambda: ctx.handle_excluir_ave(ave["id"])),
                        ao_sucesso=_pronto,
                    ),
                ),
            ],
        )

    def handle_salvar_perfil(dados):
        registro = ctx._plantel().salvar_preferencias(dados)
        ctx._mostrar_nome(registro.get("nome_criador") or (ctx.estado.get("user") or {}).get("name") or "")
        _agendar_envio()
        return registro

    def handle_restaurar(indice):
        ctx._plantel().restaurar_substituido(indice)
        _agendar_envio()

    def handle_descartar_substituido(indice):
        ctx._plantel().descartar_substituido(indice)
        ctx._atualizar_menu()  # a quantidade do menu Conta muda na hora

    def handle_descartar_recusado(chave):
        ctx._plantel().descartar_recusado(chave)
        _agendar_envio()

    # ---- reprodução (o envio ao servidor é agendado como nas aves)
    def handle_salvar_acasalamento(dados):
        registro = ctx._plantel().salvar_acasalamento(dados)
        _agendar_envio()
        return registro

    def handle_excluir_acasalamento(registro_id):
        ctx._plantel().excluir_acasalamento(registro_id)
        _agendar_envio()

    def handle_registrar_filhotes(registro_id, filhotes):
        criadas = ctx._plantel().registrar_filhotes(registro_id, filhotes)
        _agendar_envio()
        return criadas

    # O que o resto do app chama desta parte.
    ctx._confirmar_excluir_ave = _confirmar_excluir_ave
    ctx.handle_descartar_recusado = handle_descartar_recusado
    ctx.handle_descartar_substituido = handle_descartar_substituido
    ctx.handle_excluir_acasalamento = handle_excluir_acasalamento
    ctx.handle_excluir_ave = handle_excluir_ave
    ctx.handle_registrar_filhotes = handle_registrar_filhotes
    ctx.handle_restaurar = handle_restaurar
    ctx.handle_salvar_acasalamento = handle_salvar_acasalamento
    ctx.handle_salvar_ave = handle_salvar_ave
    ctx.handle_salvar_perfil = handle_salvar_perfil
