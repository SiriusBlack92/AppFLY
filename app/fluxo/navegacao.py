"""A pilha de telas, ir/voltar e o botão Voltar do sistema."""

import components.flet_compat  # noqa: F401 — instala os aliases no import
from components.loading import snack_error
from services import diagnostico, session_scope, ui
from services.i18n import t

from fluxo.nomes import NOMES


def montar(ctx):
    """Monta as funções desta parte do app sobre o estado compartilhado `ctx`."""

    # ----------------------------------------------------------
    # Navegação
    # ----------------------------------------------------------
    def _montar_topo() -> bool:
        """Monta a tela do topo da pilha. Devolve False se ela não abriu; a
        pilha não é mexida aqui — quem navegou é quem a restaura."""
        if not ctx.nav_stack:
            ctx.show_login()
            return False
        chave, args = ctx.nav_stack[-1]
        nome = NOMES.get(chave, chave)
        # O contexto é marcado fora do try: no `except` o bloco `with` já
        # saiu, e o registro precisa dizer qual tela estava abrindo.
        marcado = diagnostico.marcar(f"abrir {nome}")
        try:
            with diagnostico.no_contexto(marcado):
                tela = ctx.telas[chave](*args)
        except session_scope.SessionChanged:
            raise
        except Exception as err:
            # A tela não conseguiu ser montada: fica a que estava, o criador é
            # avisado e o Diagnóstico guarda onde foi.
            with diagnostico.no_contexto(marcado):
                diagnostico.erro(err, f"abrir {nome}")
            snack_error(
                ctx.page,
                t(
                    "Não foi possível abrir {nome}. O erro ficou registrado em Conta → Diagnóstico.",
                    nome=nome,
                ),
            )
            return False
        ctx._set(tela, nome)
        return True

    def _navegar(pilha: list) -> None:
        """Troca a pilha pela dada e monta a tela do topo. Se ela não abrir,
        a pilha volta a ser a da tela que continua na frente do criador —
        abrir de novo ou voltar tentam outra vez o mesmo destino."""
        antes = list(ctx.nav_stack)
        ctx.nav_stack[:] = pilha
        if not _montar_topo() and ctx.nav_stack:
            ctx.nav_stack[:] = antes

    @ui.on_page(ctx.page)
    def ir_para(chave, *args, limpar: bool = False):
        """Troca de tela. limpar=True: tela de uma aba da barra inferior."""
        _navegar([(chave, args)] if limpar else ctx.nav_stack + [(chave, args)])

    @ui.on_page(ctx.page)
    def go_back():
        # Com uma tela só na pilha, remonta a que já está (comportamento
        # antigo: nunca a pilha fica vazia por causa de um Voltar).
        _navegar(ctx.nav_stack[:-1] or ctx.nav_stack)

    # ----------------------------------------------------------
    # Botão Voltar do Android (botão ou gesto de voltar)
    # ----------------------------------------------------------
    def _para_onde_voltar(chave=None):
        """O caminho de voltar de uma tela da pilha: a anterior, se houver."""
        if len(ctx.nav_stack) > 1:
            return ctx.go_back
        if chave == "verify":
            # Logo depois de criar a conta não há tela de origem: voltar é o
            # mesmo que “Agora não” (seguir para o painel).
            return ctx._entrar
        return None

    async def _voltar_do_sistema(e):
        """Faz o que a seta do cabeçalho faria nesta tela e responde ao
        sistema: False e o app segue aberto; True e ele vai para segundo
        plano — o caso de não haver para onde voltar (primeira tela, abas,
        bloqueio por digital)."""
        sair = ctx.estado["voltar"] is None
        try:
            if not sair:
                with diagnostico.fazendo("Voltar"):
                    ctx.estado["voltar"]()
        except session_scope.SessionChanged:
            pass  # a conta trocou enquanto voltava: não há o que desfazer
        finally:
            # Sempre responde: o sistema fica à espera desta resposta.
            await e.control.confirm_pop(sair)

    # Sem isto, o sistema fecha o app em qualquer tela — até no meio de um
    # cadastro. Com can_pop=False a view raiz primeiro pergunta ao app
    # (on_confirm_pop) e só age quando o app responde.
    ctx.page.views[0].can_pop = False
    ctx.page.views[0].on_confirm_pop = _voltar_do_sistema

    @ui.on_page(ctx.page)
    def remontar():
        """Remonta a tela do topo (os dados mudaram)."""
        if ctx.nav_stack:
            _montar_topo()

    def _voltar_duas():
        """Depois de excluir no formulário aberto a partir da ficha: salta o
        formulário e o que foi excluído, sem esvaziar a pilha."""
        _navegar(ctx.nav_stack[:-2] or ctx.nav_stack[:-1])

    @ui.on_page(ctx.page)
    def show_home():
        ctx.ir_para("home", limpar=True)

    @ui.on_page(ctx.page)
    def show_aves():
        ctx.ir_para("aves", limpar=True)

    @ui.on_page(ctx.page)
    def show_consulta():
        """Aba Consulta: começa uma consulta nova."""
        ctx.consulta_atual.update(ave=None, modo="TABELA")
        ctx.ir_para("consulta", limpar=True)

    # O que o resto do app chama desta parte.
    ctx._para_onde_voltar = _para_onde_voltar
    ctx._voltar_duas = _voltar_duas
    ctx.go_back = go_back
    ctx.ir_para = ir_para
    ctx.remontar = remontar
    ctx.show_aves = show_aves
    ctx.show_consulta = show_consulta
    ctx.show_home = show_home
