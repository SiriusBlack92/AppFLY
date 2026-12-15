"""As fábricas: cada tela da conta e os retornos que ela chama."""

from datetime import date

import components.flet_compat  # noqa: F401 — instala os aliases no import
from components.form import acompanhar
from screens.ave_ficha_screen import AveFichaScreen
from screens.ave_form_screen import AveFormScreen
from screens.aves_screen import AvesScreen
from screens.change_password_screen import ChangePasswordScreen
from screens.consulta_screen import ConsultaScreen
from screens.filhotes_screen import FilhotesScreen
from screens.home_screen import HomeScreen
from screens.mating_detail_screen import MatingDetailScreen
from screens.mating_form_screen import MatingFormScreen
from screens.profile_screen import ProfileScreen
from screens.recusados_screen import RecusadosScreen
from screens.reproducao_screen import ReproducaoScreen
from screens.substituidos_screen import SubstituidosScreen
from screens.verify_email_screen import VerifyEmailScreen
from services import domain
from services.pedigree_pdf import gerar as gerar_pedigree_pdf
from services.reproducao_pdf import gerar_ficha as gerar_ficha_anotacoes


def montar(ctx):
    """Monta as funções desta parte do app sobre o estado compartilhado `ctx`."""

    # ----------------------------------------------------------
    # Telas da conta
    # ----------------------------------------------------------
    def _fabricar_perfil():
        token = ctx.estado["token"]
        return ProfileScreen(
            ctx.page,
            ctx._plantel().preferencias(),
            on_salvar=ctx._na_sessao(token, ctx.handle_salvar_perfil),
            on_voltar=ctx.go_back,
        )

    def _fabricar_senha():
        token = ctx.estado["token"]
        return ChangePasswordScreen(
            ctx.page, on_salvar=ctx._na_sessao(token, ctx.handle_salvar_senha), on_voltar=ctx.go_back
        )

    def _fabricar_verify():
        token = ctx.estado["token"]
        return VerifyEmailScreen(
            ctx.page,
            (ctx.estado.get("user") or {}).get("email", ""),
            on_confirmar=ctx._na_sessao(token, ctx.handle_verificar_email),
            on_reenviar=ctx._na_sessao(token, ctx.handle_reenviar_codigo),
            on_depois=ctx._entrar,
        )

    def _fabricar_substituidos():
        token = ctx.estado["token"]
        store = ctx._plantel()
        return SubstituidosScreen(
            ctx.page,
            store.substituidos(),
            obter_ave=store.ave,
            on_restaurar=ctx._na_sessao(token, ctx.handle_restaurar),
            on_descartar=ctx._na_sessao(token, ctx.handle_descartar_substituido),
            on_voltar=ctx.go_back,
        )

    def _fabricar_recusados():
        token = ctx.estado["token"]
        return RecusadosScreen(
            ctx.page,
            ctx._plantel().recusados(),
            on_descartar=ctx._na_sessao(token, ctx.handle_descartar_recusado),
            on_voltar=ctx.go_back,
        )

    def _fabricar_painel():
        return HomeScreen(
            ctx.page,
            ctx._plantel(),
            on_nova_ave=lambda: ctx.ir_para("ave_form", None),
            on_novo_acasalamento=lambda: ctx.ir_para("mating_form", None),
            on_abrir_ave=lambda ave_id: ctx.ir_para("ficha", ave_id),
            on_ver_aves=lambda: ctx.ir_para("aves", limpar=True),
            on_confirmar_email=None if ctx._email_verificado() else lambda: ctx.ir_para("verify"),
        )

    def _fabricar_aves():
        return AvesScreen(
            ctx.page,
            ctx._plantel(),
            on_nova=lambda: ctx.ir_para("ave_form", None),
            on_abrir=lambda ave_id: ctx.ir_para("ficha", ave_id),
        )

    def _fabricar_consulta(ave=None, modo=None):
        """modo: "ARVORE" quando a ficha pede a genealogia da ave. Sem ave na
        pilha (aba Consulta, ou voltar da ficha de um ancestral), vale o que
        a consulta que já estava aberta mostrava."""
        token = ctx.estado["token"]
        store = ctx._plantel()
        if ave is None:
            ave, modo = ctx.consulta_atual["ave"], ctx.consulta_atual["modo"]
        else:
            modo = modo or "TABELA"
        ctx.consulta_atual.update(ave=ave, modo=modo)

        def _pdf(ave_escolhida):
            # Roda na thread da ação (rodar_acao): montar o documento não
            # trava a tela.
            return gerar_pedigree_pdf(ave_escolhida, store.ave, store.preferencias())

        return ConsultaScreen(
            ctx.page,
            store,
            ave_inicial=ave,
            modo_inicial=modo,
            on_abrir_ave=lambda ave_id: ctx.ir_para("ficha", ave_id),
            on_nova=lambda: ctx.ir_para("ave_form", None),
            on_gerar_pdf=ctx._na_sessao(token, _pdf),
            on_consultando=lambda consultada, modo_agora: ctx.consulta_atual.update(ave=consultada, modo=modo_agora),
            # Por cima de outra tela (ficha), há para onde voltar; como
            # aba, a barra inferior já leva a qualquer lugar.
            on_voltar=ctx.go_back if len(ctx.nav_stack) > 1 else None,
        )

    def _fabricar_form_ave(ave=None):
        token = ctx.estado["token"]
        return AveFormScreen(
            ctx.page,
            ave,
            ctx._plantel(),
            date.today().year,
            on_salvar=ctx._na_sessao(token, ctx.handle_salvar_ave),
            on_excluir=ctx._na_sessao(token, ctx.handle_excluir_ave),
            on_excluida=ctx._voltar_duas,
            on_voltar=ctx.go_back,
        )

    def _fabricar_ficha(ave_id):
        token = ctx.estado["token"]
        tela = AveFichaScreen(
            ctx.page,
            ctx._plantel().ave(ave_id),
            ctx._plantel(),
            on_editar=lambda ave: ctx.ir_para("ave_edit", ave),
            on_abrir_ave=lambda outro_id: ctx.ir_para("ficha", outro_id),
            on_excluir=ctx._na_sessao(token, ctx._confirmar_excluir_ave),
            on_consultar=lambda ave: ctx.ir_para("consulta", ave, "ARVORE"),
            on_abrir_acasalamento=lambda registro_id: ctx.ir_para("mating", registro_id),
            on_voltar=ctx.go_back,
        )
        acompanhar(ctx.page, tela, lambda tipo: ctx.remontar())
        return tela

    # ----------------------------------------------------------
    # Reprodução: lista por ano, detalhe, cadastro e filhotes
    # ----------------------------------------------------------
    def _fabricar_reproducao():
        token = ctx.estado["token"]
        store = ctx._plantel()

        def gerar_ficha(ano):
            acasalamentos = domain.acasalamentos_do_ano(store.acasalamentos(), ano)
            return gerar_ficha_anotacoes(acasalamentos, store.ave, store.preferencias(), ano=ano)

        return ReproducaoScreen(
            ctx.page,
            store,
            on_novo=lambda: ctx.ir_para("mating_form", None),
            on_abrir=lambda registro_id: ctx.ir_para("mating", registro_id),
            on_gerar_ficha=ctx._na_sessao(token, gerar_ficha),
        )

    def _fabricar_mating(registro_id):
        token = ctx.estado["token"]
        tela = MatingDetailScreen(
            ctx.page,
            ctx._plantel().acasalamento(registro_id),
            ctx._plantel(),
            on_editar=lambda acasalamento: ctx.ir_para("mating_edit", acasalamento),
            on_abrir_ave=lambda ave_id: ctx.ir_para("ficha", ave_id),
            on_filhotes=lambda acasalamento: ctx.ir_para("filhotes", acasalamento),
            on_excluir=ctx._na_sessao(token, ctx.handle_excluir_acasalamento),
            on_excluida=ctx.go_back,
            on_voltar=ctx.go_back,
        )
        acompanhar(ctx.page, tela, lambda tipo: ctx.remontar())
        return tela

    def _fabricar_form_mating(acasalamento=None):
        token = ctx.estado["token"]
        return MatingFormScreen(
            ctx.page,
            acasalamento,
            ctx._plantel(),
            on_salvar=ctx._na_sessao(token, ctx.handle_salvar_acasalamento),
            on_excluir=ctx._na_sessao(token, ctx.handle_excluir_acasalamento),
            # A edição só se abre por cima do detalhe: excluído, volta à lista.
            on_excluida=ctx._voltar_duas,
            on_voltar=ctx.go_back,
        )

    def _fabricar_filhotes(acasalamento):
        token = ctx.estado["token"]
        return FilhotesScreen(
            ctx.page,
            acasalamento,
            ctx._plantel(),
            on_salvar=ctx._na_sessao(token, ctx.handle_registrar_filhotes),
            on_voltar=ctx.go_back,
        )

    ctx.telas.update(
        home=_fabricar_painel,
        aves=_fabricar_aves,
        reproducao=_fabricar_reproducao,
        consulta=_fabricar_consulta,
        perfil=_fabricar_perfil,
        senha=_fabricar_senha,
        substituidos=_fabricar_substituidos,
        recusados=_fabricar_recusados,
        verify=_fabricar_verify,
        ave_form=_fabricar_form_ave,
        ave_edit=_fabricar_form_ave,
        ficha=_fabricar_ficha,
        mating=_fabricar_mating,
        # A mesma fábrica: recebe o registro na edição e None no cadastro.
        mating_form=_fabricar_form_mating,
        mating_edit=_fabricar_form_mating,
        filhotes=_fabricar_filhotes,
    )
