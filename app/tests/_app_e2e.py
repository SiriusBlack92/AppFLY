# ============================================================
# tests/_app_e2e.py — o app inteiro rodando, com toques de verdade
# ------------------------------------------------------------
# `App` sobe o main() REAL do AppFLY — nada dentro do app é simulado:
# navegação, telas, worker de sincronização e armazenamento cifrado
# são os de produção — sobre uma página de mentira, com a rede apontada
# para um servidor de mentira (tests/_servidor_falso.py). O teste
# dirige o app como o criador: abre, digita, toca, responde diálogos e
# espera a tela seguinte. Se algo cair no meio do caminho, a exceção
# verdadeira chega ao teste (com o rastro), e o que ninguém tratou em
# thread ou no loop da interface fica em `app.excecoes`.
# ============================================================
import asyncio
import concurrent.futures
import inspect
import shutil
import threading
import time
import traceback
from pathlib import Path
from types import SimpleNamespace

import _controles
import _isolated
import flet as ft
import main as app_main
from _pagina import PaginaFalsa
from components import genealogy_tree
from services import diagnostico, session_scope
from services.api_client import api

RAIZ_DADOS = Path(_isolated._directory.name)
NOME_ENTRADA = app_main.NOME_ENTRADA
TELAS_COM_BARRA = ("Painel", "Aves", "Reprodução", "Consulta")
_SETOA = ft.Icons.ARROW_BACK

# O visualizador da árvore (zoom, arrasto, tamanho real) só existe no
# aparelho. No simulador, cada comando vira uma linha ("zoom", fator),
# ("pan", dx, dy) ou ("reset", None) na lista do app que o pediu — a do app
# aberto por último, quando há dois "aparelhos" na mesma cena.
_comandos_do_visor = None
_visor_real = None
_apps_com_visor_simulado = 0


def _simular_visor(comandos):
    """Troca os comandos do visualizador por anotações em `comandos`
    (None: devolve os de verdade, quando o último app fechar)."""
    global _comandos_do_visor, _visor_real, _apps_com_visor_simulado
    if comandos is None:
        _apps_com_visor_simulado -= 1
        if _visor_real and _apps_com_visor_simulado <= 0:
            (
                ft.InteractiveViewer.zoom,
                ft.InteractiveViewer.reset,
                ft.InteractiveViewer.pan,
                genealogy_tree._na_tela,
            ) = _visor_real
            _visor_real = None
        return
    _apps_com_visor_simulado += 1
    _comandos_do_visor = comandos
    if _visor_real:
        return

    async def zoom(self, factor):
        _comandos_do_visor.append(("zoom", factor))

    async def reset(self, animation_duration=None):
        _comandos_do_visor.append(("reset", animation_duration))

    async def pan(self, dx, dy=0, dz=0):
        _comandos_do_visor.append(("pan", dx, dy))

    # No simulador a árvore não chega a ser montada numa página: sem isto o
    # componente acharia que ela já saiu da tela e não mandaria nada.
    _visor_real = (
        ft.InteractiveViewer.zoom,
        ft.InteractiveViewer.reset,
        ft.InteractiveViewer.pan,
        genealogy_tree._na_tela,
    )
    ft.InteractiveViewer.zoom, ft.InteractiveViewer.reset = zoom, reset
    ft.InteractiveViewer.pan = pan
    genealogy_tree._na_tela = lambda controle: True


class NaoAconteceu(AssertionError):
    """O app seguiu sem deixar de responder, mas o esperado não apareceu."""


class App:
    def __init__(self, servidor, nome="A"):
        self.servidor = servidor
        self.nome = nome
        self.pagina = None
        self.excecoes = []  # o que ninguém tratou (thread, loop da interface)
        self.comandos_do_visor = []  # o que a árvore pediu ao visualizador
        self.saida_forcada = ""  # o app não saiu pela interface ao fechar
        self._pendentes = []  # toques cujo manipulador ainda está rodando
        self._deixa_passar = ()  # exceções que o teste espera neste momento
        self._loop = self._thread = self._parar = self._pronto = None
        self._fechando = False

    # ----------------------------------------------------------
    # Ciclo: abrir, reabrir, fechar
    # ----------------------------------------------------------
    def zerar(self):
        """O "celular" sai da fábrica: sem sessão, sem plantel, sem chave."""
        if RAIZ_DADOS.exists():
            for item in RAIZ_DADOS.iterdir():
                if item.is_dir():
                    shutil.rmtree(item, ignore_errors=True)
                else:
                    item.unlink(missing_ok=True)
        RAIZ_DADOS.mkdir(parents=True, exist_ok=True)
        api.ao_renovar = None
        api.clear_tokens()
        session_scope.invalidate()

    def abrir(self, zerar=False):
        if zerar:
            self.zerar()
        self.servidor.instalar()
        self.pagina = PaginaFalsa()
        self.excecoes.clear()
        self.comandos_do_visor = []
        _simular_visor(self.comandos_do_visor)
        self._pendentes = []
        self._fechando = False
        self._pronto = threading.Event()
        self._parar = asyncio.Event()
        self._gancho_thread = threading.excepthook

        def _na_thread(args):
            if not self._fechando:
                self.excecoes.append(args.exc_value)
            self._gancho_thread(args)

        threading.excepthook = _na_thread
        self._thread = threading.Thread(target=self._rodar, name=f"appfly-e2e-{self.nome}", daemon=True)
        self._thread.start()
        if not self._pronto.wait(20):
            raise AssertionError("o app não chegou a rodar")
        self.esperar(lambda: self.nome_da_tela is not None, "a primeira tela aparecer", 15)
        self.drenar()
        return self

    def _rodar(self):
        async def _rodar_app():
            self._loop = loop = asyncio.get_running_loop()
            self._pronto.set()

            def _no_loop(_loop, ctx):
                if not self._fechando:
                    self.excecoes.append(ctx.get("exception") or RuntimeError(str(ctx.get("message"))))

            loop.set_exception_handler(_no_loop)
            try:
                await app_main.main(self.pagina)
            except BaseException as err:
                if not self._fechando:
                    self.excecoes.append(err)
            await self._parar.wait()

        asyncio.run(_rodar_app())

    def fechar(self):
        """Encerra o app como se o criador o tivesse fechado (ou o sistema
        tivesse encerrado): a sessão salva e o plantel ficam como estão."""
        if self._thread is None:
            return
        try:
            # O Flet avisa a página de que a sessão terminou.
            for evento in ("on_disconnect", "on_close"):
                tratador = getattr(self.pagina, evento, None)
                if tratador:
                    self.no_loop(lambda f=tratador: f(None))
        except Exception:
            pass
        time.sleep(0.2)  # a sincronização em segundo plano encerra com a sessão
        self._fechando = True
        session_scope.invalidate()
        api.ao_renovar = None
        try:
            self._loop.call_soon_threadsafe(self._parar.set)
        except RuntimeError:
            pass
        self._thread.join(15)
        threading.excepthook = self._gancho_thread
        _simular_visor(None)
        self._loop = self._thread = None

    def encerrar(self):
        """Sai pela interface (quando há conta aberta) e encerra o app:
        nada do app anterior continua rodando."""
        if self._thread is not None:
            try:
                if api.has_token() and self.nome_da_tela != NOME_ENTRADA:
                    self.sair()
            except Exception as err:
                self.saida_forcada = "".join(traceback.format_exception_only(type(err), err))
        self.fechar()

    def reabrir(self):
        """O criador fechou o app e abriu de novo (os dados ficam)."""
        self.fechar()
        return self.abrir()

    # ----------------------------------------------------------
    # Onde o app está
    # ----------------------------------------------------------
    @property
    def tela(self):
        if not self.pagina.adicionados:
            raise AssertionError("o app ainda não montou nenhuma tela")
        linha = self.pagina.adicionados[0].content
        return linha.controls[0].content if isinstance(linha, ft.Row) and linha.controls else linha

    @property
    def nome_da_tela(self):
        return getattr(self.pagina, "_appfly_tela", None)

    def textos(self) -> list:
        return _controles.textos(self.tela)

    def contem(self, *trechos) -> bool:
        texto = "\n".join(self.textos())
        return all(trecho in texto for trecho in trechos)

    def campo(self, rotulo) -> ft.TextField:
        return _controles.campo(self.tela, rotulo)

    def campo_n(self, rotulo, indice: int = 0) -> ft.TextField:
        """O n-ésimo campo com o rótulo (cada filhote tem o seu “Anilha”)."""
        achados = [c for c in _controles.todos(self.tela) if isinstance(c, ft.TextField) and c.label == rotulo]
        assert len(achados) > indice, (
            f"o {indice + 1}.º campo {rotulo!r} não está na tela {self.nome_da_tela!r}: {len(achados)} montado(s)"
        )
        return achados[indice]

    def erro_do(self, controle) -> str:
        return controle.error or ""

    def botao(self, rotulo):
        return _controles.botao(self.tela, rotulo)

    def dialogo(self):
        abertos = [d for d in self.pagina.dialogos if isinstance(d, ft.AlertDialog)]
        return abertos[-1] if abertos else None

    def titulo_do_dialogo(self) -> str:
        dlg = self.dialogo()
        if dlg is None:
            return ""
        titulo = getattr(dlg, "title", None)
        return str(getattr(titulo, "value", titulo) or "")

    def textos_do_dialogo(self) -> list:
        dlg = self.dialogo()
        return _controles.textos(dlg) if dlg is not None else []

    def contem_no_dialogo(self, *trechos) -> bool:
        texto = "\n".join(self.textos_do_dialogo())
        return all(trecho in texto for trecho in trechos)

    def botoes_do_dialogo(self) -> list:
        """Os rótulos dos botões do diálogo aberto."""
        dlg = self.dialogo()
        rotulos = []
        for controle in _controles.todos(dlg) if dlg is not None else []:
            if not isinstance(controle, ft.TextButton):
                continue
            rotulo = getattr(controle, "text", None) or getattr(controle, "content", None)
            rotulos.append(rotulo.value if isinstance(rotulo, ft.Text) else str(rotulo or ""))
        return rotulos

    def campo_do_dialogo(self, rotulo):
        dlg = self.dialogo()
        assert dlg is not None, "nenhum diálogo aberto"
        return _controles.campo(dlg, rotulo)

    def tocar_no_dialogo(self, rotulo):
        dlg = self.dialogo()
        assert dlg is not None, f"nenhum diálogo aberto para tocar em {rotulo!r}"
        self.tocar(_controles.botao(dlg, rotulo))

    def visivel(self, prefixo) -> bool:
        """O bloco cujo texto começa assim está aparecendo na tela?"""
        achados = [
            c
            for c in _controles.todos(self.tela)
            if isinstance(c, ft.Container)
            and any(isinstance(t, ft.Text) and str(t.value).startswith(prefixo) for t in _controles.todos(c))
        ]
        if not achados:
            raise AssertionError(f"nenhum bloco com o texto {prefixo!r}")
        return bool(achados[-1].visible)  # o mais interno é quem liga e desliga

    def abrir_card(self, trecho):
        """Toca no cartão de ave que contém o texto."""
        for cartao in (c for c in _controles.todos(self.tela) if isinstance(c, ft.Card)):
            if any(isinstance(t, ft.Text) and trecho in str(t.value) for t in _controles.todos(cartao)):
                self.tocar(next(c for c in _controles.todos(cartao) if getattr(c, "on_click", None)))
                return
        raise AssertionError(f"nenhum cartão com {trecho!r}")

    def avisos(self) -> list:
        return _controles.avisos(self.pagina)

    def limpar_avisos(self):
        self.pagina.dialogos = [d for d in self.pagina.dialogos if not isinstance(d, ft.SnackBar)]

    def arquivos(self) -> list:
        """Arquivos do app no "aparelho" (caminhos relativos)."""
        return sorted(p.relative_to(RAIZ_DADOS).as_posix() for p in RAIZ_DADOS.rglob("*") if p.is_file())

    def tem_sessao_salva(self) -> bool:
        return any(n.startswith("session") for n in self.arquivos())

    def fechar_menu(self):
        """Fecha o menu Conta (toque fora dele)."""
        dlg = self.dialogo()
        if dlg is not None:
            self.no_loop(lambda: self.pagina.close(dlg))
        self.drenar()

    def marcar(self, rotulo):
        """Marca a caixa de seleção que contém o texto (Política de Privacidade)."""
        for controle in _controles.todos(self.tela):
            if isinstance(controle, ft.Checkbox) and any(
                rotulo in str(t.value) for t in _controles.todos(controle) if isinstance(t, ft.Text)
            ):
                controle.value = True
                return
        raise AssertionError(f"caixa de seleção {rotulo!r} não montada")

    def liga(self, rotulo, valor=True):
        """Liga/desliga o interruptor que está na linha do texto (menu Conta)."""
        raiz = self.dialogo() if self.dialogo() is not None else self.tela
        for controle in _controles.todos(raiz):
            if not isinstance(controle, ft.Row):
                continue
            achados = list(_controles.todos(controle))
            textos = [t.value for t in achados if isinstance(t, ft.Text)]
            interruptores = [s for s in achados if isinstance(s, ft.Switch)]
            if interruptores and any(rotulo in str(t) for t in textos):
                chave = interruptores[0]
                evento = SimpleNamespace(control=SimpleNamespace(value=valor))

                # Os valores entram como padrão dos parâmetros: cada iteração
                # guarda os seus, não os da última volta do laço.
                def _mudar(chave=chave, evento=evento, valor=valor):
                    chave.value = valor
                    chave.on_change(evento)

                self.no_loop(_mudar)
                self.drenar()
                return
        raise AssertionError(f"interruptor {rotulo!r} não montado")

    # ----------------------------------------------------------
    # O que o criador faz
    # ----------------------------------------------------------
    def no_loop(self, funcao, *args, limite=15):
        """Roda no loop da interface (onde o Flet roda os eventos)."""
        futuro = concurrent.futures.Future()

        def _run():
            try:
                futuro.set_result(funcao(*args))
            except BaseException as err:
                futuro.set_exception(err)

        self._loop.call_soon_threadsafe(_run)
        return futuro.result(limite)

    def drenar(self, vezes=4):
        """Deixa correr o que o toque agendou no loop."""
        for _ in range(vezes):
            self.no_loop(lambda: None)

    def conferir(self):
        # Toque cujo manipulador é corrotina (o Flet o aguarda; aqui ele
        # vira tarefa) e que caiu no meio do caminho.
        self._pendentes = [tarefa for tarefa in self._pendentes if not tarefa.done() or not self._caiu(tarefa)]
        if self._deixa_passar:
            self.excecoes = [err for err in self.excecoes if not isinstance(err, self._deixa_passar)]
        if self.excecoes:
            err = self.excecoes[0]
            raise AssertionError(
                "o app caiu sem tratamento:\n" + "".join(traceback.format_exception(type(err), err, err.__traceback__))
            )

    def _caiu(self, tarefa) -> bool:
        if not tarefa.cancelled():
            err = tarefa.exception()
            if err is not None:
                self.excecoes.append(err)
        return True

    def esperar(self, condicao, descricao="", limite=6.0) -> bool:
        fim = time.monotonic() + limite
        while time.monotonic() < fim:
            self.conferir()
            if condicao():
                return True
            time.sleep(0.01)
        recentes = diagnostico.erros()[:1]
        onde = f"\n  tela agora: {self.nome_da_tela}\n  último aviso: {self._ultimo_aviso()!r}" + (
            f"\n  erro registrado: {recentes[0].get('tela')} › "
            f"{recentes[0].get('acao')} · {recentes[0].get('tipo')}: "
            f"{recentes[0].get('mensagem')}"
            if recentes
            else ""
        )
        raise NaoAconteceu(f"esperou {limite:g}s por: {descricao}{onde}")

    def esperar_tela(self, nome, limite=6.0):
        self.esperar(lambda: self.nome_da_tela == nome, f"a tela «{nome}» abrir", limite)
        self.drenar(2)

    def tocar(self, controle):
        def _toque():
            resultado = controle.on_click(None)
            if inspect.iscoroutine(resultado):
                # Manipulador `async def`: o Flet o aguarda como tarefa.
                self._pendentes.append(asyncio.ensure_future(resultado))

        self.no_loop(_toque)
        self.drenar()
        self.conferir()

    def tocar_em(self, rotulo):
        controle = self.botao(rotulo)
        self.tocar(controle)
        return controle

    def escrever(self, rotulo, valor):
        self.campo(rotulo).value = valor

    def digitar(self, rotulo, valor):
        """Digita num campo de busca (o app reage a cada tecla)."""
        campo = _controles.campo_com(self.tela, rotulo)
        self.no_loop(lambda: _controles.escrever(campo, valor))
        self.drenar()

    def voltar(self):
        """A seta de voltar do cabeçalho."""
        seta = next(
            (
                c
                for c in _controles.todos(self.tela)
                if getattr(c, "on_click", None)
                and isinstance(getattr(c, "content", None), ft.Icon)
                and c.content.icon == _SETOA
            ),
            None,
        )
        assert seta is not None, f"a tela {self.nome_da_tela!r} não tem seta de voltar"
        self.tocar(seta)

    def voltar_do_sistema(self, deixa_passar=()) -> bool:
        """O botão Voltar do Android (ou o gesto de voltar). Devolve a
        resposta do app ao sistema: False = o app tratou e segue aberto;
        True = não há para onde voltar e o app deixa o sistema agir.
        `deixa_passar`: exceção (tipo ou tupla de tipos) que o teste espera
        que escape deste toque — o Flet a entrega ao diálogo de erro do app."""
        view = self.pagina.views[0]
        assert view.can_pop is False and view.on_confirm_pop, (
            "o app não ligou o botão Voltar à view raiz (can_pop=False + on_confirm_pop)"
        )
        antes = len(view.respostas)
        self._deixa_passar = deixa_passar if isinstance(deixa_passar, tuple) else (deixa_passar,)
        try:
            self.no_loop(lambda: asyncio.ensure_future(view.on_confirm_pop(SimpleNamespace(control=view))))
            self.esperar(lambda: len(view.respostas) > antes, "a resposta ao botão Voltar", 4)
            self.drenar(2)
            self.conferir()
        finally:
            self._deixa_passar = ()
        return view.respostas[-1]

    def voltar_ate(self, nome, limite=8):
        """Volta pelas setas até chegar à tela «nome»."""
        for _ in range(limite):
            if self.nome_da_tela == nome:
                return
            self.voltar()
        raise AssertionError(f"voltou {limite}× e não chegou a «{nome}»: {self.nome_da_tela}")

    def aba(self, rotulo):
        """Uma aba da barra inferior: Painel, Aves, Reprodução, Consulta."""
        self.tocar(_controles.botao(self.tela, rotulo))

    def menu(self, rotulo):
        """Abre Conta e toca num item do menu."""
        self.aba("Conta")
        self.esperar(lambda: self.titulo_do_dialogo() == "Conta", "o menu Conta abrir")
        self.tocar(_controles.item_de_lista(self.dialogo(), rotulo))

    def responder(self, rotulo):
        dlg = self.dialogo()
        assert dlg is not None, f"nenhum diálogo aberto para responder {rotulo!r}"
        self.tocar(_controles.botao(dlg, rotulo))

    def _ultimo_aviso(self) -> str:
        avisos = self.avisos()
        return avisos[-1] if avisos else ""

    def tocar_e_ver_aviso(self, rotulo, limite=8.0) -> str:
        """Toca num botão e devolve o aviso que aparece (sucesso ou erro)."""
        self.limpar_avisos()
        self.tocar_em(rotulo)
        self.esperar(self.avisos, f"um aviso depois de tocar em «{rotulo}»", limite)
        return self._ultimo_aviso()

    def sincronizar_agora(self, limite=8.0) -> str:
        """Conta → Sincronizar agora; devolve o aviso com o resultado."""
        self.limpar_avisos()
        self.menu("Sincronizar agora")
        self.esperar(self.avisos, "o resultado de «Sincronizar agora»", limite)
        return self._ultimo_aviso()

    def entrar(self, email="criador@teste.com", senha=None):
        from _servidor_falso import SENHA

        self.escrever("E-mail", email)
        self.escrever("Senha", senha or SENHA)
        self.tocar_em("Entrar")
        self.esperar_tela("Painel")

    def sair(self):
        """Conta → Sair, respondendo ao aviso de pendências se ele aparecer.
        De qualquer tela, primeiro volta até uma com a barra inferior."""
        if not api.has_token() or self.nome_da_tela == NOME_ENTRADA:
            return
        if self.nome_da_tela == "Bloqueio":
            self.tocar_em("Entrar com a senha")
            self.esperar_tela(NOME_ENTRADA)
            return
        if self.nome_da_tela == "Verificar e-mail":
            self.tocar_em("Agora não")
            self.esperar_tela("Painel")
        for _ in range(8):
            if self.nome_da_tela in TELAS_COM_BARRA:
                break
            self.voltar()
        self.menu("Sair")
        if self.esperar_dialogo("Sair da conta", limite=2.0):
            self.responder("Sair")
        self.esperar_tela(NOME_ENTRADA)

    def esperar_dialogo(self, titulo, limite=4.0) -> bool:
        """Espera o diálogo «titulo»; False se ele não aparece (nem sempre
        aparece — pendências, por exemplo)."""
        try:
            self.esperar(lambda: self.titulo_do_dialogo() == titulo, f"o diálogo «{titulo}» abrir", limite)
            return True
        except NaoAconteceu:
            return False

    # ----------------------------------------------------------
    # Caminhos que mais de um teste percorre
    # ----------------------------------------------------------
    def esperar_sincronizado(self, limite=15.0):
        """Conta → Sincronizar agora; a fila de envio esvazia."""
        aviso = self.sincronizar_agora(limite)
        assert aviso == "Tudo sincronizado.", f"resultado de sincronizar: {aviso!r}"
        self.esperar(lambda: not self.contem("pendente(s)"), "a fila de envio esvaziar", limite)

    def entrar_na_conta(self, email="criador@teste.com", senha=None):
        """O criador entra e a primeira sincronização termina."""
        self.entrar(email, senha)
        self.esperar_sincronizado()

    def cadastrar_ave(self, anilha, nome="", cor="", sexo="Macho", ano=None):
        """Nova ave pelo caminho do criador, a partir de uma tela com «Nova ave».
        Só devolve com o formulário fechado e a tela de origem de volta."""
        origem = self.nome_da_tela
        self.tocar_em("Nova ave")
        self.esperar_tela("Cadastro de ave")
        self.escrever("Anilha", anilha)
        if ano is not None:
            self.escrever("Ano", str(ano))
        if nome:
            self.escrever("Nome", nome)
        if cor:
            self.escrever("Cor", cor)
        if sexo:
            self.tocar_em(sexo)
        aviso = self.tocar_e_ver_aviso("Salvar ave")
        assert aviso == "Ave cadastrada.", f"aviso ao salvar: {aviso!r}"
        self.esperar_tela(origem)

    def valor_de(self, rotulo, vez=0) -> str:
        """O número que aparece logo antes do rótulo (cartões de total do
        Painel). `vez` escolhe a linha quando o rótulo se repete."""
        textos = self.textos()
        posicoes = [i for i, t in enumerate(textos) if t == rotulo or t.startswith(rotulo)]
        assert len(posicoes) > vez, f"«{rotulo}» não aparece {vez + 1}× na tela: {textos[:14]}"
        return textos[posicoes[vez] - 1]

    def escolher_data(self, rotulo, iso):
        """Escolhe a data (aaaa-mm-dd) no calendário do campo."""
        from datetime import date

        self.tocar(self.botao(rotulo))
        calendario = self.pagina.dialogos[-1]
        assert isinstance(calendario, ft.DatePicker), "o calendário não abriu"
        escolha = date.fromisoformat(iso)

        def _escolher():
            calendario.on_change(SimpleNamespace(control=SimpleNamespace(value=escolha)))
            self.pagina.close(calendario)

        self.no_loop(_escolher)
        self.drenar()

    def escolher_ave(self, rotulo, anilha) -> list:
        """Abre o campo de ave (pai, mãe) e escolhe pelo diálogo. Devolve as
        aves que o diálogo ofereceu (anilha/ano)."""
        self.tocar(self.botao(rotulo))
        self.esperar(lambda: self.dialogo() is not None, f"a busca de «{rotulo}» abrir")
        oferecidas = [t for t in _controles.textos(self.dialogo()) if "/" in t and len(t) < 30]
        self.tocar(_controles.item_de_lista(self.dialogo(), anilha))
        self.esperar(lambda: self.dialogo() is None, "a busca fechar")
        return oferecidas

    def retomar(self):
        """O criador volta ao app que estava em segundo plano."""
        evento = SimpleNamespace(state=ft.AppLifecycleState.RESUME)
        self.no_loop(lambda: self.pagina.on_app_lifecycle_state_change(evento))
        self.drenar()

    def titulo(self) -> str:
        """O primeiro texto da tela (nas telas de ficha e cadastro, o título)."""
        return next(iter(self.textos()), "")

    def tocar_icone(self, icone):
        """Toca no controle clicável que traz só o ícone (setas do Painel)."""
        alvo = next(
            (
                c
                for c in _controles.todos(self.tela)
                if getattr(c, "on_click", None)
                and isinstance(getattr(c, "content", None), ft.Icon)
                and c.content.icon == icone
            ),
            None,
        )
        assert alvo is not None, f"nenhum controle tocável com o ícone {icone!r}"
        self.tocar(alvo)

    def tocar_linha(self, trecho):
        """Toca na linha tocável que contém o texto (pai, mãe, filho na ficha)."""
        self.tocar(_controles.item_de_lista(self.tela, trecho))


def recomecar(anterior=None):
    """O app anterior sai; o celular volta à fábrica e o servidor esvazia.
    Devolve (app já aberto na primeira tela, servidor)."""
    from _servidor_falso import ServidorFalso

    diagnostico.desinstalar()
    diagnostico.limpar()
    if anterior is not None:
        anterior.encerrar()
    servidor = ServidorFalso()
    return App(servidor).abrir(zerar=True), servidor


class DigitalFalsa:
    """A biometria do "aparelho": aceita ou recusa a digital do criador."""

    def __init__(self, reconhece=True):
        self.reconhece = reconhece
        self.pedidos = 0
        self._reais = None

    def instalar(self):
        from services import biometria

        self._reais = (biometria.disponivel, biometria.autenticar)
        biometria.disponivel = lambda: True

        def autenticar(page, on_ok, on_falha=None):
            self.pedidos += 1
            if self.reconhece:
                on_ok()
            elif on_falha:
                on_falha("Digital não reconhecida.")

        biometria.autenticar = autenticar

    def desinstalar(self):
        from services import biometria

        if self._reais:
            biometria.disponivel, biometria.autenticar = self._reais
            self._reais = None
