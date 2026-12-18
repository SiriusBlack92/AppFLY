# ============================================================
# services/domain.py — Regras do plantel (validação, consulta, rótulos)
# ------------------------------------------------------------
# Funções PURAS: não tocam em armazenamento nem em rede. As telas e o
# banco local (services/plantel_store.py) chamam daqui.
#
# Registros (aves, acasalamentos, preferências) são dicionários planos:
# {"entity", "id", "updated_at", "deleted", ...campos do domínio...}.
# O servidor guarda os mesmos campos; as chaves internas do app nunca
# começam pelos campos de domínio.
# ============================================================
import re
import unicodedata
from datetime import UTC, date, datetime

from config import SAIDA_ROTULOS, SEXO_ROTULOS

from services import i18n
from services.i18n import Rotulos, t

FORMATO_DATA = "%Y-%m-%d"

SEXOS = ("", "M", "F")
ENTRADA_TIPOS = ("", "COMPRA", "NASCIMENTO", "DOACAO", "TROCA")
SAIDA_TIPOS = ("", "VENDA", "OBITO", "DOACAO", "TROCA")

# Como cada entidade do plantel aparece nos títulos das listas do menu
# Conta (alterações substituídas e registros não aceitos).
ROTULO_ENTIDADE = Rotulos({"bird": "Ave", "mating": "Acasalamento", "prefs": "Preferências do criador"})

# Na ordem da ficha de anotações da planilha.
DATAS_ACASALAMENTO = ("data_juntou", "data_postura", "data_choca", "data_nascimento", "data_separacao")
ROTULO_DATA_ACASALAMENTO = Rotulos(
    {
        "data_juntou": "Data em que juntou",
        "data_postura": "Início da postura",
        "data_choca": "Início da choca",
        "data_nascimento": "Nascimento",
        "data_separacao": "Data da separação",
    }
)

# Campos de cada entidade, com o valor padrão ao criar um registro novo.
CAMPOS_AVE = {
    "anilha": "",
    "ano": None,
    "nome": "",
    "sexo": "",
    "cor": "",
    "data_nascimento": "",
    "pai_id": "",
    "mae_id": "",
    "ativa": True,
    "entrada_tipo": "",
    "entrada_data": "",
    "origem": "",
    "saida_tipo": "",
    "saida_data": "",
    "mating_id": "",
    "observacoes": "",
}
CAMPOS_ACASALAMENTO = {
    "gaiola": "",
    "macho_id": "",
    "femea_id": "",
    "data_juntou": "",
    "data_postura": "",
    "data_choca": "",
    "num_ovos": 0,
    "data_nascimento": "",
    "num_filhotes": 0,
    "data_separacao": "",
    "observacoes": "",
}
CAMPOS_PREFS = {
    "nome_criador": "",
    "nome_canaril": "",
    "clube": "",
    "sigla_anilha": "",
    "numero_criador": "",
}

_LIMITES = {
    "anilha": 60,
    "nome": 120,
    "cor": 60,
    "origem": 120,
    "observacoes": 4000,
    "gaiola": 40,
    "nome_criador": 120,
    "nome_canaril": 120,
    "clube": 120,
    "sigla_anilha": 12,
    "numero_criador": 12,
}


class ValidationError(Exception):
    """erros: {campo: mensagem} a mostrar no formulário."""

    def __init__(self, erros: dict):
        super().__init__("; ".join(f"{k}: {v}" for k, v in erros.items()))
        self.erros = erros


# ------------------------------------------------------------
# Normalização
# ------------------------------------------------------------


def _texto(valor, campo, erros, obrigatorio=False) -> str:
    texto = re.sub(r"\s+", " ", str(valor or "")).strip()
    limite = _LIMITES[campo]
    if len(texto) > limite:
        erros[campo] = t("Use no máximo {limite} caracteres", limite=limite)
        texto = texto[:limite]
    if obrigatorio and not texto:
        erros[campo] = t("Preenchimento obrigatório")
    return texto


def _data(valor, campo, erros) -> str:
    texto = str(valor or "").strip()
    if not texto:
        return ""
    try:
        return date.fromisoformat(texto).isoformat()
    except ValueError:
        erros[campo] = t("Data inválida")
        return ""


def _numero(valor, campo, erros, minimo, maximo) -> int:
    try:
        numero = int(str(valor if valor is not None else "").strip() or 0)
    except ValueError:
        erros[campo] = t("Número inválido")
        return 0
    if not minimo <= numero <= maximo:
        erros[campo] = t("Use entre {minimo} e {maximo}", minimo=minimo, maximo=maximo)
    return numero


def _escolha(valor, opcoes, campo, erros) -> str:
    texto = str(valor or "")
    if texto not in opcoes:
        erros[campo] = t("Opção inválida")
        return ""
    return texto


def nova_ave() -> dict:
    return {"entity": "bird", "id": "", "updated_at": "", "deleted": False, **CAMPOS_AVE}


def novo_acasalamento() -> dict:
    return {"entity": "mating", "id": "", "updated_at": "", "deleted": False, **CAMPOS_ACASALAMENTO}


def normalizar_ave(dados: dict, erros: dict) -> dict:
    """Devolve só os campos de domínio, limpos e validados."""
    saida = {}
    # Anilha é a identidade da ave: vai sem espaços e em maiúsculas, para
    # "cic 054 001" e "CIC054001" serem a mesma ave na busca e na conferência.
    anilha = re.sub(r"\s+", "", str(dados.get("anilha") or "")).upper()
    if not anilha:
        erros["anilha"] = t("Preenchimento obrigatório")
    elif len(anilha) > _LIMITES["anilha"]:
        erros["anilha"] = t("Use no máximo {a0} caracteres", a0=_LIMITES["anilha"])
    saida["anilha"] = anilha
    saida["ano"] = _numero(dados.get("ano"), "ano", erros, 1900, 2100)
    saida["nome"] = _texto(dados.get("nome"), "nome", erros)
    saida["sexo"] = _escolha(dados.get("sexo"), SEXOS, "sexo", erros)
    saida["cor"] = _texto(dados.get("cor"), "cor", erros)
    saida["data_nascimento"] = _data(dados.get("data_nascimento"), "data_nascimento", erros)
    for campo in ("pai_id", "mae_id", "mating_id"):
        saida[campo] = str(dados.get(campo) or "")
    saida["entrada_tipo"] = _escolha(dados.get("entrada_tipo"), ENTRADA_TIPOS, "entrada_tipo", erros)
    saida["entrada_data"] = _data(dados.get("entrada_data"), "entrada_data", erros)
    saida["origem"] = _texto(dados.get("origem"), "origem", erros)
    saida["saida_tipo"] = _escolha(dados.get("saida_tipo"), SAIDA_TIPOS, "saida_tipo", erros)
    saida["saida_data"] = _data(dados.get("saida_data"), "saida_data", erros)
    saida["observacoes"] = str(dados.get("observacoes") or "").strip()[: _LIMITES["observacoes"]]
    # Ave vendida, doada, trocada ou morta não está mais no plantel (regra da planilha).
    saida["ativa"] = False if saida["saida_tipo"] else bool(dados.get("ativa", True))
    if saida["data_nascimento"] and saida["saida_data"] and saida["saida_data"] < saida["data_nascimento"]:
        erros["saida_data"] = t("A saída não pode ser antes do nascimento")
    return saida


def normalizar_acasalamento(dados: dict, erros: dict) -> dict:
    saida = {}
    saida["gaiola"] = _texto(dados.get("gaiola"), "gaiola", erros)
    for campo in ("macho_id", "femea_id"):
        saida[campo] = str(dados.get(campo) or "")
    for campo in DATAS_ACASALAMENTO:
        saida[campo] = _data(dados.get(campo), campo, erros)
    saida["num_ovos"] = _numero(dados.get("num_ovos"), "num_ovos", erros, 0, 99)
    saida["num_filhotes"] = _numero(dados.get("num_filhotes"), "num_filhotes", erros, 0, 99)
    saida["observacoes"] = str(dados.get("observacoes") or "").strip()[: _LIMITES["observacoes"]]
    return saida


def normalizar_prefs(dados: dict, erros: dict) -> dict:
    saida = {}
    for campo in CAMPOS_PREFS:
        texto = _texto(dados.get(campo), campo, erros)
        if campo in ("sigla_anilha", "numero_criador"):
            # Modelo da anilha: sigla + número do criador + sequência + ano.
            if texto and not texto.isalnum():
                erros[campo] = t("Use apenas letras e números")
                texto = ""
            texto = texto.upper()
        saida[campo] = texto
    return saida


# ------------------------------------------------------------
# Regras que dependem do plantel
# ------------------------------------------------------------


def indice_filhos(aves: list) -> dict:
    """id da ave → ids dos filhos (pai ou mãe)."""
    indice = {}
    for ave in aves:
        if ave.get("deleted"):
            continue
        for campo in ("pai_id", "mae_id"):
            pai = ave.get(campo)
            if pai:
                indice.setdefault(pai, []).append(ave["id"])
    return indice


def descendentes(ave_id: str, aves: list) -> set:
    """Todos os descendentes de uma ave (filhos, netos, ...)."""
    indice = indice_filhos(aves)
    vistos, fila = set(), list(indice.get(ave_id, []))
    while fila:
        atual = fila.pop()
        if atual in vistos:
            continue
        vistos.add(atual)
        fila.extend(indice.get(atual, []))
    return vistos


def validar_ave(dados: dict, obter_ave, listar_aves) -> dict:
    """Normaliza, aplica as regras do plantel e devolve os campos limpos.
    Levanta ValidationError com {campo: mensagem} quando algo não fecha."""
    erros = {}
    campos = normalizar_ave(dados, erros)
    propria_id = str(dados.get("id") or "")

    # Anilha + ano únicos entre as aves que não foram excluídas.
    for outra in listar_aves():
        if outra["id"] == propria_id or outra.get("deleted"):
            continue
        if outra.get("ano") == campos["ano"] and str(outra.get("anilha", "")).upper() == campos["anilha"]:
            erros.setdefault("anilha", t("Já existe uma ave com esta anilha neste ano"))
            break

    aves = listar_aves()
    for papel, campo in (("M", "pai_id"), ("F", "mae_id")):
        alvo_id = campos[campo]
        if not alvo_id:
            continue
        alvo = obter_ave(alvo_id)
        if alvo_id == propria_id:
            erros[campo] = t("A ave não pode ser seu próprio pai ou mãe")
        elif alvo is None or alvo.get("deleted"):
            erros[campo] = t("Ave não encontrada")
        elif alvo.get("sexo") != papel:
            erros[campo] = (
                t("Selecione uma ave macho para o pai") if papel == "M" else t("Selecione uma ave fêmea para a mãe")
            )
        elif propria_id and alvo_id in descendentes(propria_id, aves):
            erros[campo] = t("Este parentesco criaria um ciclo na genealogia")

    if erros:
        raise ValidationError(erros)
    return campos


def validar_acasalamento(dados: dict, obter_ave) -> dict:
    erros = {}
    campos = normalizar_acasalamento(dados, erros)

    for papel, campo in (("M", "macho_id"), ("F", "femea_id")):
        alvo_id = campos[campo]
        if not alvo_id:
            erros[campo] = t("Selecione a ave")
            continue
        alvo = obter_ave(alvo_id)
        if alvo is None or alvo.get("deleted"):
            erros[campo] = t("Ave não encontrada")
        elif alvo.get("sexo") != papel:
            erros[campo] = t("Selecione uma ave macho") if papel == "M" else t("Selecione uma ave fêmea")

    if campos["macho_id"] and campos["macho_id"] == campos["femea_id"]:
        erros["femea_id"] = t("Macho e fêmea não podem ser a mesma ave")

    # As etapas da reprodução acontecem em ordem: juntar → postura → choca → nascimento → separação.
    informadas = [(campo, campos[campo]) for campo in DATAS_ACASALAMENTO if campos[campo]]
    # strict=False: são pares consecutivos — a segunda lista é a primeira sem o início.
    for (anterior, data_anterior), (campo, data_campo) in zip(informadas, informadas[1:], strict=False):
        if data_campo < data_anterior:
            erros[campo] = t("Não pode ser antes de “{a0}”", a0=ROTULO_DATA_ACASALAMENTO[anterior])
            break

    if erros:
        raise ValidationError(erros)
    return campos


def validar_prefs(dados: dict) -> dict:
    erros = {}
    campos = normalizar_prefs(dados, erros)
    if erros:
        raise ValidationError(erros)
    return campos


def pode_excluir_ave(ave: dict, aves: list, acasalamentos: list) -> str:
    """'' se pode excluir; senão, o motivo (em pt-BR, para o criador)."""
    ave_id = ave["id"]
    filhos = [a for a in aves if not a.get("deleted") and ave_id in (a.get("pai_id"), a.get("mae_id"))]
    if filhos:
        return t(
            "Esta ave é pai ou mãe de {a0} ave(s). Para não perder o pedigree dos filhos, registre a saída dela "
            "(venda, troca, doação ou óbito) em vez de excluir.",
            a0=len(filhos),
        )
    acasalamentos_da_ave = [
        m for m in acasalamentos if not m.get("deleted") and ave_id in (m.get("macho_id"), m.get("femea_id"))
    ]
    if acasalamentos_da_ave:
        return t(
            "Esta ave participa de {a0} acasalamento(s). Para não perder o histórico de reprodução, registre a "
            "saída dela em vez de excluir.",
            a0=len(acasalamentos_da_ave),
        )
    return ""


# ------------------------------------------------------------
# Consultas
# ------------------------------------------------------------


def total_filhotes(aves: list, ano: int) -> dict:
    """Filhotes nascidos no ano (pela anilha ou pela data de nascimento)."""
    do_ano = [
        a
        for a in aves
        if not a.get("deleted") and (a.get("ano") == ano or str(a.get("data_nascimento", ""))[:4] == str(ano))
    ]
    return _contar_sexos(do_ano)


def total_plantel(aves: list) -> dict:
    """Aves que continuam no plantel."""
    return _contar_sexos([a for a in aves if not a.get("deleted") and a.get("ativa")])


def _contar_sexos(aves: list) -> dict:
    return {
        "total": len(aves),
        "machos": sum(1 for a in aves if a.get("sexo") == "M"),
        "femeas": sum(1 for a in aves if a.get("sexo") == "F"),
    }


def filtrar_aves(aves: list, texto: str = "", filtro: str = "TODAS", ano: int = None) -> list:
    """Filtros da lista: TODAS, ATIVAS, INATIVAS, MACHOS, FEMEAS, FILHOTES (do ano)."""
    busca = re.sub(r"\s+", " ", (texto or "")).strip().upper()
    saida = []
    for ave in aves:
        if ave.get("deleted"):
            continue
        if filtro == "ATIVAS" and not ave.get("ativa"):
            continue
        if filtro == "INATIVAS" and ave.get("ativa"):
            continue
        if filtro == "MACHOS" and ave.get("sexo") != "M":
            continue
        if filtro == "FEMEAS" and ave.get("sexo") != "F":
            continue
        if filtro == "FILHOTES" and not (ave.get("ano") == ano or str(ave.get("data_nascimento", ""))[:4] == str(ano)):
            continue
        if (
            busca
            and busca
            not in " ".join(
                (ave.get("anilha", ""), ave.get("nome", ""), ave.get("cor", ""), str(ave.get("ano") or ""))
            ).upper()
        ):
            continue
        saida.append(ave)
    return saida


def ordenar_aves(aves: list) -> list:
    """Ativas primeiro; dentro de cada grupo, a mais recentemente alterada no topo."""
    return sorted(aves, key=lambda a: (not a.get("ativa"), a.get("anilha", ""), a.get("ano") or 0))


# ------------------------------------------------------------
# Rótulos
# ------------------------------------------------------------


def anilha(ave: dict) -> str:
    """'CIC054001/2024' — o jeito do criador de identificar a ave."""
    if not ave:
        return "—"
    ano = ave.get("ano")
    return f"{ave.get('anilha', '')}/{ano}" if ano else ave.get("anilha", "")


def nome_ave(ave: dict) -> str:
    """Nome para listas e cards; cai na anilha quando não há apelido."""
    return ave.get("nome") or anilha(ave)


def sexo_rotulo(sexo: str) -> str:
    return SEXO_ROTULOS.get(sexo, SEXO_ROTULOS[""])


def data_br(iso: str) -> str:
    """'2024-10-20' → '20/10/2024', no formato do idioma do app (vazio continua vazio)."""
    try:
        return date.fromisoformat(iso).strftime(i18n.formato_de_data()) if iso else ""
    except ValueError:
        return iso or ""


def data_hora_br(iso: str) -> str:
    """Carimbo ISO-8601 com fuso → '12/12/2026 14:30' na hora do aparelho.
    Vazio continua vazio; texto ilegível volta como veio."""
    if not iso:
        return ""
    try:
        instante = datetime.fromisoformat(str(iso).replace("Z", "+00:00"))
    except (ValueError, TypeError):
        return str(iso)
    if instante.tzinfo is None:
        instante = instante.replace(tzinfo=UTC)
    return instante.astimezone().strftime(i18n.formato_de_data(com_hora=True))


def status_ave(ave: dict) -> str:
    """'No plantel' ou o motivo da saída, para a faixa do card."""
    if ave.get("saida_tipo"):
        return SAIDA_ROTULOS.get(ave["saida_tipo"], ave["saida_tipo"])
    return t("No plantel")


def nome_de_arquivo(base: str, extensao: str = "pdf") -> str:
    """Nome de arquivo sem espaço, acento nem barra — qualquer app do
    aparelho aceita ('Pedigree-CIC054001-2024.pdf')."""
    simples = re.sub(r"\s+", " ", unicodedata.normalize("NFKD", str(base or "arquivo")))
    simples = "".join(c for c in simples if not unicodedata.combining(c))
    limpo = re.sub(r"[^A-Za-z0-9]+", "-", simples).strip("-") or "arquivo"
    return f"{limpo}.{extensao}"


# ------------------------------------------------------------
# Reprodução
# ------------------------------------------------------------


def acasalamentos_do_ano(acasalamentos: list, ano: int, hoje: date = None) -> list:
    """Acasalamentos que juntaram no ano, do mais recente para o mais
    antigo. Sem data de junta, entram no ano corrente para não sumirem."""
    hoje = hoje or date.today()

    def ano_de(acasalamento):
        try:
            return int(str(acasalamento.get("data_juntou") or "")[:4])
        except ValueError:
            return hoje.year

    return sorted(
        (m for m in acasalamentos if not m.get("deleted") and ano_de(m) == ano),
        key=lambda m: (m.get("data_juntou") or "", m.get("gaiola") or ""),
        reverse=True,
    )


def rotulo_gaiola(acasalamento: dict) -> str:
    """'Gaiola 12' (ou o que o criador escreveu, se já começa com “gaiola”);
    'Acasalamento sem gaiola' quando não informou."""
    gaiola = str(acasalamento.get("gaiola") or "").strip()
    if not gaiola:
        return t("Acasalamento sem gaiola")
    return gaiola if gaiola.lower().startswith("gaiola") else t("Gaiola {gaiola}", gaiola=gaiola)


def _detalhe_etapa(acasalamento: dict, campo: str, filhos: int) -> str:
    if campo == "data_postura":
        ovos = acasalamento.get("num_ovos") or 0
        return t("{ovos} ovo(s)", ovos=ovos) if ovos else ""
    if campo == "data_nascimento":
        if filhos:
            return t("{filhos} filhote(s) cadastrado(s)", filhos=filhos)
        numero = acasalamento.get("num_filhotes") or 0
        return t("{numero} filhote(s)", numero=numero) if numero else ""
    return ""


def linha_do_tempo(acasalamento: dict, filhos: int = 0) -> list:
    """As etapas da reprodução na ordem da ficha de anotações, para a tela
    e para o PDF. Cada etapa: {"campo", "rotulo", "data" (aaaa-mm-dd ou ""),
    "dias" (desde a etapa datada anterior, ou None), "detalhe"}."""
    etapas, anterior = [], None
    for campo in DATAS_ACASALAMENTO:
        texto = str(acasalamento.get(campo) or "")
        try:
            dia = date.fromisoformat(texto) if texto else None
        except ValueError:
            dia = None
        dias = (dia - anterior).days if dia and anterior else None
        anterior = dia or anterior
        etapas.append(
            {
                "campo": campo,
                "rotulo": ROTULO_DATA_ACASALAMENTO[campo],
                "data": dia.isoformat() if dia else "",
                "dias": dias,
                "detalhe": _detalhe_etapa(acasalamento, campo, filhos),
            }
        )
    return etapas


def etapa_acasalamento(acasalamento: dict, filhos: int = 0) -> str:
    """A última etapa alcançada, para a faixa do card."""
    if acasalamento.get("data_separacao"):
        return t("Separados")
    if acasalamento.get("data_nascimento") or filhos:
        numero = filhos or acasalamento.get("num_filhotes") or 0
        return t("{numero} filhote(s)", numero=numero) if numero else t("Nasceram")
    if acasalamento.get("data_choca"):
        return t("Choca")
    if acasalamento.get("data_postura"):
        ovos = acasalamento.get("num_ovos") or 0
        return t("Postura · {ovos} ovo(s)", ovos=ovos) if ovos else t("Postura")
    if acasalamento.get("data_juntou"):
        return t("Juntos")
    return t("Sem data")


def _maior_sequencia(aves: list, prefs: dict, ano: int) -> tuple:
    """(prefixo do criador, maior número de anilha já usado no ano)."""
    prefixo = f"{prefs.get('sigla_anilha', '')}{prefs.get('numero_criador', '')}"
    if not prefixo:
        return "", 0
    padrao = re.compile(re.escape(prefixo) + r"(\d+)$")
    maior = 0
    for ave in aves:
        if ave.get("deleted") or ave.get("ano") != ano:
            continue
        achado = padrao.match(str(ave.get("anilha", "")).upper())
        if achado:
            maior = max(maior, int(achado.group(1)))
    return prefixo, maior


def proximas_anilhas(aves: list, prefs: dict, ano: int, quantidade: int = 1) -> list:
    """As próximas anilhas do ano, em sequência (registrar filhotes)."""
    prefixo, maior = _maior_sequencia(aves, prefs, ano)
    if not prefixo:
        return [""] * max(0, quantidade)
    return [f"{prefixo}{numero:03d}" for numero in range(maior + 1, maior + 1 + max(0, quantidade))]


def proxima_anilha(aves: list, prefs: dict, ano: int) -> tuple:
    """Sugere a próxima anilha do ano a partir do modelo do criador.
    Devolve (anilha sugerida, prefixo, número seguinte)."""
    prefixo, maior = _maior_sequencia(aves, prefs, ano)
    if not prefixo:
        return "", prefixo, 0
    seguinte = maior + 1
    return f"{prefixo}{seguinte:03d}", prefixo, seguinte
