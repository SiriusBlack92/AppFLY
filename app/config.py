# ============================================================
# config.py — Identidade visual do AppFLY
# ============================================================

# ------------------------------------------------------------
# Endpoints
# ------------------------------------------------------------
# Desenvolvimento aponta para o servidor local (manage.py runserver).
# O build de release (tools/build_release.py) troca estas linhas
# pelos endereços de produção antes de empacotar o app.
API_BASE_URL = "http://127.0.0.1:8000/api/v1"
PRIVACY_URL = "http://127.0.0.1:8000/privacidade"
TERMOS_URL = "http://127.0.0.1:8000/termos"
COOKIES_URL = "http://127.0.0.1:8000/cookies"
ACCOUNT_DELETION_URL = "http://127.0.0.1:8000/excluir-conta"
EM_PRODUCAO = False

# Informações do App
APP_NAME = "AppFLY"
APP_SUBTITLE = "Controle de Plantel"
APP_VERSION = "0.1.0"

# ============================================================
# PALETA DO APPFLY: preto, branco e cinza, com cor só onde ela significa algo
# ============================================================
# A mesma paleta do site (PlataformaFLY/frontend/src/styles/tokens.css): uma
# família só de neutros, sem tom azulado. O destaque é o preto sobre o fundo
# claro e o branco sobre o fundo escuro (cabeçalho, diálogos, telas de conta).
# As cores ficam para o que significa alguma coisa: situação (verde, âmbar,
# vermelho, azul) e sexo.

# Cores de Marca
COLOR_PRETO = "#09090B"  # o destaque da marca: botões, links, foco, ícones sobre fundo claro
COLOR_BLUE = "#2563EB"  # Azul Royal

# Superfícies e Fundo
COLOR_SURFACE = "#09090B"  # Preto profundo (cabeçalho, fundo das telas de conta, diálogos)
COLOR_SURFACE_LIGHT = "#27272A"  # Carvão (campos e ladrilhos dentro do escuro)
COLOR_BG = "#F6F6F7"  # Fundo da Página
COLOR_WHITE = "#FFFFFF"  # Fundo de cartões; e o destaque sobre o fundo escuro

# Textos
COLOR_TEXT = "#09090B"  # Texto Principal
COLOR_TEXT_SOFT = "#3F3F46"  # Texto Secundário
COLOR_TEXT_LIGHT = "#71717A"  # Muted / Legendas
COLOR_TEXT_ON_DARK = "#FFFFFF"  # Texto claro sobre superfícies escuras (cabeçalho, modais)
COLOR_TEXT_ON_DARK_SOFT = "#A1A1AA"  # texto de apoio sobre o escuro (situação, legendas)

# Cores Principais de Ação
COLOR_PRIMARY = "#09090B"  # a semente do tema Material (caixas de seleção, calendário, seleção de texto)
COLOR_SUCCESS = "#10B981"  # Verde Esmeralda
COLOR_WARNING = "#F59E0B"  # Amarelo Amber
COLOR_ERROR = "#EF4444"  # Vermelho Coral

# Cores dos avisos (SnackBar): verde/vermelho Material, mais sóbrios que o
# esmeralda/coral da paleta. É a aparência que o criador já reconhece como
# "deu certo"/"deu errado" — mudar aqui muda o app inteiro de uma vez.
COLOR_SNACK_SUCCESS = "#43A047"
COLOR_SNACK_ERROR = "#E53935"


# ------------------------------------------------------------
# Rótulos do domínio (plantel)
# ------------------------------------------------------------
def _rotulos(textos: dict):
    """Tabela de rótulos traduzida na consulta (services.i18n.Rotulos).

    O import fica dentro da função: o pacote services importa este módulo (pelo api_client),
    e um import no topo dos dois lados seria circular.
    """
    from services.i18n import Rotulos

    return Rotulos(textos)


SEXO_ROTULOS = _rotulos(
    {
        "M": "Macho",
        "F": "Fêmea",
        "": "Não identificado",
    }
)

# Azul para macho e rosa para fêmea: leitura imediata na lista e na árvore.
SEXO_CORES = {
    "M": COLOR_BLUE,
    "F": "#DB2777",
    "": "#A1A1AA",
}

ENTRADA_ROTULOS = _rotulos(
    {
        "COMPRA": "Comprada",
        "NASCIMENTO": "Nasceu aqui",
        "DOACAO": "Doação",
        "TROCA": "Troca",
    }
)

SAIDA_ROTULOS = _rotulos(
    {
        "VENDA": "Venda",
        "OBITO": "Óbito",
        "DOACAO": "Doação",
        "TROCA": "Troca",
    }
)
