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
import os
import threading
from datetime import date
from importlib import import_module

import flet as ft

# ------------------------------------------------------------
# Compat com a linha antiga do Flet. Os aliases vivem em
# components/flet_compat.py (também usados pelos testes e pelo
# checker de API tools/checa_flet_api.py) — importar já instala.
# ------------------------------------------------------------
import_module("components.flet_compat")

from components import shell
from components.diagnostics_dialog import open_diagnostico
from components.form import acompanhar, rodar_acao
from components.loading import snack_error, snack_info, snack_success
from config import APP_NAME, COLOR_BG, COLOR_PRIMARY, PRIVACY_URL
from screens.ave_ficha_screen import AveFichaScreen
from screens.ave_form_screen import AveFormScreen
from screens.aves_screen import AvesScreen
from screens.change_password_screen import ChangePasswordScreen
from screens.consulta_screen import ConsultaScreen
from screens.filhotes_screen import FilhotesScreen
from screens.home_screen import HomeScreen
from screens.lock_screen import LockScreen
from screens.login_screen import LoginScreen
from screens.mating_detail_screen import MatingDetailScreen
from screens.mating_form_screen import MatingFormScreen
from screens.profile_screen import ProfileScreen
from screens.recover_screen import RecoverScreen
from screens.recusados_screen import RecusadosScreen
from screens.register_screen import RegisterScreen
from screens.reproducao_screen import ReproducaoScreen
from screens.substituidos_screen import SubstituidosScreen
from screens.verify_email_screen import VerifyEmailScreen
from services import app_state, biometria, diagnostico, domain, session_scope, ui
from services.api_client import APIError, api, erro_autenticacao_definitivo
from services.plantel_store import PlantelStore
from services.pedigree_pdf import gerar as gerar_pedigree_pdf
from services.reproducao_pdf import gerar_ficha as gerar_ficha_anotacoes
from services.storage import SessionStorage
from services.sync import sincronizar
from services.sync_worker import SyncWorker

# Nome de cada tela (chave da navegação → o que se mostra ao criador).
# É o "onde" do diagnóstico quando algo cai. O Diagnóstico em si é um
# diálogo (components/diagnostics_dialog.py), não uma tela da pilha.
NOMES = {
    "home": "Painel", "aves": "Aves", "reproducao": "Reprodução",
    "consulta": "Consulta", "perfil": "Perfil do criador",
    "senha": "Alterar senha", "substituidos": "Alterações substituídas",
    "recusados": "Registros não aceitos", "verify": "Verificar e-mail",
    "ave_form": "Cadastro de ave", "ave_edit": "Editar ave", "ficha": "Ficha da ave",
    "mating_form": "Cadastro de acasalamento", "mating_edit": "Editar acasalamento",
    "mating": "Acasalamento", "filhotes": "Registrar filhotes",
}
NOME_ENTRADA = "Entrada"


async def main(page: ft.Page):
    ui.install(page)
    # ----------------------------------------------------------
    # Configuração da página (mobile-first)
    # ----------------------------------------------------------
    page.title = APP_NAME
    page.theme_mode = ft.ThemeMode.LIGHT
    page.bgcolor = COLOR_BG
    page.padding = 0
    page.spacing = 0

    page.theme = ft.Theme(
        color_scheme_seed=COLOR_PRIMARY,
        use_material3=True,
        font_family="Roboto",
    )

    # Componentes nativos (calendário, seleção de texto) em português.
    page.locale_configuration = ft.LocaleConfiguration(
        supported_locales=[ft.Locale("pt", "BR"), ft.Locale("en", "US")],
        current_locale=ft.Locale("pt", "BR"),
    )

    page.window.width = 390
    page.window.height = 844
    page.scroll = None

    # ----------------------------------------------------------
    # Estado global
    # ----------------------------------------------------------
    storage = SessionStorage(page)
    # A conta aberta agora. `token` é a geração da sessão: tarefas de uma
    # conta que já fechou não tocam a conta seguinte. `voltar` é o que o
    # botão Voltar do sistema faz na tela aberta (None: o app sai de cena).
    estado = {"user": {}, "store": None, "worker": None, "token": None,
              "bloqueado": False, "voltar": None}
    # Pilha de navegação: [(chave, argumentos)]; a última é a tela atual.
    nav_stack = []
    # O que a Consulta está mostrando. Ao voltar da ficha de um ancestral,
    # o criador encontra o mesmo pedigree (a pilha só guarda a chave da aba).
    consulta_atual = {"ave": None, "modo": "TABELA"}
    # chave → função que monta a tela (registradas mais abaixo).
    telas = {}

    main_container = ft.Container(expand=True)
    page.add(main_container)

    # Um toque cujo erro ninguém tratou: o Flet mostra o próprio aviso de
    # erro; aqui o erro fica registrado com a tela e a ação daquele momento.
    try:
        sessao_flet = page.session
        if not getattr(sessao_flet, "_appfly_diagnostico", False):
            _erro_do_flet = sessao_flet.error

            def _error_com_registro(mensagem, _depois=_erro_do_flet):
                diagnostico.texto(mensagem, "toque")
                _depois(mensagem)

            sessao_flet.error = _error_com_registro
            sessao_flet._appfly_diagnostico = True
    except Exception:
        pass   # página sem sessão (testes): o erro segue o caminho normal

    # ----------------------------------------------------------
    # Helpers
    # ----------------------------------------------------------
    def _na_sessao(token, fn):
        """Versão de fn que só roda se a conta for a mesma de quando a
        tela foi montada (senão levanta SessionChanged e nada acontece)."""
        def run(*args, **kwargs):
            with session_scope.scope(token):
                return fn(*args, **kwargs)
        return run

    def _plantel():
        return estado.get("store")

    def _email_verificado() -> bool:
        return bool((estado.get("user") or {}).get("email_verified"))

    def _mostrar_nome(nome: str):
        email = (estado.get("user") or {}).get("email") or ""
        shell.set_session(nome or (email.split("@")[0] if email else ""))

    # Marcador de “o Voltar desta tela é o da pilha” (o que a seta faz).
    _DA_PILHA = object()

    @ui.on_page(page)
    def _set(content, nome: str = None, voltar=_DA_PILHA):
        session_scope.check()
        old = getattr(page, "_appfly_screen_cleanup", None)
        if old:
            old()
        page._appfly_screen_cleanup = getattr(content, "cancel_load", None)
        # Coluna centralizada com largura de celular: evita o app esticar
        # em telas de desktop e mantém as proporções do layout mobile.
        largura = min(420, (page.width or 420))
        main_container.content = ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=0,
            controls=[ft.Container(width=largura, expand=True, content=content)],
        )
        page.update()
        # O nome da tela aberta agora: é o "onde" do diagnóstico.
        page._appfly_tela = nome or type(content).__name__
        diagnostico.tela(page._appfly_tela)
        print(f"[NAV] tela: {page._appfly_tela}", flush=True)
        # O que o botão Voltar do sistema faz daqui: o mesmo que a seta do
        # cabeçalho (a pilha diz), salvo se a tela indicou outro caminho.
        if voltar is _DA_PILHA:
            voltar = _para_onde_voltar(nav_stack[-1][0] if nav_stack else None)
        estado["voltar"] = voltar

    def _confirmar(titulo: str, texto: str, acoes, conteudo=None):
        """Diálogo de confirmação. acoes: [(rótulo, cor, callback)]; o
        callback None só fecha."""
        dlg_holder = {}

        def _botao(rotulo, cor, callback):
            def _run(e):
                page.close(dlg_holder["dlg"])
                if callback:
                    # O que o criador respondeu fica no diagnóstico se cair.
                    with diagnostico.fazendo(rotulo):
                        callback()
            return ft.TextButton(rotulo, style=ft.ButtonStyle(color=cor), on_click=_run)

        corpo = [ft.Text(texto, size=13.5, color="#E5E7EB")]
        if conteudo is not None:
            corpo.append(conteudo)
        dlg = ft.AlertDialog(
            modal=True,
            title=ft.Text(titulo, color="#FFFFFF", weight=ft.FontWeight.BOLD),
            bgcolor="#1F2937",
            content=ft.Column(corpo, spacing=14, tight=True),
            actions=[_botao(*acao) for acao in acoes],
        )
        dlg_holder["dlg"] = dlg
        page.open(dlg)

    # ----------------------------------------------------------
    # Abrir e fechar a conta (sempre serializado, fora da thread da tela)
    # ----------------------------------------------------------
    def _guardar_tokens(access, refresh):
        """O refresh troca a cada uso: o par novo precisa ir para o arquivo
        na hora, senão a sessão morre quando o access expirar."""
        storage.save_tokens(access, refresh)

    def _abrir_conta(user: dict, access: str, refresh: str):
        user = dict(user, email=str(user.get("email") or "").lower())
        session_scope.activate(session_scope.owner_id(user["email"]))
        token = session_scope.snapshot()
        estado.update(user=user, token=token)
        api.set_tokens(access, refresh)
        storage.save_session(user, access, refresh)
        api.ao_renovar = session_scope.bind_task(_guardar_tokens)
        _mostrar_nome(user.get("name") or "")
        shell.set_account_email(user["email"])
        shell.set_account_state(
            email_verificado=bool(user.get("email_verified")),
            bloqueio=storage.bloqueio_digital(), substituidos=0, recusados=0)
        store = PlantelStore()
        store.carregar()
        estado["store"] = store
        app_state.reset()
        app_state.set_status(pending=store.pendentes())
        return token

    def _fechar_conta():
        """Fecha a conta neste aparelho. O plantel local fica guardado para
        a próxima entrada na mesma conta."""
        worker = estado.get("worker")
        if worker:
            worker.parar()
        estado.update(worker=None, store=None, token=None, user={}, bloqueado=False)
        api.ao_renovar = None
        api.clear_tokens()
        storage.clear_all()
        shell.set_account_email("")
        session_scope.invalidate()
        app_state.reset()
        nav_stack.clear()
        consulta_atual.update(ave=None, modo="TABELA")

    # ----------------------------------------------------------
    # Navegação
    # ----------------------------------------------------------
    def _montar_topo() -> bool:
        """Monta a tela do topo da pilha. Devolve False se ela não abriu; a
        pilha não é mexida aqui — quem navegou é quem a restaura."""
        if not nav_stack:
            show_login()
            return False
        chave, args = nav_stack[-1]
        nome = NOMES.get(chave, chave)
        # O contexto é marcado fora do try: no `except` o bloco `with` já
        # saiu, e o registro precisa dizer qual tela estava abrindo.
        marcado = diagnostico.marcar(f"abrir {nome}")
        try:
            with diagnostico.no_contexto(marcado):
                tela = telas[chave](*args)
        except session_scope.SessionChanged:
            raise
        except Exception as err:
            # A tela não conseguiu ser montada: fica a que estava, o criador é
            # avisado e o Diagnóstico guarda onde foi.
            with diagnostico.no_contexto(marcado):
                diagnostico.erro(err, f"abrir {nome}")
            snack_error(page, f"Não foi possível abrir {nome}. "
                              "O erro ficou registrado em Conta → Diagnóstico.")
            return False
        _set(tela, nome)
        return True

    def _navegar(pilha: list) -> None:
        """Troca a pilha pela dada e monta a tela do topo. Se ela não abrir,
        a pilha volta a ser a da tela que continua na frente do criador —
        abrir de novo ou voltar tentam outra vez o mesmo destino."""
        antes = list(nav_stack)
        nav_stack[:] = pilha
        if not _montar_topo() and nav_stack:
            nav_stack[:] = antes

    @ui.on_page(page)
    def ir_para(chave, *args, limpar: bool = False):
        """Troca de tela. limpar=True: tela de uma aba da barra inferior."""
        _navegar([(chave, args)] if limpar else nav_stack + [(chave, args)])

    @ui.on_page(page)
    def go_back():
        # Com uma tela só na pilha, remonta a que já está (comportamento
        # antigo: nunca a pilha fica vazia por causa de um Voltar).
        _navegar(nav_stack[:-1] or nav_stack)

    # ----------------------------------------------------------
    # Botão Voltar do Android (botão ou gesto de voltar)
    # ----------------------------------------------------------
    def _para_onde_voltar(chave=None):
        """O caminho de voltar de uma tela da pilha: a anterior, se houver."""
        if len(nav_stack) > 1:
            return go_back
        if chave == "verify":
            # Logo depois de criar a conta não há tela de origem: voltar é o
            # mesmo que “Agora não” (seguir para o painel).
            return _entrar
        return None

    async def _voltar_do_sistema(e):
        """Faz o que a seta do cabeçalho faria nesta tela e responde ao
        sistema: False e o app segue aberto; True e ele vai para segundo
        plano — o caso de não haver para onde voltar (primeira tela, abas,
        bloqueio por digital)."""
        sair = estado["voltar"] is None
        try:
            if not sair:
                with diagnostico.fazendo("Voltar"):
                    estado["voltar"]()
        except session_scope.SessionChanged:
            pass   # a conta trocou enquanto voltava: não há o que desfazer
        finally:
            # Sempre responde: o sistema fica à espera desta resposta.
            await e.control.confirm_pop(sair)

    # Sem isto, o sistema fecha o app em qualquer tela — até no meio de um
    # cadastro. Com can_pop=False a view raiz primeiro pergunta ao app
    # (on_confirm_pop) e só age quando o app responde.
    page.views[0].can_pop = False
    page.views[0].on_confirm_pop = _voltar_do_sistema

    @ui.on_page(page)
    def remontar():
        """Remonta a tela do topo (os dados mudaram)."""
        if nav_stack:
            _montar_topo()

    def _voltar_duas():
        """Depois de excluir no formulário aberto a partir da ficha: salta o
        formulário e o que foi excluído, sem esvaziar a pilha."""
        _navegar(nav_stack[:-2] or nav_stack[:-1])

    @ui.on_page(page)
    def show_home():
        ir_para("home", limpar=True)

    @ui.on_page(page)
    def show_aves():
        ir_para("aves", limpar=True)

    @ui.on_page(page)
    def show_consulta():
        """Aba Consulta: começa uma consulta nova."""
        consulta_atual.update(ave=None, modo="TABELA")
        ir_para("consulta", limpar=True)

    # ----------------------------------------------------------
    # Telas sem conta
    # ----------------------------------------------------------
    @ui.on_page(page)
    def abrir_diagnostico():
        """Diálogo do Diagnóstico: abre com ou sem conta, sem trocar de tela."""
        open_diagnostico(page)

    @ui.on_page(page)
    def show_login(mensagem=None):
        nav_stack.clear()
        _set(LoginScreen(
            page, on_login=handle_login, on_register=show_register,
            on_recover=show_recover, on_privacidade=handle_privacidade,
            mensagem=mensagem, email_inicial=storage.load_remembered_email(),
            on_diagnostico=abrir_diagnostico),
            NOME_ENTRADA)

    @ui.on_page(page)
    def show_register():
        nav_stack.clear()
        _set(RegisterScreen(
            page, on_register=handle_register, on_voltar=show_login,
            on_privacidade=handle_privacidade,
            email_inicial=storage.load_remembered_email()), "Criar conta",
            voltar=show_login)

    @ui.on_page(page)
    def show_recover():
        nav_stack.clear()
        _set(RecoverScreen(
            page, on_pedir=handle_pedir_codigo, on_redefinir=handle_redefinir,
            on_voltar=show_login, email_inicial=storage.load_remembered_email()),
            "Recuperar senha", voltar=show_login)

    def handle_privacidade():
        shell.abrir_url(page, PRIVACY_URL)

    # ----------------------------------------------------------
    # Telas da conta
    # ----------------------------------------------------------
    def _fabricar_perfil():
        token = estado["token"]
        return ProfileScreen(
            page, _plantel().preferencias(),
            on_salvar=_na_sessao(token, handle_salvar_perfil), on_voltar=go_back)

    def _fabricar_senha():
        token = estado["token"]
        return ChangePasswordScreen(
            page, on_salvar=_na_sessao(token, handle_salvar_senha), on_voltar=go_back)

    def _fabricar_verify():
        token = estado["token"]
        return VerifyEmailScreen(
            page, (estado.get("user") or {}).get("email", ""),
            on_confirmar=_na_sessao(token, handle_verificar_email),
            on_reenviar=_na_sessao(token, handle_reenviar_codigo),
            on_depois=_entrar)

    def _fabricar_substituidos():
        token = estado["token"]
        store = _plantel()
        return SubstituidosScreen(
            page, store.substituidos(), obter_ave=store.ave,
            on_restaurar=_na_sessao(token, handle_restaurar),
            on_descartar=_na_sessao(token, handle_descartar_substituido),
            on_voltar=go_back)

    def _fabricar_recusados():
        token = estado["token"]
        return RecusadosScreen(
            page, _plantel().recusados(),
            on_descartar=_na_sessao(token, handle_descartar_recusado), on_voltar=go_back)

    def _fabricar_painel():
        return HomeScreen(
            page, _plantel(),
            on_nova_ave=lambda: ir_para("ave_form", None),
            on_novo_acasalamento=lambda: ir_para("mating_form", None),
            on_abrir_ave=lambda ave_id: ir_para("ficha", ave_id),
            on_ver_aves=lambda: ir_para("aves", limpar=True),
            on_confirmar_email=None if _email_verificado() else lambda: ir_para("verify"))

    def _fabricar_aves():
        return AvesScreen(
            page, _plantel(),
            on_nova=lambda: ir_para("ave_form", None),
            on_abrir=lambda ave_id: ir_para("ficha", ave_id))

    def _fabricar_consulta(ave=None, modo=None):
        """modo: "ARVORE" quando a ficha pede a genealogia da ave. Sem ave na
        pilha (aba Consulta, ou voltar da ficha de um ancestral), vale o que
        a consulta que já estava aberta mostrava."""
        token = estado["token"]
        store = _plantel()
        if ave is None:
            ave, modo = consulta_atual["ave"], consulta_atual["modo"]
        else:
            modo = modo or "TABELA"
        consulta_atual.update(ave=ave, modo=modo)

        def _pdf(ave_escolhida):
            # Roda na thread da ação (rodar_acao): montar o documento não
            # trava a tela.
            return gerar_pedigree_pdf(ave_escolhida, store.ave, store.preferencias())

        return ConsultaScreen(
            page, store, ave_inicial=ave, modo_inicial=modo,
            on_abrir_ave=lambda ave_id: ir_para("ficha", ave_id),
            on_nova=lambda: ir_para("ave_form", None),
            on_gerar_pdf=_na_sessao(token, _pdf),
            on_consultando=lambda consultada, modo_agora:
                consulta_atual.update(ave=consultada, modo=modo_agora),
            # Por cima de outra tela (ficha), há para onde voltar; como
            # aba, a barra inferior já leva a qualquer lugar.
            on_voltar=go_back if len(nav_stack) > 1 else None)

    def _fabricar_form_ave(ave=None):
        token = estado["token"]
        return AveFormScreen(
            page, ave, _plantel(), date.today().year,
            on_salvar=_na_sessao(token, handle_salvar_ave),
            on_excluir=_na_sessao(token, handle_excluir_ave),
            on_excluida=_voltar_duas, on_voltar=go_back)

    def _fabricar_ficha(ave_id):
        token = estado["token"]
        tela = AveFichaScreen(
            page, _plantel().ave(ave_id), _plantel(),
            on_editar=lambda ave: ir_para("ave_edit", ave),
            on_abrir_ave=lambda outro_id: ir_para("ficha", outro_id),
            on_excluir=_na_sessao(token, _confirmar_excluir_ave),
            on_consultar=lambda ave: ir_para("consulta", ave, "ARVORE"),
            on_abrir_acasalamento=lambda registro_id: ir_para("mating", registro_id),
            on_voltar=go_back)
        acompanhar(page, tela, lambda tipo: remontar())
        return tela

    # ----------------------------------------------------------
    # Reprodução: lista por ano, detalhe, cadastro e filhotes
    # ----------------------------------------------------------
    def _fabricar_reproducao():
        token = estado["token"]
        store = _plantel()

        def gerar_ficha(ano):
            acasalamentos = domain.acasalamentos_do_ano(store.acasalamentos(), ano)
            return gerar_ficha_anotacoes(acasalamentos, store.ave, store.preferencias(),
                                         ano=ano)

        return ReproducaoScreen(
            page, store,
            on_novo=lambda: ir_para("mating_form", None),
            on_abrir=lambda registro_id: ir_para("mating", registro_id),
            on_gerar_ficha=_na_sessao(token, gerar_ficha))

    def _fabricar_mating(registro_id):
        token = estado["token"]
        tela = MatingDetailScreen(
            page, _plantel().acasalamento(registro_id), _plantel(),
            on_editar=lambda acasalamento: ir_para("mating_edit", acasalamento),
            on_abrir_ave=lambda ave_id: ir_para("ficha", ave_id),
            on_filhotes=lambda acasalamento: ir_para("filhotes", acasalamento),
            on_excluir=_na_sessao(token, handle_excluir_acasalamento),
            on_excluida=go_back, on_voltar=go_back)
        acompanhar(page, tela, lambda tipo: remontar())
        return tela

    def _fabricar_form_mating(acasalamento=None):
        token = estado["token"]
        return MatingFormScreen(
            page, acasalamento, _plantel(),
            on_salvar=_na_sessao(token, handle_salvar_acasalamento),
            on_excluir=_na_sessao(token, handle_excluir_acasalamento),
            # A edição só se abre por cima do detalhe: excluído, volta à lista.
            on_excluida=_voltar_duas, on_voltar=go_back)

    def _fabricar_filhotes(acasalamento):
        token = estado["token"]
        return FilhotesScreen(
            page, acasalamento, _plantel(),
            on_salvar=_na_sessao(token, handle_registrar_filhotes), on_voltar=go_back)

    telas.update(
        home=_fabricar_painel,
        aves=_fabricar_aves,
        reproducao=_fabricar_reproducao,
        consulta=_fabricar_consulta,
        perfil=_fabricar_perfil, senha=_fabricar_senha,
        substituidos=_fabricar_substituidos, recusados=_fabricar_recusados,
        verify=_fabricar_verify,
        ave_form=_fabricar_form_ave, ave_edit=_fabricar_form_ave, ficha=_fabricar_ficha,
        mating=_fabricar_mating,
        # A mesma fábrica: recebe o registro na edição e None no cadastro.
        mating_form=_fabricar_form_mating, mating_edit=_fabricar_form_mating,
        filhotes=_fabricar_filhotes,
    )

    # ----------------------------------------------------------
    # Sincronização
    # ----------------------------------------------------------
    def _atualizar_menu():
        store = _plantel()
        if store is None:
            return
        try:
            shell.set_account_state(substituidos=len(store.substituidos()),
                                    recusados=len(store.bloqueados()))
        except session_scope.SessionChanged:
            pass
        shell.refresh_status()

    def _fim_da_sincronizacao(resultado, manual):
        """Chamado na thread do worker: leva o resultado para a tela."""
        token = estado["token"]

        def _na_tela():
            _atualizar_menu()
            if isinstance(resultado, Exception):
                if erro_autenticacao_definitivo(resultado):
                    _sessao_expirada()
                else:
                    # Erro que não era de sessão nem de rede: fica registrado.
                    diagnostico.erro(resultado, "sincronização")
                    if manual:
                        snack_error(page, resultado.message)
                return
            if not manual:
                return
            if resultado.erro:
                snack_error(page, resultado.erro.message)
            elif resultado.bloqueados:
                snack_info(page, f"Sincronizado, mas {resultado.bloqueados} "
                                 "registro(s) não foram aceitos. Veja em Conta.")
            else:
                snack_success(page, "Tudo sincronizado.")

        ui.post(page, _na_tela, active=lambda: session_scope.valid(token))

    def _ligar_worker():
        store = _plantel()
        worker = estado.get("worker")
        if worker and worker.ativo:
            return worker
        acao = session_scope.bind_task(lambda: sincronizar(store))
        worker = SyncWorker(
            acao, ao_terminar=_fim_da_sincronizacao,
            em_uso=lambda: bool(getattr(page, "app_visible", True)))
        estado["worker"] = worker
        worker.iniciar()
        # O chip Online/Offline do cabeçalho repinta quando a conectividade
        # muda — inclusive quando a sincronização em segundo plano percebe.
        app_state.subscribe(lambda tipo: shell.refresh_status() if tipo == "status" else None)
        return worker

    def _sincronizar_agora():
        """Menu Conta → Sincronizar agora: o resultado aparece como aviso."""
        worker = estado.get("worker")
        if not worker or not worker.pedir(manual=True):
            snack_info(page, "A sincronização começa sozinha em instantes.")

    def _entrar():
        """Abre o painel (conta já desbloqueada) e liga a sincronização."""
        estado["bloqueado"] = False
        worker = _ligar_worker()
        show_home()
        worker.pedir(atraso=1.0)

    def _entrar_pela_thread(token):
        def _abrir():
            _entrar()
        ui.post(page, _abrir, active=lambda: session_scope.valid(token))

    def _sessao_expirada():
        """O servidor encerrou a sessão (senha redefinida em outro aparelho,
        conta excluída, muito tempo sem entrar). Os dados deste aparelho
        ficam; basta entrar de novo."""
        _sair("A sessão foi encerrada. Entre novamente para continuar "
              "usando este aparelho.")

    def _ao_mudar_foco(e):
        # Voltando para o app: confere o servidor em seguida.
        if (e.state == ft.AppLifecycleState.RESUME and estado.get("worker")
                and not estado["bloqueado"]):
            estado["worker"].pedir(atraso=0.5)

    page.on_app_lifecycle_state_change = _ao_mudar_foco

    def _ao_desconectar(e=None):
        """A sessão desta página terminou (janela fechada, sessão expirada):
        a sincronização em segundo plano desta conta para com ela."""
        worker = estado.get("worker")
        if worker:
            worker.parar()

    page.on_disconnect = _ao_desconectar
    page.on_close = _ao_desconectar

    # ----------------------------------------------------------
    # Entrada, cadastro e recuperação (rodam na thread de rede)
    # ----------------------------------------------------------
    def _concluir_entrada(dados: dict, verificar_email: bool = False):
        user = dict(dados.get("user") or {})
        if not user.get("email"):
            raise APIError("O servidor não devolveu os dados da conta. "
                           "Tente novamente.")
        storage.save_remembered_email(str(user["email"]).lower())
        token = session_scope.serialized(lambda: _abrir_conta(
            user, dados.get("access"), dados.get("refresh")))()
        if verificar_email:
            ir_para("verify", limpar=True)
        else:
            _entrar_pela_thread(token)

    def handle_login(email, senha):
        """Autentica no servidor e abre a conta (thread própria)."""
        dados = api.login(email.strip().lower(), senha)
        return _concluir_entrada(dados)

    def handle_register(nome, email, senha):
        dados = api.register(nome, email.strip().lower(), senha)
        return _concluir_entrada(dados, verificar_email=True)

    def handle_pedir_codigo(email):
        api.forgot_password(email.strip().lower())

    def handle_redefinir(email, codigo, nova):
        api.reset_password(email.strip().lower(), codigo, nova)

    def handle_verificar_email(codigo):
        api.verify_email(codigo)
        user = dict(estado.get("user") or {}, email_verified=True)
        estado["user"] = user
        storage.save_session(user, *api.get_tokens())
        shell.set_account_state(email_verificado=True)
        _entrar_pela_thread(session_scope.snapshot())

    def handle_reenviar_codigo():
        api.resend_code()

    def handle_salvar_senha(atual, nova):
        api.change_password(atual, nova)

    # ----------------------------------------------------------
    # Plantel: escritas locais (o envio ao servidor é agendado em seguida)
    # ----------------------------------------------------------
    def _agendar_envio():
        app_state.notify("data")
        shell.refresh_status()
        _atualizar_menu()      # as quantidades do menu Conta podem ter mudado
        worker = estado.get("worker")
        if worker:
            worker.pedir(atraso=0.5)

    def handle_salvar_ave(dados):
        registro = _plantel().salvar_ave(dados)
        _agendar_envio()
        return registro

    def handle_excluir_ave(ave_id):
        _plantel().excluir_ave(ave_id)
        _agendar_envio()

    def _confirmar_excluir_ave(ave):
        """Ave com filhos ou em acasalamento não pode ser excluída: o app
        orienta a registrar a saída, para o pedigree não se perder."""
        try:
            motivo = domain.pode_excluir_ave(ave, _plantel().aves(), _plantel().acasalamentos())
        except Exception:
            motivo = ""
        if motivo:
            _confirmar("Não é possível excluir esta ave", motivo,
                       [("Entendi", "#E5E7EB", None)])
            return

        def _pronto(_):
            snack_success(page, "Ave excluída.")
            go_back()

        _confirmar(
            "Excluir esta ave?",
            "A ave some de todos os seus aparelhos. Se ela foi vendida, doada, trocada "
            "ou morreu, prefira registrar a saída: o histórico dela fica guardado.",
            [("Cancelar", "#E5E7EB", None),
             ("Excluir ave", "#EF4444", lambda: rodar_acao(
                 page, None,
                 _na_sessao(estado["token"], lambda: handle_excluir_ave(ave["id"])),
                 ao_sucesso=_pronto))])

    def handle_salvar_perfil(dados):
        registro = _plantel().salvar_preferencias(dados)
        _mostrar_nome(registro.get("nome_criador") or (estado.get("user") or {}).get("name") or "")
        _agendar_envio()
        return registro

    def handle_restaurar(indice):
        _plantel().restaurar_substituido(indice)
        _agendar_envio()

    def handle_descartar_substituido(indice):
        _plantel().descartar_substituido(indice)
        _atualizar_menu()      # a quantidade do menu Conta muda na hora

    def handle_descartar_recusado(chave):
        _plantel().descartar_recusado(chave)
        _agendar_envio()

    # ---- reprodução (o envio ao servidor é agendado como nas aves)
    def handle_salvar_acasalamento(dados):
        registro = _plantel().salvar_acasalamento(dados)
        _agendar_envio()
        return registro

    def handle_excluir_acasalamento(registro_id):
        _plantel().excluir_acasalamento(registro_id)
        _agendar_envio()

    def handle_registrar_filhotes(registro_id, filhotes):
        criadas = _plantel().registrar_filhotes(registro_id, filhotes)
        _agendar_envio()
        return criadas

    # ----------------------------------------------------------
    # Sair e excluir a conta
    # ----------------------------------------------------------
    def _sair_agora(mensagem=None):
        api.logout()
        _fechar_conta()
        show_login(mensagem)

    def _sair(mensagem=None):
        def _run():
            _sair_agora(mensagem)
        threading.Thread(target=session_scope.serialized(_run), daemon=True).start()

    def handle_logout(e=None):
        store = _plantel()
        pendentes = store.pendentes() if store else 0
        if not pendentes:
            _sair()
            return
        acoes = [("Cancelar", "#E5E7EB", None), ("Sair", "#EF4444", lambda: _sair())]
        if app_state.snapshot()["online"]:
            acoes.insert(1, ("Sincronizar e sair", "#43A047", _sincronizar_e_sair))
        _confirmar(
            "Sair da conta",
            f"Há {pendentes} alteração(ões) feitas neste aparelho e ainda sem enviar. "
            "Elas continuam salvas aqui e são enviadas quando você entrar de novo.",
            acoes)

    def _sincronizar_e_sair():
        with diagnostico.fazendo("Sincronizar e sair"):
            def _run():
                try:
                    sincronizar(_plantel())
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
            label="Senha da conta", password=True, can_reveal_password=True,
            error=erro_senha or None,
            bgcolor="#374151", border_color="#4B5563", focused_border_color="#A78BFA",
            text_style=ft.TextStyle(color="#F3F4F6"),
            border_radius=12,
            content_padding=ft.padding.symmetric(horizontal=14, vertical=14))

        def _fechar():
            if holder["dlg"]:
                page.close(holder["dlg"])

        def _excluir(e=None):
            senha = f_senha.value or ""
            if not senha:
                f_senha.error = "Informe sua senha"
                page.update()
                return
            _fechar()
            snack_info(page, "Excluindo a conta...")

            def _erro(err):
                def _na_tela():
                    if err.campos.get("password"):
                        # Senha errada: o diálogo volta, com o erro no campo.
                        handle_excluir_conta(err.campos["password"])
                    else:
                        snack_error(page, err.message)
                return _na_tela

            def _run():
                with diagnostico.fazendo("Excluir conta e dados"):
                    try:
                        api.delete_account(senha)
                    except APIError as err:
                        if erro_autenticacao_definitivo(err):
                            _sessao_expirada()
                        else:
                            ui.post(page, _erro(err))
                        return
                    except Exception as err:
                        diagnostico.erro(err, "excluir a conta")
                        ui.post(page, _erro(APIError("Não foi possível concluir. Tente novamente.")))
                        return
                    store = _plantel()
                    if store is not None:
                        try:
                            store.apagar_local()
                        except Exception as err:
                            # A conta já foi apagada no servidor; o arquivo local
                            # que sobrou fica registrado para o suporte achar.
                            diagnostico.erro(err, "apagar os dados do aparelho")
                    _fechar_conta()
                    show_login("Conta excluída. Obrigado por usar o AppFLY.")
            threading.Thread(target=session_scope.serialized(_run), daemon=True).start()

        dlg = ft.AlertDialog(
            modal=True,
            title=ft.Text("Excluir conta e dados", color="#FFFFFF",
                          weight=ft.FontWeight.BOLD),
            bgcolor="#1F2937",
            content=ft.Column(
                [ft.Text(
                    "Isto apaga a sua conta e TODOS os dados sincronizados dela no "
                    "servidor, à vista de todos os seus aparelhos. Os dados deste "
                    "aparelho também são removidos. Não tem como desfazer.",
                    size=13.5, color="#E5E7EB"),
                 f_senha],
                spacing=14, tight=True),
            actions=[
                ft.TextButton("Cancelar", style=ft.ButtonStyle(color="#E5E7EB"),
                              on_click=lambda e: _fechar()),
                ft.TextButton("Excluir conta e dados",
                              style=ft.ButtonStyle(color="#EF4444"), on_click=_excluir),
            ],
        )
        holder["dlg"] = dlg
        page.open(dlg)

    def handle_bloqueio(ativo: bool):
        storage.save_bloqueio(ativo)
        shell.set_account_state(bloqueio=ativo)

    # ----------------------------------------------------------
    # Inicialização: sessão salva abre direto; senão, tela de entrada
    # ----------------------------------------------------------
    @ui.on_page(page)
    def _mostrar_bloqueio(token):
        estado["bloqueado"] = True
        nav_stack.clear()
        _set(LockScreen(
            page,
            on_desbloquear=lambda: _desbloquear(token),
            on_usar_senha=lambda: _sair()), "Bloqueio")

    @ui.on_page(page)
    def _desbloquear(token):
        if session_scope.valid(token):
            _entrar()

    def init_app():
        salva = storage.load_session()
        if not salva:
            show_login()
            return
        token = session_scope.serialized(lambda: _abrir_conta(
            salva["user"], salva["access"], salva["refresh"]))()
        if storage.bloqueio_digital() and biometria.disponivel():
            ui.post(page, _mostrar_bloqueio, token,
                    active=lambda: session_scope.valid(token))
        else:
            ui.post(page, _desbloquear, token,
                    active=lambda: session_scope.valid(token))

    shell.set_nav_callbacks(show_home, show_aves,
                            lambda: ir_para("reproducao", limpar=True),
                            show_consulta, handle_logout)
    shell.set_account_callbacks(
        perfil=lambda: ir_para("perfil"), sincronizar=_sincronizar_agora,
        senha=lambda: ir_para("senha"), excluir=handle_excluir_conta,
        verificar=lambda: ir_para("verify"), substituidos=lambda: ir_para("substituidos"),
        recusados=lambda: ir_para("recusados"), bloqueio=handle_bloqueio,
        diagnostico=abrir_diagnostico)

    # O diagnóstico entra antes do cofre: um erro ao abrir os dados
    # protegidos também precisa ficar registrado.
    diagnostico.instalar(str(getattr(page, "platform", "") or ""))
    try:
        from services import device_key
        await device_key.initialize(page)
    except Exception as err:
        diagnostico.erro(err, "abrir os dados protegidos")
        print(f"[STORAGE] inicialização interrompida: {type(err).__name__}", flush=True)
        _set(ft.Container(
            expand=True, padding=24, alignment=ft.alignment.center,
            content=ft.Column(
                [ft.Text("Não foi possível abrir os dados protegidos deste aparelho.",
                         size=16, weight=ft.FontWeight.BOLD, color="#111827",
                         text_align=ft.TextAlign.CENTER),
                 ft.Text("Seus arquivos foram preservados. Reinicie o aplicativo; "
                         "se persistir, contate o suporte.", size=13.5,
                         color="#374151", text_align=ft.TextAlign.CENTER),
                 ft.TextButton("Diagnóstico", on_click=lambda e: abrir_diagnostico())],
                horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                spacing=14, tight=True)),
            "Dados protegidos")
        return
    diagnostico.carregar()   # cofre aberto: lê os erros de execuções anteriores
    threading.Thread(target=init_app, daemon=True).start()

    biometria.iniciar(page)


if __name__ == "__main__":
    # Android: app nativo. Desktop (desenvolvimento): navegador na 8550.
    if os.environ.get("ANDROID_ROOT"):
        ft.run(main, assets_dir="assets")
    else:
        ft.run(main, view=ft.AppView.WEB_BROWSER, port=8550, assets_dir="assets")
