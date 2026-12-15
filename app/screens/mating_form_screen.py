# ============================================================
# screens/mating_form_screen.py — Cadastro e edição de acasalamento
# ------------------------------------------------------------
# Formulário em cartões: casal (gaiola, macho, fêmea), etapas da
# reprodução (as datas da ficha de anotações, ovos e filhotes) e
# observações — os campos da aba de reprodução da planilha.
# O main.py entrega:
#   • acasalamento           — None para cadastro, o registro para editar;
#   • on_salvar(dados)       — grava no plantel e agenda o envio;
#   • on_excluir(registro_id) — apaga o acasalamento;
#   • on_excluida()          — o que fazer depois de excluir;
#   • on_voltar()            — volta para a tela de onde veio.
# ============================================================
import flet as ft
from components.form import BotaoPrimario, campo, cartao, confirmar_acao, rodar_acao, tela_fluxo, titulo_cartao
from components.loading import snack_success
from components.pickers import CampoAve, CampoData
from config import COLOR_ERROR, COLOR_TEXT_LIGHT
from services import domain


def MatingFormScreen(page: ft.Page, acasalamento, store, on_salvar, on_excluir, on_excluida, on_voltar) -> ft.Container:
    nova = acasalamento is None
    inicial = dict(domain.novo_acasalamento()) if nova else dict(acasalamento)
    titulo, subtitulo = (
        ("Novo acasalamento", "") if nova else ("Editar acasalamento", domain.rotulo_gaiola(acasalamento))
    )

    # ---- casal
    f_gaiola = campo(
        "Gaiola",
        icone=ft.Icons.HOME_OUTLINED,
        inicial=inicial.get("gaiola") or "",
        dica="Opcional: número ou nome da gaiola",
    )
    c_macho = CampoAve(
        page, "Macho", store.aves, inicial.get("macho_id") or "", sexo="M", dica="Só aparecem aves macho"
    )
    c_femea = CampoAve(
        page, "Fêmea", store.aves, inicial.get("femea_id") or "", sexo="F", dica="Só aparecem aves fêmea"
    )

    # ---- etapas, na ordem da ficha de anotações
    def _data(nome):
        return CampoData(
            page, domain.ROTULO_DATA_ACASALAMENTO[nome], inicial.get(nome) or "", titulo="Qual foi a data?"
        )

    d_juntou, d_postura, d_choca = _data("data_juntou"), _data("data_postura"), _data("data_choca")
    d_nasc, d_separacao = _data("data_nascimento"), _data("data_separacao")
    f_ovos = campo(
        "Nº de ovos",
        icone=ft.Icons.EGG_OUTLINED,
        inicial=str(inicial.get("num_ovos") or ""),
        keyboard_type=ft.KeyboardType.NUMBER,
        autocorrect=False,
    )
    f_filhotes = campo(
        "Nº de filhotes",
        icone=ft.Icons.PETS_OUTLINED,
        inicial=str(inicial.get("num_filhotes") or ""),
        keyboard_type=ft.KeyboardType.NUMBER,
        autocorrect=False,
        dica="Ou registre cada filhote pelo detalhe do acasalamento",
    )
    f_obs = campo(
        "Observações",
        icone=ft.Icons.NOTES,
        inicial=inicial.get("observacoes") or "",
        multiline=True,
        min_lines=3,
        max_lines=6,
    )

    campos_por_nome = {
        "gaiola": f_gaiola,
        "macho_id": c_macho,
        "femea_id": c_femea,
        "data_juntou": d_juntou,
        "data_postura": d_postura,
        "data_choca": d_choca,
        "data_nascimento": d_nasc,
        "data_separacao": d_separacao,
        "num_ovos": f_ovos,
        "num_filhotes": f_filhotes,
        "observacoes": f_obs,
    }

    def _dados() -> dict:
        return {
            "id": inicial.get("id") or "",
            "gaiola": f_gaiola.value,
            "macho_id": c_macho.valor,
            "femea_id": c_femea.valor,
            "data_juntou": d_juntou.valor,
            "data_postura": d_postura.valor,
            "data_choca": d_choca.valor,
            "data_nascimento": d_nasc.valor,
            "data_separacao": d_separacao.valor,
            "num_ovos": f_ovos.value,
            "num_filhotes": f_filhotes.value,
            "observacoes": f_obs.value,
        }

    def _salvar(e=None):
        def _pronto(_):
            snack_success(page, "Acasalamento cadastrado." if nova else "Alterações salvas.")
            on_voltar()

        rodar_acao(page, botao, lambda: on_salvar(_dados()), campos=campos_por_nome, ao_sucesso=_pronto)

    botao = BotaoPrimario("Salvar acasalamento", _salvar)

    blocos = [
        cartao(*titulo_cartao("Casal"), f_gaiola, c_macho.controle, c_femea.controle),
        cartao(
            *titulo_cartao("Etapas", "Preencha conforme forem acontecendo"),
            d_juntou.controle,
            d_postura.controle,
            f_ovos,
            d_choca.controle,
            d_nasc.controle,
            f_filhotes,
            d_separacao.controle,
        ),
        cartao(*titulo_cartao("Observações"), f_obs),
        ft.Container(padding=ft.padding.symmetric(horizontal=10), content=botao.controle),
    ]

    if not nova:

        def _excluir(e=None):
            def _pronto(_):
                snack_success(page, "Acasalamento excluído.")
                on_excluida()

            confirmar_acao(
                page,
                "Excluir este acasalamento?",
                "Os filhotes continuam cadastrados, com pai e mãe. Só o vínculo com "
                "a gaiola é removido. Não tem como desfazer.",
                [
                    ("Cancelar", COLOR_TEXT_LIGHT, None),
                    (
                        "Excluir acasalamento",
                        COLOR_ERROR,
                        lambda: rodar_acao(page, None, lambda: on_excluir(acasalamento["id"]), ao_sucesso=_pronto),
                    ),
                ],
            )

        blocos.append(
            ft.Container(
                padding=ft.padding.only(top=2, bottom=6),
                content=ft.TextButton(
                    "Excluir acasalamento", style=ft.ButtonStyle(color=COLOR_ERROR), on_click=_excluir
                ),
            )
        )

    return tela_fluxo(page, titulo, subtitulo, *blocos, on_voltar=on_voltar)
