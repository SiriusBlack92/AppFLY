# ============================================================
# screens/profile_screen.py — Perfil do criador
# ------------------------------------------------------------
# Preferências que vão no cabeçalho dos PDFs e sugerem a próxima
# anilha ao registrar filhotes. Ficam no plantel (registro "prefs") e
# sincronizam como qualquer outro dado.
#   • on_salvar(dados) — grava no plantel e agenda o envio.
# ============================================================
import flet as ft
from components.form import BotaoPrimario, aviso, campo, cartao, limpar_erros, rodar_acao, tela_fluxo, titulo_cartao
from components.loading import snack_success
from services import domain
from services.api_client import APIError
from services.i18n import Rotulos, t

_ROTULOS = Rotulos(
    {
        "nome_criador": "Nome do criador",
        "nome_canaril": "Nome do canaril",
        "clube": "Clube",
        "sigla_anilha": "Sigla da anilha",
        "numero_criador": "Nº do criador",
    }
)
_DICAS = Rotulos(
    {
        "sigla_anilha": "Letras do início da anilha (ex.: CIC)",
        "numero_criador": "Número do criador/sócio na anilha",
    }
)


def ProfileScreen(page: ft.Page, preferencias: dict, on_salvar, on_voltar) -> ft.Container:
    campos = {}
    for nome, rotulo in _ROTULOS.items():
        extras = {}
        if nome in ("sigla_anilha", "numero_criador"):
            extras = dict(autocorrect=False, capitalization=ft.TextCapitalization.CHARACTERS)
        campos[nome] = campo(rotulo, dica=_DICAS.get(nome, ""), inicial=(preferencias or {}).get(nome) or "", **extras)

    def _salvar(e=None):
        limpar_erros(*campos.values())
        dados = {nome: (campo_.value or "") for nome, campo_ in campos.items()}
        erros = {}
        try:
            domain.validar_prefs(dados)
        except domain.ValidationError as exc:
            erros = exc.erros
        for nome, mensagem in erros.items():
            campos[nome].error = mensagem
        if erros:
            page.update()
            return

        def _gravar():
            try:
                return on_salvar(dados)
            except domain.ValidationError as exc:
                raise APIError(t("Confira os campos informados."), campos=exc.erros) from exc

        def _pronto(_):
            snack_success(page, t("Perfil do criador salvo."))
            on_voltar()

        rodar_acao(page, botao, _gravar, campos=campos, ao_sucesso=_pronto)

    botao = BotaoPrimario(t("Salvar"), _salvar)

    return tela_fluxo(
        page,
        t("Perfil do criador"),
        t("Identidade nos relatórios e nas anilhas"),
        cartao(
            *titulo_cartao(t("Dados do criador")),
            *[campos[nome] for nome in _ROTULOS],
            botao.controle,
        ),
        aviso(
            t(
                "Estes dados aparecem no cabeçalho do pedigree em PDF. A sigla e o número do criador são usados para "
                "sugerir a próxima anilha quando você registra filhotes.",
            ),
            icone=ft.Icons.INFO_OUTLINE,
        ),
        on_voltar=on_voltar,
    )
