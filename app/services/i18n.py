# ============================================================
# services/i18n.py — Idioma do app e tradução dos textos
# ============================================================
# Os textos do app são escritos em português e traduzidos na saída:
# `t("Frase em português")` devolve a frase no idioma escolhido, e os
# `{nomes}` da frase são preenchidos pelos argumentos nomeados:
#   t("{a0} ave(s)", a0=quantidade)
#
# O português não tem catálogo: a própria frase é o texto. Os outros
# idiomas ficam em services/idiomas/<codigo>.py (um dicionário por idioma,
# com as mesmas frases em todos). O idioma é escolhido no app (as
# bandeiras, em components/idioma.py), fica guardado no aparelho e é
# informado ao servidor no cabeçalho Accept-Language: as mensagens de
# erro e os documentos que ele gera vêm no mesmo idioma.
#
# Toda tela é montada de novo quando abre, então basta trocar o idioma e
# remontar a tela aberta para o app inteiro mudar de língua na hora.
import json
from collections.abc import Mapping

from services import data_paths

IDIOMAS = (
    # código, nome, bandeira (assets/bandeiras), idioma do sistema (calendários e teclados)
    ("pt-BR", "Português (Brasil)", "br", "pt", "BR"),
    ("en", "English", "gb", "en", "GB"),
    ("es", "Español", "es", "es", "ES"),
    ("fr", "Français", "fr", "fr", "FR"),
    ("it", "Italiano", "it", "it", "IT"),
    ("de", "Deutsch", "de", "de", "DE"),
)
IDIOMA_PADRAO = "pt-BR"
# Como o app escreve as datas em cada idioma: (data, data com hora, dia e mês com a hora).
FORMATOS = {
    "pt-BR": ("%d/%m/%Y", "%d/%m/%Y %H:%M", "%d/%m %H:%M"),
    "en": ("%d/%m/%Y", "%d/%m/%Y %H:%M", "%d/%m %H:%M"),
    "es": ("%d/%m/%Y", "%d/%m/%Y %H:%M", "%d/%m %H:%M"),
    "fr": ("%d/%m/%Y", "%d/%m/%Y %H:%M", "%d/%m %H:%M"),
    "it": ("%d/%m/%Y", "%d/%m/%Y %H:%M", "%d/%m %H:%M"),
    "de": ("%d.%m.%Y", "%d.%m.%Y %H:%M", "%d.%m %H:%M"),
}

_idioma = IDIOMA_PADRAO
_catalogos = {}


class _Faltando(dict):
    """Deixa um `{nome}` sem valor como está, em vez de derrubar a tela."""

    def __missing__(self, chave: str) -> str:
        return "{" + chave + "}"


def idioma_ativo() -> str:
    """O idioma em vigor agora (o código, como em IDIOMAS: "pt-BR", "en"...)."""
    return _idioma


def idioma_valido(codigo) -> str | None:
    """Normaliza um código pedido ("PT-BR", "en-US", "de") para um dos idiomas do app.

    Devolve None quando o código não designa nenhum idioma do app.
    """
    if not codigo or not isinstance(codigo, str):
        return None
    codigo = codigo.strip().lower().replace("_", "-")
    if codigo.split("-")[0] == "pt":
        return "pt-BR"  # o único português do app
    # Só a língua ("en", "de") ou a língua com outro país ("en-US"): vale quando existe um só idioma
    # do app com ela.
    lingua = codigo.split("-")[0]
    candidatos = [dados[0] for dados in IDIOMAS if dados[0].split("-")[0] == lingua]
    return candidatos[0] if len(candidatos) == 1 else None


def definir_idioma(codigo) -> bool:
    """Troca o idioma do app. Devolve False quando o código não é de um idioma do app."""
    global _idioma
    valido = idioma_valido(codigo)
    if not valido:
        return False
    _idioma = valido
    return True


def gravar_idioma(codigo) -> None:
    """Guarda a escolha no aparelho (arquivo simples: não é dado sensível)."""
    try:
        data_paths.DATA_DIR.mkdir(parents=True, exist_ok=True)
        (data_paths.DATA_DIR / "idioma.json").write_text(json.dumps({"idioma": idioma_ativo()}), encoding="utf-8")
    except OSError as err:
        print(f"[IDIOMA] não foi possível guardar a escolha: {type(err).__name__}", flush=True)


def carregar_idioma() -> str:
    """Lê o idioma guardado e o põe em vigor; sem arquivo (ou ilegível), fica o padrão."""
    global _idioma
    try:
        texto = (data_paths.DATA_DIR / "idioma.json").read_text(encoding="utf-8")
        guardado = idioma_valido(json.loads(texto).get("idioma"))
    except (OSError, ValueError, AttributeError):
        guardado = None
    _idioma = guardado or IDIOMA_PADRAO
    return _idioma


def _dados_do_idioma(codigo: str):
    for dados in IDIOMAS:
        if dados[0] == codigo:
            return dados
    return IDIOMAS[0]


def bandeira_de(codigo: str) -> str:
    """O caminho da bandeira (em assets) do idioma."""
    return f"bandeiras/{_dados_do_idioma(codigo)[2]}.svg"


def nome_do_idioma(codigo: str) -> str:
    """O nome do idioma escrito nele mesmo ("Deutsch", "Français")."""
    return _dados_do_idioma(codigo)[1]


def locale_de(codigo: str):
    """(idioma, país) para os componentes nativos (calendário): ("pt", "BR")."""
    dados = _dados_do_idioma(codigo)
    return dados[3], dados[4]


def formato_de_data(com_hora: bool = False) -> str:
    """O formato de data do idioma em vigor, para strftime ("%d/%m/%Y"; na Alemanha, "%d.%m.%Y")."""
    return FORMATOS.get(_idioma, FORMATOS[IDIOMA_PADRAO])[1 if com_hora else 0]


def pagina_no_idioma(url: str) -> str:
    """O endereço de uma página do servidor (Termos, Privacidade, Cookies) no idioma do app.

    O navegador do aparelho não manda o idioma do app: a página lê `?lang=` e guarda a escolha.
    """
    separador = "&" if "?" in url else "?"
    return f"{url}{separador}lang={idioma_ativo()}"


def formato_de_hora_curta() -> str:
    """Dia, mês e hora, sem o ano ("%d/%m %H:%M"): a hora da última sincronização."""
    return FORMATOS.get(_idioma, FORMATOS[IDIOMA_PADRAO])[2]


def _catalogo(idioma: str) -> dict:
    if idioma not in _catalogos:
        if idioma == IDIOMA_PADRAO:
            _catalogos[idioma] = {}
        else:
            from importlib import import_module

            _catalogos[idioma] = import_module(f"services.idiomas.{idioma}").MENSAGENS
    return _catalogos[idioma]


def t(texto, /, **params):
    """Traduz `texto` (escrito em português) para o idioma ativo e preenche `{nomes}`.

    `texto` só é posicional: um campo chamado `texto` (t("… {texto}", texto=valor)) não colide com ele.
    """
    if not isinstance(texto, str):
        texto = str(texto)
    traduzido = _catalogo(_idioma).get(texto, texto)
    if not params:
        return traduzido
    return traduzido.format_map(_Faltando({nome: str(valor) for nome, valor in params.items()}))


class Rotulos(Mapping):
    """Tabela de códigos → frases em português (o sexo "M" → "Macho"), com o valor traduzido na consulta.

    Lê-se como um dicionário (rotulos.get("M", ""), rotulos[""]), mas cada valor sai por t() no
    idioma em vigor naquele momento: as tabelas ficam no corpo do módulo e, ainda assim, mudam de
    idioma quando o criador troca.
    """

    def __init__(self, textos: dict):
        self._textos = dict(textos)

    def __getitem__(self, chave: str) -> str:
        return t(self._textos[chave])

    def __iter__(self):
        return iter(self._textos)

    def __len__(self) -> int:
        return len(self._textos)

    def get(self, chave, padrao=""):
        try:
            return self[chave]
        except KeyError:
            return padrao
