# ============================================================
# components/pickers.py — Campos de escolha, de data e de ave
# ------------------------------------------------------------
#   • Escolha        — pílulas para escolher UMA opção (sexo, entrada, saída);
#   • CampoData      — campo no visual do app que abre o calendário;
#   • CampoAve       — campo que abre a busca de aves (pai, mãe, macho, fêmea);
#   • escolher_ave   — diálogo de busca usado pelo CampoAve.
# Todos aceitam `.error = "mensagem"` como o TextField, para o executor
# de formulários (components/form.py) marcar o campo errado.
# ============================================================
from datetime import date, datetime

import flet as ft
from config import (
    COLOR_BG,
    COLOR_ERROR,
    COLOR_TEXT,
    COLOR_TEXT_LIGHT,
    COLOR_VIOLET,
    COLOR_WHITE,
    SEXO_CORES,
    SEXO_ROTULOS,
)
from services import diagnostico, domain
from services.i18n import t


class Escolha:
    """Grupo de pílulas para escolher UMA opção (sexo, tipo de entrada ou
    de saída). `.valor` é a chave escolhida; aceita `.error` como o
    TextField. Mais rápido de tocar no celular do que uma lista suspensa."""

    def __init__(self, rotulo: str, opcoes, valor: str = "", dica: str = ""):
        self.opcoes = list(opcoes)
        chaves = [chave for chave, _texto in self.opcoes]
        self.valor = valor if valor in chaves else (chaves[0] if chaves else "")
        self._erro = ft.Text("", size=11, color=COLOR_ERROR, visible=False)
        self._pils = []
        for chave, texto in self.opcoes:
            pilula = ft.Container(
                content=ft.Text(texto, size=12, weight=ft.FontWeight.W_600),
                padding=ft.padding.symmetric(horizontal=13, vertical=8),
                border_radius=ft.border_radius.all(20),
                ink=True,
                on_click=self._toque(chave),
            )
            self._pils.append((pilula, chave))
        self._estilizar()
        self.controle = ft.Column(
            [
                ft.Text(rotulo, size=12, color=COLOR_TEXT_LIGHT),
                ft.Row([pilula for pilula, _chave in self._pils], wrap=True, spacing=6, run_spacing=6),
                self._erro,
                ft.Text(dica or "", size=11, color=COLOR_TEXT_LIGHT, visible=bool(dica)),
            ],
            spacing=5,
            tight=True,
        )

    def _estilizar(self):
        for pilula, chave in self._pils:
            ligada = chave == self.valor
            pilula.bgcolor = COLOR_VIOLET if ligada else COLOR_WHITE
            pilula.border = ft.border.all(1.2, COLOR_VIOLET) if ligada else ft.border.all(1, "#E5E7EB")
            pilula.content.color = COLOR_WHITE if ligada else COLOR_TEXT

    def _toque(self, chave):
        def _run(e):
            self.valor = chave
            self._estilizar()
            for pilula, _chave in self._pils:
                try:
                    pilula.update()
                except Exception:
                    pass  # pílula fora da página (recém-montada): entra já estilizada

        return _run

    @property
    def error(self):
        return self._erro.value or None

    @error.setter
    def error(self, mensagem):
        self._erro.value = mensagem or ""
        self._erro.visible = bool(mensagem)


class _Casca:
    """Parte comum dos campos feitos à mão: aparência de TextField e
    suporte a `.error`."""

    def __init__(self, label: str, icone=None, dica: str = ""):
        self._valor_texto = ft.Text(
            "", size=14, color=COLOR_TEXT, expand=True, max_lines=1, overflow=ft.TextOverflow.ELLIPSIS
        )
        self._rotulo = ft.Text(label, size=11.5, color=COLOR_TEXT_LIGHT)
        self._dica = ft.Text(dica or "", size=11, color=COLOR_TEXT_LIGHT, visible=bool(dica))
        self._erro = ft.Text("", size=11, color=COLOR_ERROR, visible=False)
        conteudo = ft.Column(
            [self._rotulo, ft.Row([self._valor_texto], spacing=0), self._erro, self._dica], spacing=3, tight=True
        )
        if icone is not None:
            conteudo.controls[1].controls.insert(0, ft.Icon(icone, size=20, color=COLOR_TEXT_LIGHT))
        self._casca = ft.Container(
            bgcolor=COLOR_BG,
            border=ft.border.all(1, "#E5E7EB"),
            border_radius=ft.border_radius.all(12),
            padding=ft.padding.symmetric(horizontal=14, vertical=10),
            content=conteudo,
        )
        self.controle = ft.Container(content=self._casca)

    def _mostrar(self, texto: str, vazio: str = "Selecionar"):
        self._valor_texto.value = texto or vazio
        self._valor_texto.color = COLOR_TEXT if texto else COLOR_TEXT_LIGHT

    @property
    def error(self):
        return self._erro.value or None

    @error.setter
    def error(self, mensagem):
        self._erro.value = mensagem or ""
        self._erro.visible = bool(mensagem)
        self._casca.border = ft.border.all(1.2, COLOR_ERROR if mensagem else "#E5E7EB")


class CampoData(_Casca):
    """Campo de data que abre o calendário. `.valor` é a data no formato
    'aaaa-mm-dd' (ou "")."""

    def __init__(self, page: ft.Page, label: str, valor: str = "", ao_alterar=None, titulo: str = "Selecione a data"):
        super().__init__(label)
        self.page = page
        self.valor = valor or ""
        self._ao_alterar = ao_alterar
        self._titulo = titulo
        self._texto_icone = ft.Icon(ft.Icons.CALENDAR_MONTH, size=20, color=COLOR_VIOLET)
        self._casca.content.controls[1].controls.append(self._texto_icone)
        self._casca.on_click = self.abrir
        self._casca.ink = True
        self._mostrar(domain.data_br(self.valor), t("Selecionar"))

    def definir(self, valor: str):
        self.valor = valor or ""
        self._mostrar(domain.data_br(self.valor), t("Selecionar"))

    def abrir(self, e=None):
        try:
            atual = date.fromisoformat(self.valor) if self.valor else date.today()
        except ValueError:
            atual = date.today()
        calendario = ft.DatePicker(
            first_date=date(1900, 1, 1),
            last_date=date(2100, 12, 31),
            current_date=atual,
            help_text=self._titulo,
            cancel_text=t("Cancelar"),
            confirm_text=t("Confirmar"),
            field_hint_text=t("dd/mm/aaaa"),
            field_label_text=t("Data"),
            on_change=self._mudou,
        )
        self.page.open(calendario)

    def _mudou(self, e):
        escolhida = e.control.value
        if isinstance(escolhida, str):
            try:
                escolhida = datetime.fromisoformat(escolhida).date()
            except ValueError:
                escolhida = None
        if isinstance(escolhida, datetime):
            escolhida = escolhida.date()
        if not isinstance(escolhida, date):
            return
        self.definir(escolhida.isoformat())
        try:
            self.controle.update()
        except Exception:
            pass  # campo fora da página (diálogo fechando): o valor novo já está nele
        if self._ao_alterar:
            self._ao_alterar(self.valor)


class CampoAve(_Casca):
    """Campo que guarda o id de uma ave e mostra a anilha dela."""

    def __init__(
        self, page: ft.Page, label: str, listar_aves, valor: str = "", sexo: str = "", ao_alterar=None, dica: str = ""
    ):
        super().__init__(label, ft.Icons.PETS_OUTLINED, dica)
        self.page = page
        self.listar_aves = listar_aves
        self.valor = valor or ""
        self.sexo = sexo
        self._ao_alterar = ao_alterar
        self._casca.on_click = self.abrir
        self._casca.ink = True
        self.definir(self.valor, avisar=False)

    def _rotulo_de(self, ave_id: str) -> str:
        if not ave_id:
            return ""
        try:
            ave = _buscar(self.listar_aves(), ave_id)
        except Exception as err:
            # Sem a leitura, o campo diz "não encontrada" e segue; o porquê
            # fica no Diagnóstico (troca de conta não é registrada).
            diagnostico.erro(err, "mostrar a ave no campo")
            ave = None
        if ave is None:
            return t("Ave não encontrada")
        return f"{domain.anilha(ave)} · {ave.get('nome') or ''}".rstrip(" ·")

    def definir(self, ave_id: str, avisar: bool = True):
        self.valor = ave_id or ""
        self._mostrar(self._rotulo_de(self.valor), t("Selecionar ave"))
        try:
            self.controle.update()
        except Exception:
            pass  # campo fora da página (primeira montagem): entra com o valor certo
        if avisar and self._ao_alterar:
            self._ao_alterar(self.valor)

    def abrir(self, e=None):
        try:
            aves = self.listar_aves()
        except Exception as err:
            diagnostico.erro(err, "abrir a busca de ave")
            print(f"[PICKER] aves: {type(err).__name__}", flush=True)
            aves = []
        escolher_ave(
            self.page,
            t("Selecione a ave"),
            aves,
            sexo=self.sexo,
            ao_escolher=lambda ave: self.definir(ave["id"]),
            ao_limpar=lambda: self.definir(""),
        )


def escolher_ano(page: ft.Page, titulo: str, anos, atual: int, ao_escolher) -> None:
    """Diálogo com a lista de anos (seletor de ano da Reprodução)."""
    holder = {}

    def _fechar():
        if holder["dlg"]:
            page.close(holder["dlg"])

    def _escolher(ano):
        def _run(ev):
            _fechar()
            ao_escolher(ano)

        return _run

    opcoes = [
        ft.Container(
            ink=True,
            border_radius=10,
            bgcolor=COLOR_BG if ano != atual else "#EDE9FE",
            padding=ft.padding.symmetric(horizontal=14, vertical=4),
            on_click=_escolher(ano),
            content=ft.Text(
                str(ano), size=15, weight=ft.FontWeight.W_600, color=COLOR_VIOLET if ano == atual else COLOR_TEXT
            ),
        )
        for ano in anos
    ]
    dlg = ft.AlertDialog(
        title=ft.Text(titulo, color=COLOR_TEXT, weight=ft.FontWeight.BOLD),
        content=ft.Container(width=220, height=340, content=ft.Column(opcoes, scroll=ft.ScrollMode.AUTO, spacing=4)),
        actions=[ft.TextButton(t("Cancelar"), on_click=lambda e: _fechar())],
    )
    holder["dlg"] = dlg
    page.open(dlg)


def _buscar(aves, ave_id):
    for ave in aves:
        if ave.get("id") == ave_id:
            return ave
    return None


def escolher_ave(page: ft.Page, titulo: str, aves: list, ao_escolher, sexo: str = "", ao_limpar=None):
    """Diálogo de busca de ave por anilha, nome ou cor (até 40 resultados)."""
    candidatos = [a for a in aves if not sexo or a.get("sexo") == sexo]
    dlg_holder = {}
    busca = ft.TextField(
        label=t("Buscar por anilha, nome ou cor"),
        prefix_icon=ft.Icons.SEARCH,
        border_radius=12,
        bgcolor=COLOR_BG,
        border_color="#E5E7EB",
        focused_border_color=COLOR_VIOLET,
        content_padding=ft.padding.symmetric(horizontal=14, vertical=10),
        autofocus=True,
    )
    lista = ft.Column(spacing=0, scroll=ft.ScrollMode.AUTO, height=330)

    def _fechar():
        if dlg_holder["dlg"]:
            page.close(dlg_holder["dlg"])

    def _item(ave):
        cor = SEXO_CORES.get(ave.get("sexo"), "#9CA3AF")
        return ft.Container(
            ink=True,
            border_radius=10,
            padding=ft.padding.symmetric(horizontal=10, vertical=9),
            on_click=lambda e, a=ave: (_fechar(), ao_escolher(a)),
            content=ft.Row(
                [
                    ft.Container(width=4, height=34, border_radius=2, bgcolor=cor),
                    ft.Column(
                        [
                            ft.Text(domain.anilha(ave), size=14, weight=ft.FontWeight.BOLD, color=COLOR_TEXT),
                            ft.Text(
                                " · ".join(
                                    p
                                    for p in (ave.get("nome"), ave.get("cor"), SEXO_ROTULOS.get(ave.get("sexo"), ""))
                                    if p
                                ),
                                size=11.5,
                                color=COLOR_TEXT_LIGHT,
                                max_lines=1,
                                overflow=ft.TextOverflow.ELLIPSIS,
                            ),
                        ],
                        spacing=1,
                        expand=True,
                    ),
                    ft.Icon(ft.Icons.CHEVRON_RIGHT, size=18, color=COLOR_TEXT_LIGHT),
                ],
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.CENTER,
            ),
        )

    def _listar(texto: str = ""):
        achadas = domain.ordenar_aves(domain.filtrar_aves(candidatos, texto))[:40]
        if achadas:
            lista.controls = [_item(a) for a in achadas]
        else:
            lista.controls = [
                ft.Container(
                    padding=ft.padding.all(16),
                    content=ft.Text(
                        t(
                            "Nenhuma ave encontrada para “{texto}”.",
                            texto=texto,
                        )
                        if texto
                        else t(
                            "Nenhuma ave cadastrada neste grupo.",
                        ),
                        size=13,
                        color=COLOR_TEXT_LIGHT,
                        text_align=ft.TextAlign.CENTER,
                    ),
                )
            ]
        try:
            lista.update()
        except Exception:
            pass  # lista ainda fora da página (primeira montagem): entra pronta

    busca.on_change = lambda e: _listar(busca.value or "")
    _listar()

    acoes = []
    if ao_limpar:
        acoes.append(
            ft.TextButton(
                t("Limpar seleção"),
                style=ft.ButtonStyle(color=COLOR_ERROR),
                on_click=lambda e: (_fechar(), ao_limpar()),
            )
        )
    acoes.append(ft.TextButton(t("Cancelar"), on_click=lambda e: _fechar()))
    dlg = ft.AlertDialog(
        title=ft.Text(titulo, color=COLOR_TEXT, weight=ft.FontWeight.BOLD),
        content=ft.Container(width=340, content=ft.Column([busca, lista], spacing=8, tight=True)),
        actions=acoes,
    )
    dlg_holder["dlg"] = dlg
    page.open(dlg)
