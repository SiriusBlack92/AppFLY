# ============================================================
# screens/filhotes_screen.py — Registrar filhotes do acasalamento
# ------------------------------------------------------------
# Cada filhote vira uma ave do plantel, já ligada ao pai, à mãe e ao
# acasalamento, com a anilha seguinte do modelo do criador já sugerida.
# Um lote só entra inteiro: se um filhote tem erro (anilha repetida, por
# exemplo), nada é gravado e o campo errado é apontado.
# O main.py entrega:
#   • acasalamento                    — de onde vêm pai, mãe e a data de nascimento;
#   • on_salvar(registro_id, filhotes) — grava o lote e agenda o envio;
#   • on_voltar()                     — volta ao detalhe do acasalamento.
# ============================================================
from datetime import date

import flet as ft
from components.form import BotaoPrimario, campo, cartao, link, rodar_acao, tela_fluxo, titulo_cartao
from components.loading import snack_error, snack_success
from components.pickers import Escolha
from config import COLOR_WHITE, SEXO_ROTULOS
from services import domain
from services.i18n import t

MAX_FILHOTES = 20


def _opcoes_sexo() -> list:
    """As opções de sexo, com o nome no idioma em vigor."""
    return [("", SEXO_ROTULOS[""]), ("M", SEXO_ROTULOS["M"]), ("F", SEXO_ROTULOS["F"])]


def FilhotesScreen(page: ft.Page, acasalamento, store, on_salvar, on_voltar) -> ft.Container:
    if acasalamento is None:
        return tela_fluxo(
            page,
            t("Registrar filhotes"),
            "",
            cartao(
                ft.Text(
                    t("Este acasalamento não existe mais. Talvez tenha sido excluído ou alterado em outro aparelho."),
                    size=13.5,
                    color="#09090B",
                )
            ),
            on_voltar=on_voltar,
        )

    # Ano dos filhotes: o do nascimento informado no acasalamento, ou o atual.
    ano = date.today().year
    nascimento = str(acasalamento.get("data_nascimento") or "")
    if nascimento[:4].isdigit():
        ano = int(nascimento[:4])

    campos_por_nome = {}
    linhas = ft.Column(spacing=0, tight=True)
    contador = {"n": 0}

    def _sugestao(numero: int) -> str:
        try:
            return store.sugestoes_de_anilha(ano, numero)[-1]
        except Exception:
            return ""

    def _adicionar(e=None):
        numero = contador["n"] + 1
        if numero > MAX_FILHOTES:
            return
        contador["n"] = numero
        f_anilha = campo(
            t("Anilha"),
            icone=ft.Icons.TAG,
            inicial=_sugestao(numero),
            capitalization=ft.TextCapitalization.CHARACTERS,
            autocorrect=False,
            dica=t("Sem espaços e em letra maiúscula"),
        )
        f_ano = campo(
            t("Ano"),
            icone=ft.Icons.CALENDAR_MONTH,
            inicial=str(ano),
            keyboard_type=ft.KeyboardType.NUMBER,
            autocorrect=False,
        )
        f_nome = campo(
            t("Nome"), icone=ft.Icons.PETS_OUTLINED, capitalization=ft.TextCapitalization.WORDS, dica=t("Opcional")
        )
        f_sexo = Escolha(t("Sexo"), _opcoes_sexo(), "")
        f_cor = campo(t("Cor"), icone=ft.Icons.PALETTE_OUTLINED)
        for nome, controle in (
            ("anilha", f_anilha),
            ("ano", f_ano),
            ("nome", f_nome),
            ("sexo", f_sexo),
            ("cor", f_cor),
        ):
            campos_por_nome[f"{nome}_{numero}"] = controle
        linhas.controls.append(
            cartao(
                *titulo_cartao(
                    t(
                        "Filhote {numero}",
                        numero=numero,
                    )
                ),
                f_anilha,
                f_ano,
                f_nome,
                f_sexo.controle,
                f_cor,
            )
        )
        adicionar.visible = numero < MAX_FILHOTES
        page.update()

    def _dados() -> list:
        filhotes = []
        for numero in range(1, contador["n"] + 1):

            def valor(nome, n=numero):
                return campos_por_nome[f"{nome}_{n}"]

            filhotes.append(
                {
                    "anilha": valor("anilha").value,
                    "ano": valor("ano").value,
                    "nome": valor("nome").value,
                    "sexo": valor("sexo").valor,
                    "cor": valor("cor").value,
                }
            )
        return filhotes

    def _salvar(e=None):
        if not contador["n"]:
            snack_error(page, t("Adicione pelo menos um filhote."))
            return

        def _pronto(criadas):
            snack_success(page, t("{a0} filhote(s) cadastrado(s).", a0=len(criadas)))
            on_voltar()

        rodar_acao(
            page, botao, lambda: on_salvar(acasalamento["id"], _dados()), campos=campos_por_nome, ao_sucesso=_pronto
        )

    # O botão e o link ficam fora do cartão, sobre o fundo escuro da ficha.
    botao = BotaoPrimario(t("Salvar filhotes"), _salvar, sobre_escuro=True)
    adicionar = ft.Container(
        padding=ft.padding.symmetric(horizontal=16, vertical=8),
        content=ft.Row(
            [link(t("Adicionar filhote"), _adicionar, cor=COLOR_WHITE)], alignment=ft.MainAxisAlignment.CENTER
        ),
    )

    macho = store.ave(acasalamento.get("macho_id") or "") if acasalamento.get("macho_id") else None
    femea = store.ave(acasalamento.get("femea_id") or "") if acasalamento.get("femea_id") else None
    _adicionar()
    return tela_fluxo(
        page,
        t("Registrar filhotes"),
        f"{domain.rotulo_gaiola(acasalamento)} · {domain.anilha(macho)} × {domain.anilha(femea)}",
        cartao(
            *titulo_cartao(t("Filhotes desta gaiola"), t("Cada um vira uma ave do plantel, ligada ao pai e à mãe")),
            ft.Text(
                t(
                    "Pai e mãe são do acasalamento; a data de nascimento é a informada nele. A anilha vem sugerida "
                    "pelo modelo do seu Perfil.",
                ),
                size=12.5,
                color="#71717A",
            ),
        ),
        linhas,
        adicionar,
        ft.Container(padding=ft.padding.symmetric(horizontal=10), content=botao.controle),
        on_voltar=on_voltar,
    )
