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

from components.form import (BotaoPrimario, cartao, linha_dado, tela_fluxo,
                             titulo_cartao)
from config import (COLOR_ERROR, COLOR_TEXT, COLOR_VIOLET, COLOR_WHITE,
                    ENTRADA_ROTULOS, SEXO_CORES, SEXO_ROTULOS, SAIDA_ROTULOS)
from services import domain


def _sexo_e_status(ave: dict) -> ft.Row:
    cor = SEXO_CORES.get(ave.get("sexo"), "#9CA3AF")
    no_plantel = not ave.get("saida_tipo")
    chip_sexo = ft.Container(
        padding=ft.padding.symmetric(horizontal=11, vertical=5),
        border_radius=ft.border_radius.all(20), bgcolor=cor,
        content=ft.Text(SEXO_ROTULOS.get(ave.get("sexo"), ""), size=10.5,
                        color=COLOR_WHITE, weight=ft.FontWeight.BOLD),
    )
    chip_status = ft.Container(
        padding=ft.padding.symmetric(horizontal=11, vertical=5),
        border_radius=ft.border_radius.all(20),
        bgcolor="#10B981" if no_plantel else "#9CA3AF",
        content=ft.Text(domain.status_ave(ave), size=10.5, color=COLOR_WHITE,
                        weight=ft.FontWeight.BOLD),
    )
    return ft.Row([chip_sexo, ft.Container(width=8), chip_status], spacing=0)


def AveFichaScreen(page: ft.Page, ave, store, on_editar, on_abrir_ave, on_excluir,
                   on_consultar, on_voltar, on_abrir_acasalamento=None) -> ft.Container:
    if ave is None:
        return tela_fluxo(
            page, "Ave", "",
            cartao(ft.Text("Esta ave não está mais no plantel. Talvez tenha sido "
                           "excluída ou alterada em outro aparelho.",
                           size=13.5, color=COLOR_TEXT)),
            on_voltar=on_voltar)

    ave_id = ave["id"]
    try:
        filhos = store.filhos_de(ave_id)
        acasalamentos = store.acasalamentos_de(ave_id)
    except Exception as err:
        print(f"[FICHA] leitura do plantel: {type(err).__name__}", flush=True)
        filhos, acasalamentos = [], []
    pais = []
    for rotulo, campo in (("Pai", "pai_id"), ("Mãe", "mae_id")):
        pai_id = ave.get(campo)
        if not pai_id:
            pais.append(linha_dado(rotulo, ""))
            continue
        pai = store.ave(pai_id)
        rotulo_pai = (f"{domain.anilha(pai)} · {domain.nome_ave(pai)}" if pai
                      else "Ave não encontrada")
        pais.append(linha_dado(rotulo, rotulo_pai,
                               ao_tocar=(lambda pid=pai_id: on_abrir_ave(pid)) if pai else None))

    blocos = [
        ft.Container(width=340, content=_sexo_e_status(ave)),
        cartao(*titulo_cartao("Dados"),
               linha_dado("Nome", ave.get("nome") or "—"),
               linha_dado("Anilha", domain.anilha(ave)),
               linha_dado("Sexo", SEXO_ROTULOS.get(ave.get("sexo"), "")),
               linha_dado("Cor", ave.get("cor") or ""),
               linha_dado("Nascimento", domain.data_br(ave.get("data_nascimento")))),
        cartao(*titulo_cartao("Origem"),
               linha_dado("Entrada", ENTRADA_ROTULOS.get(ave.get("entrada_tipo"), "Não informada")),
               linha_dado("Data da entrada", domain.data_br(ave.get("entrada_data"))),
               linha_dado("Origem", ave.get("origem") or "")),
        cartao(*titulo_cartao("Situação"),
               linha_dado("Situação", "No plantel" if not ave.get("saida_tipo")
                          else SAIDA_ROTULOS.get(ave["saida_tipo"], "")),
               linha_dado("Data da saída", domain.data_br(ave.get("saida_data")))),
    ]
    if ave.get("mating_id"):
        acasalamento = store.acasalamento(ave["mating_id"])
        if acasalamento:
            blocos.append(cartao(*titulo_cartao("Acasalamento de origem"),
                                 linha_dado("Gaiola", acasalamento.get("gaiola") or "—"),
                                 linha_dado("Juntou em", domain.data_br(acasalamento.get("data_juntou")))))
    blocos.append(cartao(*titulo_cartao("Filiação"), *pais))
    if filhos:
        itens = [linha_dado(domain.anilha(f), f.get("nome") or "",
                            ao_tocar=lambda fid=f["id"]: on_abrir_ave(fid))
                 for f in domain.ordenar_aves(filhos)]
        blocos.append(cartao(*titulo_cartao(f"Filhos ({len(filhos)})"), *itens))
    if acasalamentos:
        itens = []
        for ac in sorted(acasalamentos, key=lambda m: m.get("data_juntou") or "", reverse=True):
            parceiro_id = ac.get("femea_id") if ac.get("macho_id") == ave_id else ac.get("macho_id")
            parceiro = store.ave(parceiro_id) if parceiro_id else None
            parceiro_txt = (f"{domain.anilha(parceiro)}" if parceiro else "—")
            itens.append(linha_dado(domain.rotulo_gaiola(ac),
                                   f"{parceiro_txt} · juntou em "
                                   f"{domain.data_br(ac.get('data_juntou')) or '—'}",
                                   ao_tocar=(lambda m=ac: on_abrir_acasalamento(m["id"]))
                                   if on_abrir_acasalamento else None))
        blocos.append(cartao(*titulo_cartao(f"Acasalamentos ({len(acasalamentos)})",
                                            "Toque para ver a linha do tempo"),
                             *itens))
    if ave.get("observacoes"):
        blocos.append(cartao(*titulo_cartao("Anotações"),
                             ft.Text(ave["observacoes"], size=13.5, color=COLOR_TEXT)))

    # ---- ações
    def _editar(e=None):
        on_editar(ave)

    def _genealogia(e=None):
        on_consultar(ave)

    editar_btn = BotaoPrimario("Editar ave", _editar)
    genealogia_btn = ft.Container(
        height=46, border_radius=ft.border_radius.all(14), bgcolor=COLOR_WHITE,
        border=ft.border.all(1.2, COLOR_VIOLET), ink=True, on_click=_genealogia,
        content=ft.Row([ft.Icon(ft.Icons.ACCOUNT_TREE, size=19, color=COLOR_VIOLET),
                        ft.Text("Ver genealogia", size=14, weight=ft.FontWeight.W_700,
                                color=COLOR_VIOLET)],
                       alignment=ft.MainAxisAlignment.CENTER, spacing=8),
    )
    excluir_btn = ft.TextButton("Excluir esta ave",
                                style=ft.ButtonStyle(color=COLOR_ERROR),
                                on_click=lambda e: on_excluir(ave))

    blocos += [
        ft.Container(height=4),
        ft.Container(width=340, content=editar_btn.controle),
        ft.Container(height=8),
        ft.Container(width=340, content=genealogia_btn),
        ft.Container(height=4),
        excluir_btn,
    ]
    return tela_fluxo(page, domain.anilha(ave), domain.nome_ave(ave), *blocos,
                      on_voltar=on_voltar)
