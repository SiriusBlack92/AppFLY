# ============================================================
# screens/ave_form_screen.py — Cadastro e edição de ave
# ------------------------------------------------------------
# Formulário em cartões: identificação, filiação, entrada, saída e
# anotações — os campos da aba Lista da planilha. A saída só aparece
# ao editar (ave nova ainda não saiu do plantel).
# O main.py entrega:
#   • on_salvar(dados)       — grava no plantel e agenda o envio;
#   • on_excluir(ave_id)     — apaga a ave (respeitando a regra dos vínculos);
#   • on_excluida()          — o que fazer depois de excluir (voltar 2 telas);
#   • on_voltar()            — volta para a tela de onde veio.
# ============================================================
import flet as ft
from components.form import (
    BotaoPrimario,
    campo,
    cartao,
    confirmar_acao,
    leitura_falhou,
    rodar_acao,
    tela_fluxo,
    titulo_cartao,
)
from components.loading import snack_success
from components.pickers import CampoAve, CampoData, Escolha
from config import COLOR_ERROR, COLOR_TEXT_LIGHT, COLOR_VIOLET, ENTRADA_ROTULOS, SAIDA_ROTULOS, SEXO_ROTULOS
from services import domain
from services.i18n import t


# As opções dos seletores são montadas a cada cadastro aberto: o nome está no idioma em vigor.
def _opcoes_sexo() -> list:
    return [("", SEXO_ROTULOS[""]), ("M", SEXO_ROTULOS["M"]), ("F", SEXO_ROTULOS["F"])]


def _opcoes_entrada() -> list:
    return [("", t("Não informada"))] + [(chave, ENTRADA_ROTULOS[chave]) for chave in domain.ENTRADA_TIPOS[1:]]


def _opcoes_saida() -> list:
    return [("", t("Ainda no plantel"))] + [(chave, SAIDA_ROTULOS[chave]) for chave in domain.SAIDA_TIPOS[1:]]


def AveFormScreen(page: ft.Page, ave, store, ano: int, on_salvar, on_excluir, on_excluida, on_voltar) -> ft.Container:
    nova = ave is None
    if nova:
        inicial = dict(domain.nova_ave(), ano=ano)
        try:
            inicial["anilha"] = store.sugestao_anilha(ano)
        except Exception as err:
            leitura_falhou(err, "sugerir a anilha da ave nova")
            inicial["anilha"] = ""
        titulo, subtitulo = t("Nova ave"), ""
    else:
        inicial = dict(ave)
        titulo, subtitulo = t("Editar ave"), domain.anilha(ave)

    # ---- identificação
    f_anilha = campo(
        t("Anilha"),
        icone=ft.Icons.TAG,
        inicial=inicial.get("anilha") or "",
        autocorrect=False,
        capitalization=ft.TextCapitalization.CHARACTERS,
        dica=t("Sem espaços e em letra maiúscula"),
    )
    f_ano = campo(
        t("Ano"),
        icone=ft.Icons.CALENDAR_MONTH,
        inicial=str(inicial.get("ano") or ano),
        keyboard_type=ft.KeyboardType.NUMBER,
        autocorrect=False,
    )
    f_nome = campo(
        t("Nome"),
        icone=ft.Icons.PETS_OUTLINED,
        inicial=inicial.get("nome") or "",
        capitalization=ft.TextCapitalization.WORDS,
        dica=t("Opcional"),
    )
    f_sexo = Escolha(t("Sexo"), _opcoes_sexo(), inicial.get("sexo") or "")
    f_cor = campo(t("Cor"), icone=ft.Icons.PALETTE_OUTLINED, inicial=inicial.get("cor") or "")
    f_nasc = CampoData(
        page,
        t(
            "Data de nascimento",
        ),
        inicial.get("data_nascimento") or "",
        titulo=t(
            "Quando a ave nasceu?",
        ),
    )

    # ---- filiação
    c_pai = CampoAve(
        page, t("Pai"), store.aves, inicial.get("pai_id") or "", sexo="M", dica=t("Só aparecem aves macho")
    )
    c_mae = CampoAve(
        page, t("Mãe"), store.aves, inicial.get("mae_id") or "", sexo="F", dica=t("Só aparecem aves fêmea")
    )

    # ---- entrada e saída
    f_ent_tipo = Escolha(t("Entrada no plantel"), _opcoes_entrada(), inicial.get("entrada_tipo") or "")
    f_ent_data = CampoData(
        page, t("Data da entrada"), inicial.get("entrada_data") or "", titulo=t("Quando a ave entrou no plantel?")
    )
    f_origem = campo(
        t("Origem"),
        icone=ft.Icons.HOME_OUTLINED,
        inicial=inicial.get("origem") or "",
        dica=t("De quem veio ou em que canaril nasceu"),
    )
    f_sai_tipo = Escolha(t("Saída do plantel"), _opcoes_saida(), inicial.get("saida_tipo") or "")
    f_sai_data = CampoData(
        page, t("Data da saída"), inicial.get("saida_data") or "", titulo=t("Quando a ave saiu do plantel?")
    )

    # ---- anotações
    f_obs = campo(
        t("Anotações"),
        icone=ft.Icons.NOTES,
        inicial=inicial.get("observacoes") or "",
        multiline=True,
        min_lines=3,
        max_lines=6,
    )

    campos_por_nome = {
        "anilha": f_anilha,
        "ano": f_ano,
        "nome": f_nome,
        "sexo": f_sexo,
        "cor": f_cor,
        "data_nascimento": f_nasc,
        "pai_id": c_pai,
        "mae_id": c_mae,
        "entrada_tipo": f_ent_tipo,
        "entrada_data": f_ent_data,
        "origem": f_origem,
        "saida_tipo": f_sai_tipo,
        "saida_data": f_sai_data,
        "observacoes": f_obs,
    }

    def _dados() -> dict:
        return {
            "id": inicial.get("id") or "",
            "anilha": f_anilha.value,
            "ano": f_ano.value,
            "nome": f_nome.value,
            "sexo": f_sexo.valor,
            "cor": f_cor.value,
            "data_nascimento": f_nasc.valor,
            "pai_id": c_pai.valor,
            "mae_id": c_mae.valor,
            "entrada_tipo": f_ent_tipo.valor,
            "entrada_data": f_ent_data.valor,
            "origem": f_origem.value,
            "saida_tipo": f_sai_tipo.valor,
            "saida_data": f_sai_data.valor,
            "mating_id": inicial.get("mating_id") or "",
            "observacoes": f_obs.value,
        }

    def _salvar(e=None):
        def _pronto(_):
            snack_success(page, t("Ave cadastrada.") if nova else t("Alterações salvas."))
            on_voltar()

        rodar_acao(page, botao, lambda: on_salvar(_dados()), campos=campos_por_nome, ao_sucesso=_pronto)

    botao = BotaoPrimario(t("Salvar ave"), _salvar)

    # ---- exclusão (só ao editar): ave com filhos ou em acasalamento não sai
    def _excluir(e=None):
        try:
            motivo = domain.pode_excluir_ave(ave, store.aves(), store.acasalamentos())
        except Exception as err:
            # Sem o motivo, o diálogo comum segue (a exclusão reconfere a
            # regra no main); o porquê fica registrado.
            leitura_falhou(err, "conferir a exclusão da ave")
            motivo = ""
        if motivo:
            confirmar_acao(page, t("Não é possível excluir esta ave"), motivo, [(t("Entendi"), COLOR_VIOLET, None)])
            return

        def _pronto(_):
            snack_success(page, t("Ave excluída."))
            on_excluida()

        confirmar_acao(
            page,
            t("Excluir esta ave?"),
            t(
                "A ave some de todos os seus aparelhos. Se ela foi vendida, doada, trocada ou morreu, prefira "
                "registrar a saída: o histórico dela fica guardado.",
            ),
            [
                (t("Cancelar"), COLOR_TEXT_LIGHT, None),
                (
                    t("Excluir ave"),
                    COLOR_ERROR,
                    lambda: rodar_acao(page, None, lambda: on_excluir(ave["id"]), ao_sucesso=_pronto),
                ),
            ],
        )

    blocos = [
        cartao(*titulo_cartao(t("Identificação")), f_anilha, f_ano, f_nome, f_sexo.controle, f_cor, f_nasc.controle),
        cartao(*titulo_cartao(t("Filiação"), t("Opcional: liga a ave ao pai e à mãe")), c_pai.controle, c_mae.controle),
        cartao(*titulo_cartao(t("Entrada no plantel")), f_ent_tipo.controle, f_ent_data.controle, f_origem),
    ]
    if not nova:
        blocos.append(
            cartao(
                *titulo_cartao(t("Saída do plantel"), t("Ao informar a saída, a ave deixa de contar no plantel")),
                f_sai_tipo.controle,
                f_sai_data.controle,
            )
        )
    blocos.append(cartao(*titulo_cartao(t("Anotações")), f_obs))
    blocos.append(ft.Container(padding=ft.padding.symmetric(horizontal=10), content=botao.controle))
    if not nova:
        blocos.append(
            ft.Container(
                padding=ft.padding.only(top=2, bottom=6),
                content=ft.TextButton(
                    t(
                        "Excluir esta ave",
                    ),
                    style=ft.ButtonStyle(color=COLOR_ERROR),
                    on_click=_excluir,
                ),
            )
        )

    return tela_fluxo(page, titulo, subtitulo, *blocos, on_voltar=on_voltar)
