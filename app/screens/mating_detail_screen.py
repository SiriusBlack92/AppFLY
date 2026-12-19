# ============================================================
# screens/mating_detail_screen.py — Detalhe do acasalamento
# ------------------------------------------------------------
# Tudo o que existe sobre um acasalamento: o casal (tocável), a linha
# do tempo da reprodução (juntou → postura → choca → nascimento →
# separação), os filhotes cadastrados e as observações. Daqui se edita,
# se registram filhotes e se exclui.
# O main.py entrega:
#   • acasalamento              — o registro (lido de novo a cada montagem);
#   • on_editar(acasalamento)   — formulário de edição;
#   • on_abrir_ave(ave_id)      — ficha do macho, da fêmea ou de um filhote;
#   • on_filhotes(acasalamento) — registrar filhotes;
#   • on_excluir(registro_id)   — exclusão (com confirmação);
#   • on_excluida()             — o que fazer depois de excluir;
#   • on_voltar()               — volta para a tela anterior.
# ============================================================
import flet as ft
from components.form import BotaoPrimario, cartao, confirmar_acao, linha_dado, rodar_acao, tela_fluxo, titulo_cartao
from components.loading import snack_success
from config import COLOR_ERROR, COLOR_PRETO, COLOR_TEXT, COLOR_TEXT_LIGHT, COLOR_WHITE
from services import domain
from services.i18n import t

_COR_FIO = "#E4E4E7"
# Fio entre dois degraus feitos: cinza médio, bem mais escuro que o fio do que ainda não aconteceu.
_COR_FIO_FEITO = "#A1A1AA"
_COR_PONTO_VAZIO = "#D4D4D8"


def _etapa_da_linha(etapa: dict, proxima_feita: bool, ultima: bool) -> ft.Row:
    """Um degrau da linha do tempo: ponto, fio até o próximo, nome e data."""
    feita = bool(etapa["data"])
    ponto = ft.Container(
        width=14,
        height=14,
        border_radius=7,
        bgcolor=COLOR_PRETO if feita else COLOR_WHITE,
        border=ft.border.all(2, COLOR_PRETO if feita else _COR_PONTO_VAZIO),
    )
    fio = ft.Container(
        width=2, height=0 if ultima else 30, bgcolor=_COR_FIO_FEITO if feita and proxima_feita else _COR_FIO
    )
    quando = domain.data_br(etapa["data"]) or t("Ainda não aconteceu")
    if etapa["dias"] is not None:
        quando += t(" · {a0} dia(s) depois", a0=etapa["dias"])
    textos = [
        ft.Text(
            etapa["rotulo"],
            size=13.5,
            weight=ft.FontWeight.W_600 if feita else ft.FontWeight.NORMAL,
            color=COLOR_TEXT if feita else COLOR_TEXT_LIGHT,
        ),
        ft.Text(quando, size=12.5, color=COLOR_PRETO if feita else "#A1A1AA"),
    ]
    if etapa["detalhe"]:
        textos.append(ft.Text(etapa["detalhe"], size=12, color=COLOR_TEXT_LIGHT))
    return ft.Row(
        [
            ft.Column([ponto, fio], spacing=0, tight=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER),
            ft.Container(width=12),
            ft.Column(textos, spacing=1, tight=True, expand=True),
        ],
        spacing=0,
        vertical_alignment=ft.CrossAxisAlignment.START,
    )


def _linha_do_tempo(acasalamento: dict, filhos: int) -> ft.Column:
    etapas = domain.linha_do_tempo(acasalamento, filhos)
    degraus = []
    for indice, etapa in enumerate(etapas):
        ultima = indice == len(etapas) - 1
        proxima_feita = False if ultima else bool(etapas[indice + 1]["data"])
        degraus.append(_etapa_da_linha(etapa, proxima_feita, ultima))
    return ft.Column(degraus, spacing=0, tight=True)


def _botao_contorno(texto: str, icone, ao_tocar, largura: int = 280) -> ft.Container:
    """Botão com contorno preto (o mesmo da ficha da ave)."""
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


def MatingDetailScreen(
    page: ft.Page, acasalamento, store, on_editar, on_abrir_ave, on_filhotes, on_excluir, on_excluida, on_voltar
) -> ft.Container:
    if acasalamento is None:
        return tela_fluxo(
            page,
            t("Acasalamento"),
            "",
            cartao(
                ft.Text(
                    t("Este acasalamento não existe mais. Talvez tenha sido excluído ou alterado em outro aparelho."),
                    size=13.5,
                    color=COLOR_TEXT,
                )
            ),
            on_voltar=on_voltar,
        )

    registro_id = acasalamento["id"]
    try:
        filhos = domain.ordenar_aves([a for a in store.aves() if a.get("mating_id") == registro_id])
    except Exception as err:
        print(f"[ACASALAMENTO] leitura do plantel: {type(err).__name__}", flush=True)
        filhos = []

    def _fila_ave(rotulo: str, ave_id: str) -> ft.Control:
        ave = store.ave(ave_id) if ave_id else None
        if ave:
            return linha_dado(
                rotulo, f"{domain.anilha(ave)} · {domain.nome_ave(ave)}", ao_tocar=lambda: on_abrir_ave(ave_id)
            )
        return linha_dado(rotulo, t("Ave não encontrada") if ave_id else "")

    macho = store.ave(acasalamento.get("macho_id") or "") if acasalamento.get("macho_id") else None
    femea = store.ave(acasalamento.get("femea_id") or "") if acasalamento.get("femea_id") else None
    casal = [
        _fila_ave(t("Macho"), acasalamento.get("macho_id") or ""),
        _fila_ave(t("Fêmea"), acasalamento.get("femea_id") or ""),
    ]
    if acasalamento.get("gaiola"):
        casal.insert(0, linha_dado(t("Gaiola"), acasalamento["gaiola"]))

    blocos = [
        cartao(*titulo_cartao(t("Casal")), *casal),
        cartao(
            *titulo_cartao(t("Linha do tempo"), t("Cada etapa, do dia em que juntaram à separação")),
            _linha_do_tempo(acasalamento, len(filhos)),
        ),
    ]

    filhotes = [
        linha_dado(domain.anilha(f), f.get("nome") or "", ao_tocar=lambda fid=f["id"]: on_abrir_ave(fid))
        for f in filhos
    ]
    blocos.append(
        cartao(
            *titulo_cartao(
                t(
                    "Filhotes ({a0})",
                    a0=len(filhos),
                ),
                t("Cada filhote é uma ave do plantel, já ligada ao casal"),
            ),
            *filhotes,
            *([ft.Container(height=4)] if filhos else []),
            _botao_contorno(t("Registrar filhotes"), ft.Icons.PETS_OUTLINED, lambda e: on_filhotes(acasalamento)),
        )
    )
    if acasalamento.get("observacoes"):
        blocos.append(
            cartao(*titulo_cartao(t("Observações")), ft.Text(acasalamento["observacoes"], size=13.5, color=COLOR_TEXT))
        )

    def _excluir(e=None):
        def _pronto(_):
            snack_success(page, t("Acasalamento excluído."))
            on_excluida()

        confirmar_acao(
            page,
            t("Excluir este acasalamento?"),
            t(
                "Os filhotes continuam cadastrados, com pai e mãe. Só o vínculo com a gaiola é removido. Não tem como "
                "desfazer.",
            ),
            [
                (t("Cancelar"), COLOR_TEXT_LIGHT, None),
                (
                    t("Excluir acasalamento"),
                    COLOR_ERROR,
                    lambda: rodar_acao(page, None, lambda: on_excluir(registro_id), ao_sucesso=_pronto),
                ),
            ],
        )

    blocos += [
        ft.Container(height=4),
        # Fora dos cartões, sobre o fundo escuro: o botão leva o contorno claro.
        ft.Container(
            width=340,
            content=BotaoPrimario(
                t("Editar acasalamento"), lambda e: on_editar(acasalamento), sobre_escuro=True
            ).controle,
        ),
        ft.Container(height=4),
        ft.TextButton(t("Excluir acasalamento"), style=ft.ButtonStyle(color=COLOR_ERROR), on_click=_excluir),
    ]
    return tela_fluxo(
        page,
        domain.rotulo_gaiola(acasalamento),
        f"{domain.anilha(macho)} × {domain.anilha(femea)}",
        *blocos,
        on_voltar=on_voltar,
    )
