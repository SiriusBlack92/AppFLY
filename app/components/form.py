# ============================================================
# components/form.py — Peças comuns dos formulários
# ============================================================
# Campo, botão primário, molde de tela de fluxo (voltar + cartão) e o
# executor de ações (roda na thread de rede e devolve o resultado à
# tela), usados por Criar conta, Verificar e-mail, Recuperar senha,
# Alterar senha, Perfil do criador e pelos cadastros do plantel.
import threading

import flet as ft
from config import (
    COLOR_BG,
    COLOR_PRETO,
    COLOR_SURFACE,
    COLOR_TEXT,
    COLOR_TEXT_LIGHT,
    COLOR_TEXT_ON_DARK_SOFT,
    COLOR_WARNING,
    COLOR_WHITE,
)
from services import diagnostico, domain, session_scope, ui
from services.api_client import APIError
from services.i18n import t
from services.plantel_store import AcaoInvalida

from components import idioma
from components.loading import snack_error

LARGURA_CARTAO = 340


def campo(label: str, icone=None, dica: str = "", senha: bool = False, inicial: str = "", **extra) -> ft.TextField:
    """TextField no padrão do app. `extra` segue para o TextField."""
    base = dict(
        label=label,
        value=inicial,
        prefix_icon=icone,
        border_radius=12,
        bgcolor=COLOR_BG,
        border_color="#E4E4E7",
        focused_border_color=COLOR_PRETO,
        content_padding=ft.padding.symmetric(horizontal=14, vertical=14),
    )
    if senha:
        base.update(password=True, can_reveal_password=True)
    if dica:
        base["helper"] = dica
    base.update(extra)
    return ft.TextField(**base)


def campo_codigo(inicial: str = "") -> ft.TextField:
    return campo(
        t("Código de 6 dígitos"),
        icone=ft.Icons.MAIL_OUTLINED,
        inicial=inicial,
        keyboard_type=ft.KeyboardType.NUMBER,
        autocorrect=False,
        max_length=6,
        text_size=18,
        text_align=ft.TextAlign.CENTER,
        input_filter=ft.InputFilter(allow=True, regex_string=r"[0-9]"),
    )


class BotaoPrimario:
    """Botão preto e liso do app, com estado de aguardando (anel + texto)."""

    def __init__(self, texto: str, ao_clicar, sobre_escuro: bool = False):
        """`sobre_escuro` é para o botão posto direto no fundo preto das fichas, fora do cartão
        branco: ali o destaque se inverte e o botão é branco, com o texto em preto."""
        tinta = COLOR_PRETO if sobre_escuro else COLOR_WHITE
        self._texto_base = texto
        self._texto = ft.Text(texto, color=tinta, size=15, weight=ft.FontWeight.BOLD)
        self._anel = ft.ProgressRing(visible=False, color=tinta, width=20, height=20, stroke_width=3)
        self.controle = ft.Container(
            height=50,
            border_radius=ft.border_radius.all(14),
            bgcolor=COLOR_WHITE if sobre_escuro else COLOR_PRETO,
            ink=True,
            on_click=ao_clicar,
            shadow=ft.BoxShadow(blur_radius=14, color="#2609090B"),
            content=ft.Row(
                controls=[self._anel, self._texto],
                alignment=ft.MainAxisAlignment.CENTER,
                spacing=10,
            ),
        )
        self._acao = ao_clicar
        self.ocupado = False

    def carregando(self, texto: str = "Aguarde..."):
        self.ocupado = True
        self._anel.visible = True
        self._texto.value = texto
        self.controle.opacity = 0.7
        self.controle.on_click = None

    def normal(self):
        self.ocupado = False
        self._anel.visible = False
        self._texto.value = self._texto_base
        self.controle.opacity = 1.0
        self.controle.on_click = self._acao

    def texto(self, valor: str):
        self._texto_base = valor
        if not self.ocupado:
            self._texto.value = valor


def limpar_erros(*campos):
    for item in campos:
        if item is not None:
            item.error = None


def marcar_erros(campos: dict, erros: dict) -> list:
    """Aplica {campo: mensagem} nos TextFields. Devolve os nomes dos campos
    do erro que NÃO têm TextField (a mensagem deles vai para o aviso)."""
    sem_campo = []
    for nome, mensagem in (erros or {}).items():
        alvo = campos.get(nome)
        if alvo is not None:
            alvo.error = mensagem
        else:
            sem_campo.append(nome)
    return sem_campo


def _nome_da_acao(botao, acao) -> str:
    """Como a ação aparece no diagnóstico: o texto do botão tocado ou, sem
    botão, o nome da função (handle_salvar_ave → "salvar ave")."""
    rotulo = getattr(botao, "_texto_base", None)
    if rotulo:
        return str(rotulo)
    nome = getattr(acao, "__name__", "") or ""
    if nome in ("", "<lambda>", "run"):
        # Sem nome útil (lambda, função aninhada): vale a ação em curso,
        # marcada por quem abriu o diálogo, por exemplo.
        atual, _tela = diagnostico.contexto()
        # i18n: não traduzir — rótulo do registro de diagnóstico
        return atual or "ação"
    for prefixo in ("handle_", "on_"):
        if nome.startswith(prefixo):
            nome = nome[len(prefixo) :]
    # i18n: não traduzir — rótulo do registro de diagnóstico
    return nome.replace("_", " ") or "ação"


def rodar_acao(page: ft.Page, botao: BotaoPrimario, acao, campos: dict = None, ao_sucesso=None, ao_erro=None):
    """Executa acao() numa thread e devolve o resultado à tela.

    APIError de validação marca os TextFields (por nome do campo do
    servidor); as demais mensagens aparecem como aviso. Em sucesso chama
    ao_sucesso(resultado) já na thread da interface. Um erro que não era
    esperado fica no Diagnóstico com a tela e o botão tocado.
    """
    campos = campos or {}
    if botao is not None and botao.ocupado:
        return
    if botao is not None:
        botao.carregando()
    limpar_erros(*campos.values())
    page.update()
    marcado = diagnostico.marcar(_nome_da_acao(botao, acao))

    def _fim(erro=None, resultado=None):
        if botao is not None:
            botao.normal()
        if erro is not None:
            sem_campo = marcar_erros(campos, erro.campos)
            page.update()
            # Só mostra o aviso se ele trouxer algo que o campo não mostrou.
            if sem_campo or not erro.campos:
                snack_error(page, erro.message)
            if ao_erro:
                ao_erro(erro)
        elif ao_sucesso:
            ao_sucesso(resultado)

    def _run():
        with diagnostico.no_contexto(marcado):
            try:
                resultado = acao()
            except APIError as err:
                ui.post(page, _fim, err)
                return
            except domain.ValidationError as err:
                # Regra do plantel violada: cada problema vai para o seu campo.
                ui.post(page, _fim, APIError(t("Confira os campos indicados."), campos=err.erros))
                return
            except AcaoInvalida as err:
                ui.post(page, _fim, APIError(str(err)))
                return
            except session_scope.SessionChanged:
                return  # a conta mudou no meio: a tela antiga não mostra nada
            except Exception as err:
                diagnostico.erro(err, "ação")
                print(f"[ACAO] {type(err).__name__}: {err}", flush=True)
                ui.post(page, _fim, APIError(t("Não foi possível concluir. Tente novamente.")))
                return
        ui.post(page, _fim, None, resultado)

    threading.Thread(target=_run, daemon=True).start()


def cartao(*controles, largura: int = LARGURA_CARTAO, espacamento: int = 16) -> ft.Container:
    return ft.Container(
        width=largura,
        border_radius=ft.border_radius.all(20),
        bgcolor=COLOR_WHITE,
        padding=ft.padding.all(26),
        shadow=ft.BoxShadow(blur_radius=24, color="#40000000"),
        content=ft.Column(spacing=espacamento, controls=list(controles)),
    )


def titulo_cartao(texto: str, subtitulo: str = "") -> list:
    itens = [ft.Text(texto, size=17, weight=ft.FontWeight.BOLD, color=COLOR_TEXT)]
    if subtitulo:
        itens.append(ft.Text(subtitulo, size=13, color=COLOR_TEXT_LIGHT))
    return itens


def aviso(
    texto: str, cor: str = "#B45309", fundo: str = "#FEF3C7", borda: str = COLOR_WARNING, icone=ft.Icons.INFO_OUTLINE
) -> ft.Container:
    return ft.Container(
        bgcolor=fundo,
        border=ft.border.all(1, borda),
        border_radius=ft.border_radius.all(12),
        padding=ft.padding.symmetric(horizontal=14, vertical=10),
        content=ft.Row(
            [
                ft.Icon(icone, size=18, color=cor),
                ft.Text(texto, size=12.5, color=cor, expand=True),
            ],
            spacing=10,
            vertical_alignment=ft.CrossAxisAlignment.START,
        ),
    )


def tela_fluxo(
    page: ft.Page,
    titulo: str,
    subtitulo: str,
    *conteudo,
    on_voltar=None,
    largura: int = LARGURA_CARTAO,
    seletor_idioma: bool = False,
) -> ft.Container:
    """Molde das telas de conta: fundo preto, seta de voltar e um cartão
    branco centralizado, que rola quando o teclado abre. Com `seletor_idioma`,
    a bandeira do idioma em uso fica no canto do cabeçalho."""
    itens_topo = [
        ft.Text(
            titulo,
            size=18,
            weight=ft.FontWeight.BOLD,
            color=COLOR_WHITE,
            max_lines=1,
            overflow=ft.TextOverflow.ELLIPSIS,
        )
    ]
    if subtitulo:
        itens_topo.append(
            ft.Text(subtitulo, size=12, color=COLOR_TEXT_ON_DARK_SOFT, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS)
        )
    topo = ft.Container(
        bgcolor=COLOR_SURFACE,
        padding=ft.padding.only(left=8, right=20, top=36, bottom=8),
        content=ft.Row(
            controls=[
                ft.Container(
                    width=40,
                    height=40,
                    border_radius=12,
                    ink=True,
                    on_click=lambda e: on_voltar() if on_voltar else None,
                    content=ft.Icon(ft.Icons.ARROW_BACK, color=COLOR_WHITE, size=22),
                    alignment=ft.alignment.center,
                ),
                ft.Column(controls=itens_topo, spacing=1, expand=True),
                *([idioma.botao_idioma(page)] if seletor_idioma else []),
            ],
            spacing=8,
            vertical_alignment=ft.CrossAxisAlignment.CENTER,
        ),
    )
    return ft.Container(
        expand=True,
        bgcolor=COLOR_SURFACE,
        content=ft.Column(
            controls=[
                topo,
                ft.Container(
                    expand=True,
                    padding=ft.padding.symmetric(horizontal=24, vertical=16),
                    content=ft.Column(
                        scroll=ft.ScrollMode.AUTO,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=list(conteudo) + [ft.Container(height=24)],
                    ),
                ),
            ],
            spacing=0,
        ),
    )


def link(texto: str, ao_clicar, cor: str = COLOR_PRETO) -> ft.TextButton:
    """Link de texto. Sobre o fundo escuro das fichas, passe `COLOR_WHITE`."""
    return ft.TextButton(texto, style=ft.ButtonStyle(color=cor), on_click=lambda e: ao_clicar())


def confirmar_acao(page: ft.Page, titulo: str, texto: str, acoes, conteudo=None) -> None:
    """Diálogo escuro de confirmação. acoes: [(rótulo, cor, callback)]; o
    callback None só fecha. `conteudo`, quando dado, entra abaixo do texto
    (o diálogo de excluir a conta usa, para pedir a senha). A resposta do
    criador fica no diagnóstico se algo cair logo em seguida."""
    holder = {}

    def _fechar():
        if holder["dlg"]:
            page.close(holder["dlg"])

    def _botao(rotulo, cor, callback):
        def _run(ev):
            _fechar()
            if callback:
                with diagnostico.fazendo(rotulo):
                    callback()

        return ft.TextButton(rotulo, style=ft.ButtonStyle(color=cor), on_click=_run)

    corpo = [ft.Text(texto, size=13.5, color="#D4D4D8")]
    if conteudo is not None:
        corpo.append(conteudo)
    dlg = ft.AlertDialog(
        modal=True,
        bgcolor=COLOR_SURFACE,
        title=ft.Text(titulo, color=COLOR_WHITE, weight=ft.FontWeight.BOLD),
        content=ft.Column(corpo, spacing=14, tight=True),
        actions=[_botao(*acao) for acao in acoes],
    )
    holder["dlg"] = dlg
    page.open(dlg)


def botao_contorno(texto: str, icone, ao_tocar, largura: int = None) -> ft.Container:
    """Botão de contorno preto, ao lado do BotaoPrimario (o "Ver
    genealogia" da ficha da ave e o "Registrar filhotes" do acasalamento).
    Sem `largura`, ele enche o contêiner que o recebe."""
    return ft.Container(
        width=largura,
        height=46,
        border_radius=ft.border_radius.all(14),
        bgcolor=COLOR_WHITE,
        border=ft.border.all(1.2, COLOR_PRETO),
        ink=True,
        on_click=ao_tocar,
        content=ft.Row(
            [
                ft.Icon(icone, size=19, color=COLOR_PRETO),
                ft.Text(texto, size=14, weight=ft.FontWeight.W_700, color=COLOR_PRETO),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=8,
        ),
    )


def leitura_falhou(erro: Exception, origem: str) -> None:
    """A leitura do plantel falhou (sessão trocada no meio, cofre fechado,
    arquivo ilegível): a tela segue com o que conseguiu mostrar, mas o
    motivo fica no Diagnóstico — hoje o criador vê a tela vazia sem saber
    por quê. Troca de conta não é erro a registrar (o `erro()` pula)."""
    diagnostico.erro(erro, origem)
    print(f"[PLANEL] leitura ({origem}): {type(erro).__name__}: {erro}", flush=True)


def acompanhar(page: ft.Page, controle, ao_mudar):
    """Faz a tela acompanhar mudanças de dados (edição local ou
    sincronização): ao_mudar(tipo) roda na thread da interface. O
    registro é desfeito quando a tela sai (cancel_load)."""
    from services import app_state

    def _ouvinte(tipo):
        ui.post(page, ao_mudar, tipo)

    controle.cancel_load = app_state.subscribe(_ouvinte)


def secao_titulo(texto: str, acao=None) -> ft.Row:
    """Título de seção sobre o fundo claro, com ação à direita (opcional)."""
    return ft.Row(
        controls=[
            ft.Text(texto, size=14.5, weight=ft.FontWeight.BOLD, color=COLOR_TEXT, expand=True),
            *([link(*acao)] if acao else []),
        ],
        spacing=8,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
    )


def vazio(icone, titulo: str, texto: str = "") -> ft.Column:
    return ft.Column(
        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
        spacing=8,
        controls=[
            ft.Icon(icone, size=64, color="#D4D4D8"),
            ft.Text(
                titulo, size=15, weight=ft.FontWeight.W_500, color=COLOR_TEXT_LIGHT, text_align=ft.TextAlign.CENTER
            ),
            *([ft.Text(texto, size=12.5, color="#A1A1AA", text_align=ft.TextAlign.CENTER)] if texto else []),
        ],
    )


def linha_dado(rotulo: str, valor, ao_tocar=None) -> ft.Control:
    """Linha 'rótulo: valor' dos cartões de detalhe. Com ao_tocar vira um
    item tocável com seta (pai, mãe, filho, acasalamento)."""
    texto = ft.Text(
        str(valor) if valor not in (None, "") else "—",
        size=13.5,
        color=COLOR_TEXT if valor not in (None, "") else "#A1A1AA",
        expand=True,
        max_lines=2,
        overflow=ft.TextOverflow.ELLIPSIS,
    )
    corpo = ft.Row(
        controls=[
            ft.Container(width=96, content=ft.Text(rotulo, size=12.5, color=COLOR_TEXT_LIGHT)),
            texto,
            *([ft.Icon(ft.Icons.CHEVRON_RIGHT, size=18, color="#A1A1AA")] if ao_tocar else []),
        ],
        spacing=8,
        vertical_alignment=ft.CrossAxisAlignment.START,
    )
    if not ao_tocar:
        return ft.Container(padding=ft.padding.symmetric(vertical=5), content=corpo)
    return ft.Container(
        ink=True,
        border_radius=10,
        on_click=lambda e: ao_tocar(),
        padding=ft.padding.symmetric(vertical=5, horizontal=4),
        content=corpo,
    )
