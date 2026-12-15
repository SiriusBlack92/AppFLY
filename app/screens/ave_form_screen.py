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

from components.form import (BotaoPrimario, cartao, campo, rodar_acao,
                             tela_fluxo, titulo_cartao)
from components.loading import snack_success
from components.pickers import CampoAve, CampoData, Escolha
from config import (COLOR_ERROR, COLOR_TEXT_LIGHT, COLOR_VIOLET,
                    ENTRADA_ROTULOS, SAIDA_ROTULOS, SEXO_ROTULOS)
from services import diagnostico, domain

OPCOES_SEXO = [("", SEXO_ROTULOS[""]), ("M", SEXO_ROTULOS["M"]),
               ("F", SEXO_ROTULOS["F"])]
OPCOES_ENTRADA = [("", "Não informada")] + [
    (chave, ENTRADA_ROTULOS[chave]) for chave in ("COMPRA", "NASCIMENTO", "DOACAO", "TROCA")]
OPCOES_SAIDA = [("", "Ainda no plantel")] + [
    (chave, SAIDA_ROTULOS[chave]) for chave in ("VENDA", "OBITO", "DOACAO", "TROCA")]


def AveFormScreen(page: ft.Page, ave, store, ano: int, on_salvar, on_excluir,
                  on_excluida, on_voltar) -> ft.Container:
    nova = ave is None
    if nova:
        inicial = dict(domain.nova_ave(), ano=ano)
        try:
            inicial["anilha"] = store.sugestao_anilha(ano)
        except Exception:
            inicial["anilha"] = ""
        titulo, subtitulo = "Nova ave", ""
    else:
        inicial = dict(ave)
        titulo, subtitulo = "Editar ave", domain.anilha(ave)

    # ---- identificação
    f_anilha = campo("Anilha", icone=ft.Icons.TAG, inicial=inicial.get("anilha") or "",
                     autocorrect=False, capitalization=ft.TextCapitalization.CHARACTERS,
                     dica="Sem espaços e em letra maiúscula")
    f_ano = campo("Ano", icone=ft.Icons.CALENDAR_MONTH,
                  inicial=str(inicial.get("ano") or ano),
                  keyboard_type=ft.KeyboardType.NUMBER, autocorrect=False)
    f_nome = campo("Nome", icone=ft.Icons.PETS_OUTLINED, inicial=inicial.get("nome") or "",
                   capitalization=ft.TextCapitalization.WORDS, dica="Opcional")
    f_sexo = Escolha("Sexo", OPCOES_SEXO, inicial.get("sexo") or "")
    f_cor = campo("Cor", icone=ft.Icons.PALETTE_OUTLINED, inicial=inicial.get("cor") or "")
    f_nasc = CampoData(page, "Data de nascimento", inicial.get("data_nascimento") or "",
                       titulo="Quando a ave nasceu?")

    # ---- filiação
    c_pai = CampoAve(page, "Pai", store.aves, inicial.get("pai_id") or "", sexo="M",
                     dica="Só aparecem aves macho")
    c_mae = CampoAve(page, "Mãe", store.aves, inicial.get("mae_id") or "", sexo="F",
                     dica="Só aparecem aves fêmea")

    # ---- entrada e saída
    f_ent_tipo = Escolha("Entrada no plantel", OPCOES_ENTRADA,
                         inicial.get("entrada_tipo") or "")
    f_ent_data = CampoData(page, "Data da entrada", inicial.get("entrada_data") or "",
                           titulo="Quando a ave entrou no plantel?")
    f_origem = campo("Origem", icone=ft.Icons.HOME_OUTLINED,
                     inicial=inicial.get("origem") or "",
                     dica="De quem veio ou em que canaril nasceu")
    f_sai_tipo = Escolha("Saída do plantel", OPCOES_SAIDA, inicial.get("saida_tipo") or "")
    f_sai_data = CampoData(page, "Data da saída", inicial.get("saida_data") or "",
                           titulo="Quando a ave saiu do plantel?")

    # ---- anotações
    f_obs = campo("Anotações", icone=ft.Icons.NOTES,
                  inicial=inicial.get("observacoes") or "",
                  multiline=True, min_lines=3, max_lines=6)

    campos_por_nome = {
        "anilha": f_anilha, "ano": f_ano, "nome": f_nome, "sexo": f_sexo, "cor": f_cor,
        "data_nascimento": f_nasc, "pai_id": c_pai, "mae_id": c_mae,
        "entrada_tipo": f_ent_tipo, "entrada_data": f_ent_data, "origem": f_origem,
        "saida_tipo": f_sai_tipo, "saida_data": f_sai_data, "observacoes": f_obs,
    }

    def _dados() -> dict:
        return {
            "id": inicial.get("id") or "",
            "anilha": f_anilha.value, "ano": f_ano.value, "nome": f_nome.value,
            "sexo": f_sexo.valor, "cor": f_cor.value,
            "data_nascimento": f_nasc.valor,
            "pai_id": c_pai.valor, "mae_id": c_mae.valor,
            "entrada_tipo": f_ent_tipo.valor, "entrada_data": f_ent_data.valor,
            "origem": f_origem.value,
            "saida_tipo": f_sai_tipo.valor, "saida_data": f_sai_data.valor,
            "mating_id": inicial.get("mating_id") or "",
            "observacoes": f_obs.value,
        }

    def _salvar(e=None):
        def _pronto(_):
            snack_success(page, "Ave cadastrada." if nova else "Alterações salvas.")
            on_voltar()

        rodar_acao(page, botao, lambda: on_salvar(_dados()), campos=campos_por_nome,
                   ao_sucesso=_pronto)

    botao = BotaoPrimario("Salvar ave", _salvar)

    # ---- exclusão (só ao editar): ave com filhos ou em acasalamento não sai
    def _confirmar(titulo, texto, acoes):
        dlg_holder = {}

        def _fechar():
            if dlg_holder["dlg"]:
                page.close(dlg_holder["dlg"])

        def _botao(rotulo, cor, callback):
            def _run(ev):
                _fechar()
                if callback:
                    # A resposta do criador fica no diagnóstico se algo cair.
                    with diagnostico.fazendo(rotulo):
                        callback()
            return ft.TextButton(rotulo, style=ft.ButtonStyle(color=cor), on_click=_run)

        dlg = ft.AlertDialog(
            modal=True, bgcolor="#1F2937",
            title=ft.Text(titulo, color="#FFFFFF", weight=ft.FontWeight.BOLD),
            content=ft.Text(texto, size=13.5, color="#E5E7EB"),
            actions=[_botao(*acao) for acao in acoes],
        )
        dlg_holder["dlg"] = dlg
        page.open(dlg)

    def _excluir(e=None):
        try:
            motivo = domain.pode_excluir_ave(ave, store.aves(), store.acasalamentos())
        except Exception:
            motivo = ""
        if motivo:
            _confirmar("Não é possível excluir esta ave", motivo,
                       [("Entendi", COLOR_VIOLET, None)])
            return

        def _pronto(_):
            snack_success(page, "Ave excluída.")
            on_excluida()

        _confirmar(
            "Excluir esta ave?",
            "A ave some de todos os seus aparelhos. Se ela foi vendida, doada, trocada "
            "ou morreu, prefira registrar a saída: o histórico dela fica guardado.",
            [("Cancelar", COLOR_TEXT_LIGHT, None),
             ("Excluir ave", COLOR_ERROR, lambda: rodar_acao(
                 page, None, lambda: on_excluir(ave["id"]), ao_sucesso=_pronto))])

    blocos = [
        cartao(*titulo_cartao("Identificação"), f_anilha, f_ano, f_nome,
               f_sexo.controle, f_cor, f_nasc.controle),
        cartao(*titulo_cartao("Filiação", "Opcional: liga a ave ao pai e à mãe"),
               c_pai.controle, c_mae.controle),
        cartao(*titulo_cartao("Entrada no plantel"), f_ent_tipo.controle,
               f_ent_data.controle, f_origem),
    ]
    if not nova:
        blocos.append(cartao(
            *titulo_cartao("Saída do plantel",
                           "Ao informar a saída, a ave deixa de contar no plantel"),
            f_sai_tipo.controle, f_sai_data.controle))
    blocos.append(cartao(*titulo_cartao("Anotações"), f_obs))
    blocos.append(ft.Container(padding=ft.padding.symmetric(horizontal=10),
                               content=botao.controle))
    if not nova:
        blocos.append(ft.Container(
            padding=ft.padding.only(top=2, bottom=6),
            content=ft.TextButton("Excluir esta ave",
                                  style=ft.ButtonStyle(color=COLOR_ERROR),
                                  on_click=_excluir)))

    return tela_fluxo(page, titulo, subtitulo, *blocos, on_voltar=on_voltar)
