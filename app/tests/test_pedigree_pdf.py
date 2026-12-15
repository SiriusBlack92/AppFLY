# ============================================================
# tests/test_pedigree_pdf.py — PDF do pedigree
# ------------------------------------------------------------
# O PDF que o criador compartilha ou imprime precisa sair com o
# cabeçalho do criador, a ave consultada e cada geração no lugar. Garante:
#   • é um PDF de verdade, de uma página, com o nome de arquivo certo;
#   • cabeçalho com criador, canaril e clube (e nada quando o Perfil está vazio);
#   • ave consultada, pais, avós, bisavós e tataravós, na ordem;
#   • casa vazia vira “Não informado”; ave que não chegou de outro
#     aparelho aparece como “Não encontrada no plantel”;
#   • acento e caractere fora da fonte não quebram o PDF;
#   • nome longo é cortado em vez de invadir a casa vizinha.
# Uso: python tests/test_pedigree_pdf.py
# ============================================================
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _isolated  # noqa: F401
import _pdf
import _suitec
from services import pedigree_pdf

_verificacoes = 0


# Via(s) de tools/vias.py coberta(s) por cada bloco (lido por tools/testar_vias.py).
COBERTURA = {
    "test_pdf_com_cabecalho_e_cinco_geracoes": ["G04"],
    "test_sem_perfil_e_sem_filiacao": ["G04", "G03"],
    "test_textos_dificeis_nao_quebram": ["G04"],
}


def ok(condicao, mensagem):
    global _verificacoes
    _verificacoes += 1
    if not condicao:
        raise AssertionError(mensagem)


class Plantel:
    """Plantel de mentira: só o que o gerador de PDF precisa."""

    def __init__(self):
        self.aves = {}

    def add(self, anilha, ano, sexo, nome="", pai="", mae="", **extra):
        self.aves[anilha] = {
            "entity": "bird",
            "id": anilha,
            "updated_at": "",
            "deleted": False,
            "anilha": anilha,
            "ano": ano,
            "nome": nome,
            "sexo": sexo,
            "pai_id": pai,
            "mae_id": mae,
            **extra,
        }
        return anilha

    def obter(self, ave_id):
        ave = self.aves.get(ave_id)
        return dict(ave) if ave and not ave.get("deleted") else None


def plantel_cheio():
    """Ave + 4 gerações (31 aves), como test_pedigree.py."""
    plantel = Plantel()
    for nivel in range(4, 0, -1):
        for ordem in range(2**nivel):
            pai = mae = ""
            if nivel < 4:
                base = 2 ** (nivel + 1) + 2 * ordem
                pai, mae = f"A{base:02d}", f"A{base + 1:02d}"
            plantel.add(
                f"A{2**nivel + ordem:02d}",
                2026 - nivel,
                "M" if ordem % 2 == 0 else "F",
                f"Ave {2**nivel + ordem}",
                pai=pai,
                mae=mae,
            )
    plantel.add("A01", 2026, "F", "Filha", pai="A02", mae="A03", cor="Verde", data_nascimento="2026-01-10")
    return plantel


PERFIL = {"nome_criador": "João da Silva", "nome_canaril": "Canaril Aurora", "clube": "Clube Ornitológico do Sul"}
EMITIDO = datetime(2026, 12, 12, 9, 30)


def test_pdf_com_cabecalho_e_cinco_geracoes():
    plantel = plantel_cheio()
    ave = plantel.obter("A01")
    conteudo = pedigree_pdf.gerar(ave, plantel.obter, PERFIL, emitido_em=EMITIDO)

    ok(conteudo.startswith(b"%PDF-1.") and conteudo.rstrip().endswith(b"%%EOF"), "é um PDF de verdade")
    ok(conteudo.count(b"/Type /Page\n") + conteudo.count(b"/Type /Page ") == 1, "cabe numa página")
    ok(pedigree_pdf.nome_do_arquivo(ave) == "Pedigree-A01-2026.pdf", "nome do arquivo")

    textos = _pdf.textos(conteudo)
    ok(textos[:1] == ["PEDIGREE"], f"começa pelo título: {textos[:1]}")
    ok(
        "João da Silva" in textos and "Canaril Aurora" in textos and "Clube Ornitológico do Sul" in textos,
        "cabeçalho do criador",
    )
    ok("emitido em 12/12/2026 às 09:30" in textos[-1], f"rodapé com a data de emissão: {textos[-1:]!r}")
    ok(
        "A01/2026" in textos and "Filha · Fêmea · Verde · nascida em 10/01/2026" in textos,
        "ave consultada com seus dados",
    )
    for rotulo in ("Ave", "Pais", "Avós", "Bisavós", "Tataravós"):
        ok(rotulo in textos, f"linha das gerações: {rotulo}")
    ok("1ª geração" in textos and "5ª geração" in textos, "contagem das gerações")

    # As 31 aves aparecem: uma vez na tabela da ave consultada e os
    # ancestrais cada um em sua casa.
    for ordem in range(1, 32):
        ok(textos.count(f"A{ordem:02d}/{2026 - (ordem.bit_length() - 1)}") >= 1, f"a ave A{ordem:02d} está no PDF")
    ok("Não informado" not in textos, "árvore cheia não tem casa vazia")

    # Cada texto começa depois da margem esquerda: nada escapa da página.
    for x, _y, texto in _pdf.caixas(conteudo):
        ok(x >= 12 * 72 / 25.4 - 1, f"texto fora da margem esquerda: {x} {texto!r}")


def test_sem_perfil_e_sem_filiacao():
    plantel = Plantel()
    plantel.add("SOLTA-1", 2026, "M", "Solta")
    conteudo = pedigree_pdf.gerar(plantel.obter("SOLTA-1"), plantel.obter, {})
    textos = _pdf.textos(conteudo)
    ok("PEDIGREE" in textos and "SOLTA-1/2026" in textos, "ave sem dados além da anilha")
    ok("Não informado" not in textos[: textos.index("Pais")] and "Pais" in textos, "a linha dos pais aparece")
    ok(textos.count("Não informado") == 2, f"pai e mãe como não informado: {textos}")
    ok("Solta · Macho" in textos, "nome e sexo da ave consultada")
    ok(not any("Clube" in t or "Canaril" in t for t in textos), "Perfil vazio: sem faixa")

    # Pai cadastrado, mãe em branco; e um avô que ainda não chegou de
    # outro aparelho (a referência existe, o registro não).
    plantel.add("PAI-1", 2024, "M", "Pai", pai="AVO-SUMIU")
    plantel.add("FILHA-1", 2026, "F", "Filha", pai="PAI-1")
    textos = _pdf.textos(pedigree_pdf.gerar(plantel.obter("FILHA-1"), plantel.obter, {}))
    ok("FILHA-1/2026" in textos and "PAI-1/2024" in textos, "pai aparece")
    ok(
        "Não encontrada" in textos and "no plantel" in textos,
        f"avô ausente aparece como não encontrada (em duas linhas): {textos}",
    )
    ok(textos.count("Não informado") == 4, f"mãe, avó paterna e avós maternos como não informado: {textos}")
    ok("Bisavós" not in textos and "Tataravós" not in textos, "gerações que não existem não aparecem")

    # Cada linha de um aviso em duas linhas fica dentro da própria casa.
    caixas = _pdf.caixas(pedigree_pdf.gerar(plantel.obter("FILHA-1"), plantel.obter, {}))
    achadas = [(x, t) for x, y, t in caixas if t in ("Não encontrada", "no plantel")]
    ok(
        len(achadas) == 2 and abs(achadas[0][0] - achadas[1][0]) < 45,
        f"as duas linhas do aviso, uma sob a outra: {achadas}",
    )

    # Sem resolver nenhum ancestral, a ave consultada ainda sai no PDF.
    textos = _pdf.textos(pedigree_pdf.gerar(plantel.obter("FILHA-1"), lambda _id: None, {}))
    ok("FILHA-1/2026" in textos and "Pais" in textos, "a ave consultada nunca some")


def test_textos_dificeis_nao_quebram():
    plantel = Plantel()
    nome = "Filhote –-do–ção 🐦 " + "NomeMuitoComprido" * 12
    plantel.add("PAI-X", 2024, "M", "Pai “aspas” (parênteses) \\barra")
    plantel.add("F-X", 2026, "F", nome, pai="PAI-X", cor="Amarela intensa – portuguesa")
    ave = plantel.obter("F-X")
    conteudo = pedigree_pdf.gerar(ave, plantel.obter, PERFIL, emitido_em=EMITIDO)
    ok(conteudo.startswith(b"%PDF-1."), "o PDF é gerado")
    textos = _pdf.textos(conteudo)
    ok(any(t.startswith("F-X/2026") for t in textos), "ave com nome difícil entra")
    ok(
        'Pai "aspas" (parênteses) \\barra' in textos,
        f"aspas, parênteses e barra chegam intactos: {[t for t in textos if 'aspas' in t]!r}",
    )
    ok(any(t.startswith("Filhote") and t.endswith("...") for t in textos), "nome longo é cortado com “...”")
    ok(all("🐦" not in t for t in textos), "emoji fora da fonte não entra")
    ok("Não informado" in textos, "e o resto da tabela continua")

    ok(pedigree_pdf.nome_do_arquivo(ave) == "Pedigree-F-X-2026.pdf", "nome do arquivo")
    estranha = {"anilha": "anilha com espaço/ç", "ano": None}
    ok(
        pedigree_pdf.nome_do_arquivo(estranha) == "Pedigree-anilha-com-espaco-c.pdf",
        "nome de arquivo sem espaço nem barra",
    )


def main():
    return _suitec.main(globals())


if __name__ == "__main__":
    sys.exit(main())
