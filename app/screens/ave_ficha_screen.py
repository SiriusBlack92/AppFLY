# ============================================================
# screens/ave_ficha_screen.py — Ficha da ave
# ------------------------------------------------------------
# Tudo o que existe sobre uma ave: dados, origem, situação, pais
# (tocáveis), filhos, acasalamentos e anotações.
# O main.py entrega:
#   • ave                     — a ave (lida de novo a cada montagem);
#   • on_editar(ave)          — formulário de edição;
#   • on_abrir_ave(ave_id)    — ficha de outra ave (pai, mãe, filho);
#   • on_excluir(ave)         — exclusão (com a regra dos vínculos);
#   • on_consultar(ave)       — genealogia desta ave;
#   • on_voltar()             — volta para a tela anterior;
#   • on_abrir_acasalamento(registro_id) — detalhe de um acasalamento da ave.
# ============================================================
import flet as ft
from components.form import BotaoPrimario, botao_contorno, cartao, leitura_falhou, linha_dado, tela_fluxo, titulo_cartao
from config import (
    COLOR_ERROR,
    COLOR_SUCCESS,
    COLOR_TEXT,
    COLOR_WHITE,
    ENTRADA_ROTULOS,
    SAIDA_ROTULOS,
    SEXO_CORES,
    SEXO_ROTULOS,
)
from services import domain
from services.i18n import t


def _sexo_e_status(ave: dict) -> ft.Row:
    cor = SEXO_CORES.get(ave.get("sexo"), "#A1A1AA")
    no_plantel = not ave.get("saida_tipo")
    chip_sexo = ft.Container(
        padding=ft.padding.symmetric(horizontal=11, vertical=5),
        border_radius=ft.border_radius.all(20),
        bgcolor=cor,
        content=ft.Text(SEXO_ROTULOS.get(ave.get("sexo"), ""), size=10.5, color=COLOR_WHITE, weight=ft.FontWeight.BOLD),
    )
    chip_status = ft.Container(
        padding=ft.padding.symmetric(horizontal=11, vertical=5),
        border_radius=ft.border_radius.all(20),
        bgcolor=COLOR_SUCCESS if no_plantel else "#A1A1AA",
        content=ft.Text(domain.status_ave(ave), size=10.5, color=COLOR_WHITE, weight=ft.FontWeight.BOLD),
    )
    return ft.Row([chip_sexo, ft.Container(width=8), chip_status], spacing=0)


def AveFichaScreen(
    page: ft.Page, ave, store, on_editar, on_abrir_ave, on_excluir, on_consultar, on_voltar, on_abrir_acasalamento=None
) -> ft.Container:
    if ave is None:
        return tela_fluxo(
            page,
            t("Ave"),
            "",
            cartao(
                ft.Text(
                    t("Esta ave não está mais no plantel. Talvez tenha sido excluída ou alterada em outro aparelho."),
                    size=13.5,
                    color=COLOR_TEXT,
                )
            ),
            on_voltar=on_voltar,
        )

    ave_id = ave["id"]
    try:
        filhos = store.filhos_de(ave_id)
        acasalamentos = store.acasalamentos_de(ave_id)
    except Exception as err:
        leitura_falhou(err, "ficha da ave")
        filhos, acasalamentos = [], []
    pais = []
    for rotulo, campo in ((t("Pai"), "pai_id"), (t("Mãe"), "mae_id")):
        pai_id = ave.get(campo)
        if not pai_id:
            pais.append(linha_dado(rotulo, ""))
            continue
        pai = store.ave(pai_id)
        rotulo_pai = f"{domain.anilha(pai)} · {domain.nome_ave(pai)}" if pai else t("Ave não encontrada")
        pais.append(linha_dado(rotulo, rotulo_pai, ao_tocar=(lambda pid=pai_id: on_abrir_ave(pid)) if pai else None))

    blocos = [
        ft.Container(width=340, content=_sexo_e_status(ave)),
        cartao(
            *titulo_cartao(t("Dados")),
            linha_dado(t("Nome"), ave.get("nome") or "—"),
            linha_dado(t("Anilha"), domain.anilha(ave)),
            linha_dado(t("Sexo"), SEXO_ROTULOS.get(ave.get("sexo"), "")),
            linha_dado(t("Cor"), ave.get("cor") or ""),
            linha_dado(t("Nascimento"), domain.data_br(ave.get("data_nascimento"))),
        ),
        cartao(
            *titulo_cartao(t("Origem")),
            linha_dado(t("Entrada"), ENTRADA_ROTULOS.get(ave.get("entrada_tipo"), t("Não informada"))),
            linha_dado(t("Data da entrada"), domain.data_br(ave.get("entrada_data"))),
            linha_dado(t("Origem"), ave.get("origem") or ""),
        ),
        cartao(
            *titulo_cartao(t("Situação")),
            linha_dado(
                t("Situação"),
                t("No plantel") if not ave.get("saida_tipo") else SAIDA_ROTULOS.get(ave["saida_tipo"], ""),
            ),
            linha_dado(t("Data da saída"), domain.data_br(ave.get("saida_data"))),
        ),
    ]
    if ave.get("mating_id"):
        acasalamento = store.acasalamento(ave["mating_id"])
        if acasalamento:
            blocos.append(
                cartao(
                    *titulo_cartao(t("Acasalamento de origem")),
                    linha_dado(t("Gaiola"), acasalamento.get("gaiola") or "—"),
                    linha_dado(t("Juntou em"), domain.data_br(acasalamento.get("data_juntou"))),
                )
            )
    blocos.append(cartao(*titulo_cartao(t("Filiação")), *pais))
    if filhos:
        itens = [
            linha_dado(domain.anilha(f), f.get("nome") or "", ao_tocar=lambda fid=f["id"]: on_abrir_ave(fid))
            for f in domain.ordenar_aves(filhos)
        ]
        blocos.append(cartao(*titulo_cartao(t("Filhos ({a0})", a0=len(filhos))), *itens))
    if acasalamentos:
        itens = []
        for ac in sorted(acasalamentos, key=lambda m: m.get("data_juntou") or "", reverse=True):
            parceiro_id = ac.get("femea_id") if ac.get("macho_id") == ave_id else ac.get("macho_id")
            parceiro = store.ave(parceiro_id) if parceiro_id else None
            parceiro_txt = f"{domain.anilha(parceiro)}" if parceiro else "—"
            itens.append(
                linha_dado(
                    domain.rotulo_gaiola(ac),
                    t(
                        "{parceiro_txt} · juntou em {a0}",
                        parceiro_txt=parceiro_txt,
                        a0=domain.data_br(ac.get("data_juntou")) or "—",
                    ),
                    ao_tocar=(lambda m=ac: on_abrir_acasalamento(m["id"])) if on_abrir_acasalamento else None,
                )
            )
        blocos.append(
            cartao(
                *titulo_cartao(
                    t(
                        "Acasalamentos ({a0})",
                        a0=len(acasalamentos),
                    ),
                    t(
                        "Toque para ver a linha do tempo",
                    ),
                ),
                *itens,
            )
        )
    if ave.get("observacoes"):
        blocos.append(cartao(*titulo_cartao(t("Anotações")), ft.Text(ave["observacoes"], size=13.5, color=COLOR_TEXT)))

    # ---- ações
    def _editar(e=None):
        on_editar(ave)

    def _genealogia(e=None):
        on_consultar(ave)

    # Os botões ficam fora dos cartões, sobre o fundo escuro.
    editar_btn = BotaoPrimario(t("Editar ave"), _editar, sobre_escuro=True)
    genealogia_btn = botao_contorno(t("Ver genealogia"), ft.Icons.ACCOUNT_TREE, _genealogia)
    excluir_btn = ft.TextButton(
        t("Excluir esta ave"), style=ft.ButtonStyle(color=COLOR_ERROR), on_click=lambda e: on_excluir(ave)
    )

    blocos += [
        ft.Container(height=4),
        ft.Container(width=340, content=editar_btn.controle),
        ft.Container(height=8),
        ft.Container(width=340, content=genealogia_btn),
        ft.Container(height=4),
        excluir_btn,
    ]
    return tela_fluxo(page, domain.anilha(ave), domain.nome_ave(ave), *blocos, on_voltar=on_voltar)
