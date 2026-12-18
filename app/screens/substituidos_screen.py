# ============================================================
# screens/substituidos_screen.py — Alterações substituídas
# ------------------------------------------------------------
# Quando a mesma ave (ou acasalamento, ou preferência) é alterada em
# dois aparelhos, prevalece a alteração mais recente e a outra fica
# guardada aqui, para o criador decidir: restaurar ou abandonar.
#   • on_restaurar(indice) — reaplica a versão antiga como edição nova;
#   • on_descartar(indice) — abandona a versão antiga.
# ============================================================
import flet as ft
from components.form import aviso, cartao, rodar_acao, tela_fluxo, titulo_cartao
from config import COLOR_ERROR, COLOR_TEXT, COLOR_TEXT_LIGHT, COLOR_VIOLET
from services import domain
from services.i18n import Rotulos, t

_CAMPOS = {
    "bird": ("cor", "data_nascimento", "origem", "observacoes"),
    "mating": ("gaiola", "data_juntou", "num_ovos", "observacoes"),
    "prefs": ("nome_criador", "nome_canaril", "clube", "sigla_anilha", "numero_criador"),
}


def _quando(iso: str) -> str:
    """'2026-12-12T14:30:00.000000+00:00' → '12/12/2026 11:30' (hora local)."""
    try:
        return domain.data_hora_br(iso)
    except (ValueError, TypeError):
        return ""


def _titulo(item: dict, obter_ave) -> str:
    registro = item.get("registro") or {}
    entidade = item.get("entity")
    prefixo = domain.ROTULO_ENTIDADE.get(entidade, t("Registro"))
    if entidade == "bird":
        detalhe = domain.anilha(registro) if registro.get("anilha") else ""
        if registro.get("nome"):
            detalhe = f"{detalhe} — {registro['nome']}".strip(" —")
        return f"{prefixo} {detalhe}".strip()
    if entidade == "mating":
        macho = (obter_ave(registro.get("macho_id")) or {}).get("anilha") or "?"
        femea = (obter_ave(registro.get("femea_id")) or {}).get("anilha") or "?"
        return t(
            "{prefixo} da gaiola {a0} ({macho} × {femea})",
            prefixo=prefixo,
            a0=registro.get("gaiola") or "?",
            macho=macho,
            femea=femea,
        )
    return prefixo


def _resumo(item: dict) -> str:
    registro = item.get("registro") or {}
    partes = []
    for campo in _CAMPOS.get(item.get("entity"), ()):
        valor = registro.get(campo)
        if valor not in (None, "", 0):
            partes.append(f"{_ROTULO_CAMPO.get(campo, campo)}: {str(valor)[:60]}")
    return " · ".join(partes)


_ROTULO_CAMPO = Rotulos(
    {
        "cor": "Cor",
        "data_nascimento": "Nascimento",
        "origem": "Origem",
        "observacoes": "Anotações",
        "gaiola": "Gaiola",
        "data_juntou": "Juntou em",
        "num_ovos": "Ovos",
        "nome_criador": "Criador",
        "nome_canaril": "Canaril",
        "clube": "Clube",
        "sigla_anilha": "Sigla da anilha",
        "numero_criador": "Nº do criador",
    }
)


def SubstituidosScreen(page: ft.Page, itens: list, obter_ave, on_restaurar, on_descartar, on_voltar) -> ft.Container:
    if not itens:
        return tela_fluxo(
            page,
            t("Alterações substituídas"),
            "",
            aviso(
                t(
                    "Nenhuma alteração substituída. Quando a mesma ave for alterada em dois aparelhos, a alteração "
                    "mais recente prevalece e a outra aparece aqui para você decidir.",
                ),
                icone=ft.Icons.INFO_OUTLINE,
            ),
            on_voltar=on_voltar,
        )

    blocos = []
    for indice, item in enumerate(itens):
        registro = item.get("registro") or {}
        quando = _quando(registro.get("updated_at"))
        resumo = _resumo(item)

        def _fazer(acao, posicao):
            def _run(e=None):
                rodar_acao(page, None, lambda: acao(posicao), ao_sucesso=lambda _: on_voltar())

            return _run

        blocos.append(
            ft.Container(
                padding=ft.padding.all(14),
                border=ft.border.all(1, "#FCD34D"),
                border_radius=ft.border_radius.all(14),
                bgcolor="#FFFBEB",
                content=ft.Column(
                    [
                        ft.Text(_titulo(item, obter_ave), size=14.5, weight=ft.FontWeight.BOLD, color=COLOR_TEXT),
                        ft.Text(
                            t(
                                "Sua alteração de {quando}",
                                quando=quando,
                            )
                            if quando
                            else t(
                                "Sua alteração",
                            ),
                            size=12,
                            color=COLOR_TEXT_LIGHT,
                        ),
                        *(
                            [
                                ft.Text(
                                    resumo,
                                    size=12.5,
                                    color=COLOR_TEXT_LIGHT,
                                    max_lines=3,
                                    overflow=ft.TextOverflow.ELLIPSIS,
                                )
                            ]
                            if resumo
                            else []
                        ),
                        ft.Row(
                            [
                                ft.TextButton(
                                    t("Restaurar esta versão"),
                                    style=ft.ButtonStyle(color=COLOR_VIOLET),
                                    on_click=_fazer(on_restaurar, indice),
                                ),
                                ft.TextButton(
                                    t("Abandonar"),
                                    style=ft.ButtonStyle(color=COLOR_ERROR),
                                    on_click=_fazer(on_descartar, indice),
                                ),
                            ],
                            spacing=4,
                            wrap=True,
                        ),
                    ],
                    spacing=5,
                    tight=True,
                ),
            )
        )

    return tela_fluxo(
        page,
        t("Alterações substituídas"),
        t("{a0} registro(s)", a0=len(itens)),
        aviso(
            t(
                "Em cada item abaixo, a versão que está valendo é a de outro aparelho (ou a de antes). Restaurar "
                "reaplica a sua versão daqui como a mais recente.",
            ),
            icone=ft.Icons.INFO_OUTLINE,
        ),
        ft.Container(height=4),
        cartao(*titulo_cartao(t("O que ficou de fora")), *blocos, espacamento=12),
        on_voltar=on_voltar,
    )
