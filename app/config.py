# ============================================================
# config.py — Identidade Visual Spectrum (AppFLY)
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
# PALETA DE CORES SPECTRUM (Identidade Visual do Sistema Web)
# ============================================================
# Cores de Marca (Spectrum)
COLOR_VIOLET = "#7C3AED"  # Violeta Principal
COLOR_BLUE = "#2563EB"  # Azul Royal

# Superfícies e Fundo
COLOR_SURFACE = "#1F2937"  # Grafite Escuro (Sidebar/Header)
COLOR_SURFACE_LIGHT = "#374151"  # Grafite Médio
COLOR_BG = "#F3F4F6"  # Fundo da Página (Cinza Claro Canvas)
COLOR_WHITE = "#FFFFFF"  # Fundo de Cards

# Textos
COLOR_TEXT = "#111827"  # Texto Principal
COLOR_TEXT_SOFT = "#374151"  # Texto Secundário
COLOR_TEXT_LIGHT = "#6B7280"  # Muted / Legendas
COLOR_TEXT_ON_DARK = "#F3F4F6"  # Texto claro sobre superfícies escuras (cabeçalho, modais)

# Cores Principais de Ação
COLOR_PRIMARY = "#6366F1"  # Roxo/Índigo Spectrum
COLOR_SUCCESS = "#10B981"  # Verde Esmeralda
COLOR_WARNING = "#F59E0B"  # Amarelo Amber
COLOR_ERROR = "#EF4444"  # Vermelho Coral

# Gradiente da marca (botão primário, avatar, desbloqueio): violeta → azul,
# sempre na mesma diagonal. Uma definição só, para a identidade não divergir.
COLOR_GRADIENT = [COLOR_VIOLET, COLOR_BLUE]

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
    "": "#9CA3AF",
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
