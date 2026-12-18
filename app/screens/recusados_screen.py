# ============================================================
# screens/recusados_screen.py — Registros não aceitos pelo servidor
# ------------------------------------------------------------
# Raro: o servidor recusou um registro (regra mais nova, dado inválido).
# Ele continua salvo no aparelho e fora da fila de envio, para não ficar
# tentando para sempre. O caminho normal é abrir o cadastro e salvar de
# novo (volta à fila); aqui dá para ver o motivo ou apagar do aparelho.
#   • on_descartar(chave) — apaga o registro deste aparelho.
# ============================================================
import flet as ft
from components.form import aviso, cartao, rodar_acao, tela_fluxo, titulo_cartao
from config import COLOR_ERROR, COLOR_TEXT, COLOR_TEXT_LIGHT
from services import domain
from services.i18n import Rotulos, t

_MOTIVOS = Rotulos(
    {
        "invalid_entity": "tipo de registro desconhecido por esta versão do servidor",
        "invalid_id": "identificador do registro inválido",
        "invalid_updated_at": "data da alteração ilegível",
        "invalid_field": "algum campo tem valor não aceito",
        "record_too_large": "registro acima do tamanho permitido",
        "clock_ahead": "data da alteração adiantada demais",
        "invalid_record": "registro malformado",
    }
)
_ROTULO_ENTIDADE = domain.ROTULO_ENTIDADE


def _titulo(item: dict) -> str:
    entidade = item.get("entity")
    if entidade == "bird":
        return t("Ave {a0}", a0=domain.anilha(item)).strip()
    if entidade == "mating":
        return t("Acasalamento da gaiola {a0}", a0=item.get("gaiola") or "?")
    return domain.ROTULO_ENTIDADE.get(entidade, t("Registro"))


def RecusadosScreen(page: ft.Page, itens: list, on_descartar, on_voltar) -> ft.Container:
    if not itens:
        return tela_fluxo(
            page,
            t("Registros não aceitos"),
            "",
            aviso(t("Nenhum registro recusado pelo servidor."), icone=ft.Icons.INFO_OUTLINE),
            on_voltar=on_voltar,
        )

    blocos = []
    for item in itens:
        motivo = _MOTIVOS.get(item.get("motivo"), t("motivo não informado"))

        def _apagar(chave):
            def _run(e=None):
                rodar_acao(page, None, lambda: on_descartar(chave), ao_sucesso=lambda _: on_voltar())

            return _run

        blocos.append(
            ft.Container(
                padding=ft.padding.all(14),
                border=ft.border.all(1, "#FCA5A5"),
                border_radius=ft.border_radius.all(14),
                bgcolor="#FEF2F2",
                content=ft.Column(
                    [
                        ft.Text(_titulo(item), size=14.5, weight=ft.FontWeight.BOLD, color=COLOR_TEXT),
                        ft.Text(t("Motivo: {motivo}.", motivo=motivo), size=12.5, color=COLOR_TEXT_LIGHT),
                        ft.Text(t("Abra o cadastro e salve de novo para reenviar."), size=12, color=COLOR_TEXT_LIGHT),
                        ft.TextButton(
                            t("Apagar deste aparelho"),
                            style=ft.ButtonStyle(color=COLOR_ERROR),
                            on_click=_apagar(item.get("chave")),
                        ),
                    ],
                    spacing=5,
                    tight=True,
                ),
            )
        )

    return tela_fluxo(
        page,
        t("Registros não aceitos"),
        t("{a0} registro(s)", a0=len(itens)),
        aviso(
            t(
                "Eles continuam salvos neste aparelho, mas não foram para o servidor e não aparecem nos outros "
                "aparelhos.",
            ),
            icone=ft.Icons.SYNC_PROBLEM,
        ),
        ft.Container(height=4),
        cartao(*titulo_cartao(t("Pendentes de decisão")), *blocos, espacamento=12),
        on_voltar=on_voltar,
    )
