# ============================================================
# tests/test_vias_consulta.py — consulta e genealogia, de ponta a ponta
# ------------------------------------------------------------
# O app inteiro (main() real) contra um servidor de mentira. Cada bloco
# percorre as vias da Consulta pelo caminho do criador: buscar a ave,
# ler o pedigree em tabela, passar para a árvore, aproximar e voltar ao
# tamanho, gerar o PDF, compartilhar ou salvar, chegar pela ficha e o
# que aparece quando não há ave. O plantel de 5 gerações chega do
# "outro aparelho" numa só sincronização, como acontece de verdade.
# Uso: python tests/test_vias_consulta.py
# ============================================================
import os
import sys
import uuid
from datetime import UTC, date, datetime, timedelta
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _app_e2e
import _controles
import _isolated  # noqa: F401 — dados fictícios, rede bloqueada, sessão de teste
import _pdf
import _suitec
import flet as ft
from _via import Via
from screens import consulta_screen
from services import diagnostico, domain

_contagem = {"n": 0}
app = None
servidor = None
EMAIL = "criador@teste.com"
ANO = date.today().year
AVE = "CIC054001"


# Via(s) de tools/vias.py coberta(s) por cada bloco (lido por tools/testar_vias.py).
COBERTURA = {
    "test_buscar_e_ver_tabela": ["G01"],
    "test_arvore_genealogica": ["G02"],
    "test_zoom_dos_botoes_mantem_o_centro": ["G02"],
    "test_ave_sem_pais_conhecidos": ["G03"],
    "test_gerar_pdf_do_pedigree": ["G04"],
    "test_genealogia_pela_ficha": ["G05"],
    "test_consulta_sem_ave": ["G06"],
}


def limpar():
    """Cada bloco começa com o celular na fábrica e o servidor vazio."""
    global app, servidor
    app, servidor = _app_e2e.recomecar(app)


def entrar_com_conta():
    """A conta já existe; o criador entra e a primeira sincronização termina."""
    servidor.criar_conta()
    app.entrar_na_conta()


def do_outro_aparelho(anilha, **campos) -> dict:
    """Um registro como o de um segundo aparelho (que já sincronizou)."""
    agora = datetime.now(UTC) + timedelta(milliseconds=1)
    return {
        **domain.nova_ave(),
        "id": uuid.uuid4().hex,
        "updated_at": agora.isoformat(),
        "anilha": anilha,
        "ano": ANO,
        "sexo": "M",
        **campos,
    }


def pedigree_no_servador() -> dict:
    """Ave consultada + 4 gerações de ancestrais (31 aves), como o outro
    aparelho já teria cadastrado. GEN02/GEN03 são pai e mãe da ave; cada
    ave GENn tem como pais GEN(2n) e GEN(2n+1). Devolve anilha → registro."""
    base = datetime.now(UTC)
    ids, aves = {}, {}
    for nivel in range(4, 0, -1):
        for ordem in range(2**nivel):
            numero = 2**nivel + ordem
            pai = mae = ""
            if nivel < 4:
                pai, mae = ids[numero * 2], ids[numero * 2 + 1]
            ids[numero] = uuid.uuid4().hex
            registro = {
                **domain.nova_ave(),
                "id": ids[numero],
                "updated_at": (base + timedelta(milliseconds=numero)).isoformat(),
                "anilha": f"GEN{numero:02d}",
                "ano": ANO - nivel,
                "nome": f"Ave {numero}",
                "sexo": "M" if ordem % 2 == 0 else "F",
                "pai_id": pai,
                "mae_id": mae,
            }
            servidor.outra_alteracao(EMAIL, registro)
            aves[registro["anilha"]] = registro
    ids[1] = uuid.uuid4().hex
    piolho = {
        **do_outro_aparelho(
            AVE, nome="Piolho", sexo="M", pai_id=ids[2], mae_id=ids[3], cor="Verde", data_nascimento=f"{ANO}-01-10"
        ),
        "id": ids[1],
    }
    servidor.outra_alteracao(EMAIL, piolho)
    aves[AVE] = piolho
    return aves


def perfil_no_servador():
    servidor.outra_alteracao(
        EMAIL,
        {
            "entity": "prefs",
            "id": "prefs",
            "deleted": False,
            "updated_at": datetime.now(UTC).isoformat(),
            "nome_criador": "João da Silva",
            "nome_canaril": "Canaril Aurora",
            "clube": "Clube Ornitológico do Sul",
            "sigla_anilha": "",
            "numero_criador": "",
        },
    )


def aves_no_servador() -> dict:
    return {r["anilha"]: r for r in servidor.registros_de(EMAIL, entity="bird")}


def consultar(anilha, nome=None):
    """O caminho do criador: abre a Consulta, busca pela anilha e toca na ave."""
    app.aba("Consulta")
    app.esperar_tela("Consulta")
    app.digitar("Buscar", anilha)
    app.esperar(lambda: app.contem(nome or anilha), f"a ave {anilha} aparecer na busca")
    app.abrir_card(nome or anilha)
    app.esperar(lambda: app.contem("Pais"), f"o pedigree de {anilha}")


def campo_de_busca() -> ft.TextField:
    achado = _controles.achar(app.tela, lambda c: isinstance(c, ft.TextField) and "Buscar" in str(c.hint_text or ""))
    assert achado is not None, "o campo de busca não está na tela"
    return achado


def dica_da_arvore() -> ft.Text:
    achado = _controles.achar(app.tela, lambda c: isinstance(c, ft.Text) and "Arraste" in str(c.value or ""))
    assert achado is not None, "a dica da árvore não está na tela"
    return achado


def escala_mostrada() -> str:
    return next((t for t in app.textos() if t.endswith("%")), "")


def visor() -> ft.InteractiveViewer:
    """O visualizador da árvore que está na tela (None enquanto é a tabela)."""
    return _controles.achar(app.tela, lambda c: isinstance(c, ft.InteractiveViewer))


def perto(de: tuple, ate: tuple) -> bool:
    return len(de) == len(ate) and all(abs(x - y) < 1e-6 for x, y in zip(de, ate, strict=True))


# ------------------------------------------------------------
# G01 — buscar ave e ver o pedigree em tabela
# ------------------------------------------------------------


def test_buscar_e_ver_tabela():
    entrar_com_conta()
    pedigree_no_servador()
    app.sincronizar_agora()

    with Via("G01", _contagem) as via:
        with via.etapa("Abre Consulta: orienta a busca"):
            app.aba("Consulta")
            app.esperar_tela("Consulta")
            via.confere(app.contem("Digite a anilha ou o nome da ave"), "diz como consultar", obtido=app.textos()[:8])
        with via.etapa("Busca pela anilha; toca na ave"):
            app.digitar("Buscar", AVE)
            app.esperar(lambda: app.contem("Piolho"), "o resultado da busca")
            via.confere(not app.contem("GEN02"), "só a ave buscada aparece", obtido=app.textos()[:10])
            app.abrir_card("Piolho")
            app.esperar(lambda: app.contem("Tataravós"), "a tabela do pedigree")
        with via.etapa("Tabela do pedigree: ave, pais, avós, bisavós e tataravós"):
            for trecho in (
                "Ave",
                "Pais",
                "Avós",
                "Bisavós",
                "Tataravós",
                "1ª geração",
                "5ª geração",
                f"{AVE}/{ANO}",
                f"GEN02/{ANO - 1}",
                f"GEN03/{ANO - 1}",
                f"GEN31/{ANO - 4}",
            ):
                via.confere(app.contem(trecho), f"a tabela traz {trecho!r}", obtido=app.textos()[:34])
            textos = app.textos()
            ordem = [t for t in textos if t.startswith("GEN")][:5]
            via.confere(
                ordem
                == [f"GEN02/{ANO - 1}", f"GEN03/{ANO - 1}", f"GEN04/{ANO - 2}", f"GEN05/{ANO - 2}", f"GEN06/{ANO - 2}"],
                "pai antes da mãe, ramo paterno antes do materno",
                obtido=ordem,
            )
            via.confere(
                campo_de_busca().value == f"{AVE}/{ANO}",
                "o campo mostra a ave consultada",
                obtido=campo_de_busca().value,
            )
        with via.etapa("Ancestral tocado abre a ficha; voltar reencontra o mesmo pedigree"):
            app.tocar_linha(f"GEN02/{ANO - 1}")
            app.esperar_tela("Ficha da ave")
            via.confere(app.titulo() == f"GEN02/{ANO - 1}", "ficha do pai", obtido=app.titulo())
            app.voltar()
            app.esperar_tela("Consulta")
            app.esperar(lambda: app.contem("Tataravós", f"GEN31/{ANO - 4}"), "o mesmo pedigree de volta")
            via.confere(True, "a consulta continua onde o criador parou")
        with via.etapa("Nova busca: outra consulta"):
            app.digitar("Buscar", "GEN09")
            app.esperar(lambda: app.contem("Ave 9"), "o resultado da nova busca")
            via.confere(not app.contem("Tataravós"), "a tabela dá lugar aos resultados", obtido=app.textos()[:12])


# ------------------------------------------------------------
# G02 — alternar para a árvore genealógica
# ------------------------------------------------------------


def test_arvore_genealogica():
    entrar_com_conta()
    pedigree_no_servador()
    app.sincronizar_agora()
    consultar(AVE, "Piolho")
    comandos = app.comandos_do_visor
    janela = consulta_screen.ALTURA_ARVORE
    # O zoom e o enquadramento são do visualizador (só existem no aparelho):
    # o simulador anota o que o app pede; aqui se confere o pedido e a escala.
    with Via("G02", _contagem) as via:
        with via.etapa("Alterna tabela/árvore"):
            app.tocar_em("Árvore")
            app.esperar(lambda: visor() is not None, "a árvore aparecer")
            via.confere(
                visor().min_scale == 0.5 and visor().max_scale == 2.5,
                "zoom de 50% a 250%",
                obtido=(visor().min_scale, visor().max_scale),
            )
            via.confere(
                not visor().constrained,
                "árvore maior que a janela não é cortada: dá para arrastar até o fim",
                obtido=visor().constrained,
            )
            via.confere(escala_mostrada() == "100%", "escala inicial")
            via.confere(dica_da_arvore().visible, "a dica de como mexer aparece")
            via.confere(
                dica_da_arvore().value.endswith("roda do mouse para aproximar"),
                "com mouse, a dica fala da roda (pinça é no celular)",
                obtido=dica_da_arvore().value,
            )
            via.confere(
                app.contem(f"GEN02/{ANO - 1}", f"GEN31/{ANO - 4}") and not app.contem("Tataravós"),
                "as aves na árvore, sem a tabela",
                obtido=app.textos()[:14],
            )
            casas = [c for c in _controles.todos(visor()) if getattr(c, "left", None) is not None and c.width == 118]
            via.confere(len(casas) == 31, "31 casas, uma por ave", obtido=len(casas))
            consultada = next(
                c
                for c in casas
                if any(isinstance(t, ft.Text) and t.value == f"{AVE}/{ANO}" for t in _controles.todos(c))
            )
            pai = next(
                c
                for c in casas
                if any(isinstance(t, ft.Text) and t.value == f"GEN02/{ANO - 1}" for t in _controles.todos(c))
            )
            via.confere(
                pai.left > consultada.left and pai.top < consultada.top,
                "pai à direita e acima da ave consultada",
                obtido=((consultada.left, consultada.top), (pai.left, pai.top)),
            )
        with via.etapa("Árvore maior que a janela abre com a ave no meio"):
            via.confere(
                consultada.top + 52 > janela,
                "pedigree de 5 gerações passa da altura da janela",
                obtido=(consultada.top, janela),
            )
            app.esperar(lambda: len(comandos) == 1, "o enquadramento da janela")
            via.confere(
                comandos[0][0] == "pan"
                and comandos[0][1] == 0
                and perto((consultada.top + 26 + comandos[0][2],), (janela / 2,)),
                "a janela desce até a ave ficar no meio dela",
                obtido=comandos,
            )
            desce = comandos[0][2]
        with via.etapa("Arrasta para ver; pinça para aproximar"):
            app.no_loop(lambda: visor().on_interaction_start(None))
            app.drenar()
            via.confere(not dica_da_arvore().visible, "a dica some no primeiro gesto")
            app.no_loop(lambda: visor().on_interaction_update(SimpleNamespace(scale=1.0)))
            app.drenar()
            via.confere(escala_mostrada() == "100%", "arrastar não muda o tamanho")
            app.no_loop(lambda: visor().on_interaction_update(SimpleNamespace(scale=1.6)))
            app.drenar()
            via.confere(escala_mostrada() == "160%", "a pinça aparece na escala", obtido=escala_mostrada())
            app.no_loop(lambda: visor().on_interaction_update(SimpleNamespace(scale=100)))
            app.drenar()
            via.confere(escala_mostrada() == "250%", "e para no limite de aproximação", obtido=escala_mostrada())
        with via.etapa("Botões − e +"):
            app.tocar_icone(ft.Icons.ADD)
            app.drenar()
            via.confere(
                len(comandos) == 1 and escala_mostrada() == "250%", "+ no limite não tem o que pedir", obtido=comandos
            )
            app.tocar_icone(ft.Icons.REMOVE)
            app.esperar(lambda: len(comandos) == 2, "o comando de afastar")
            via.confere(
                comandos[1] == ("zoom", 0.8) and escala_mostrada() == "200%",
                "− pede para afastar e a escala acompanha",
                obtido=comandos,
            )
        with via.etapa("Volta ao tamanho"):
            app.tocar_em("Tamanho real")
            app.esperar(lambda: len(comandos) == 4, "o comando de voltar")
            via.confere(
                comandos[2:] == [("reset", None), ("pan", 0, desce)] and escala_mostrada() == "100%",
                "tamanho real volta a 100%, de novo com a ave no meio",
                obtido=comandos,
            )
        with via.etapa("Casa da árvore abre a ficha; voltar reencontra a árvore"):
            app.tocar_linha(f"GEN31/{ANO - 4}")
            app.esperar_tela("Ficha da ave")
            via.confere(app.titulo() == f"GEN31/{ANO - 4}", "ficha do ancestral", obtido=app.titulo())
            app.voltar()
            app.esperar_tela("Consulta")
            app.esperar(lambda: visor() is not None, "a árvore de volta")
            via.confere(True, "continua na árvore, não na tabela")


# ------------------------------------------------------------
# G02 — o zoom dos botões e o enquadramento (a conta que o app faz)
# ------------------------------------------------------------


def test_zoom_dos_botoes_mantem_o_centro():
    """Com a ave no meio da janela, − e + deixam no meio o que estava no
    meio. Os números são de um celular (janela de 358 × 440) diante de um
    pedigree de 5 gerações (desenho de 742 × 1014, ave no meio da altura)."""
    entrar_com_conta()
    pedigree_no_servador()
    app.sincronizar_agora()
    consultar(AVE, "Piolho")
    comandos = app.comandos_do_visor
    celular = (app.pagina.width - 32, consulta_screen.ALTURA_ARVORE)
    MEIO = (celular[0] / 2, celular[1] / 2)  # ponto da janela que não pode fugir

    with Via("G02", _contagem) as via:
        with via.etapa("O cliente avisa o tamanho real da janela"):
            app.tocar_em("Árvore")
            app.esperar(lambda: visor() is not None and len(comandos) == 1, "a árvore enquadrada")
            arvore = visor().on_size_change.__self__
            via.confere(arvore._vista() is None, "sem o tamanho da janela, o app não corrige o zoom")
            app.no_loop(lambda: visor().on_size_change(SimpleNamespace(width=celular[0], height=celular[1])))
            app.drenar()
            via.confere(
                perto(arvore._vista(), (1.0, 0.0, -287.0)),
                "janela desceu 287 px: a ave no meio",
                obtido=arvore._vista(),
            )

        def ponto_do_meio() -> tuple:
            """Onde está na janela o ponto do desenho que estava no meio."""
            escala, dx, dy = arvore._vista()
            return (escala * MEIO[0] + dx, escala * (MEIO[1] + 287) + dy)

        with via.etapa("+ e − mantêm no meio da janela o que estava no meio"):
            app.tocar_icone(ft.Icons.ADD)
            app.esperar(lambda: len(comandos) == 3, "o zoom e a correção")
            via.confere(
                comandos[1] == ("zoom", 1.25)
                and comandos[2][0] == "pan"
                and perto(comandos[2][1:], (-44.75 / 1.25, -126.75 / 1.25)),
                "+ aproxima e a janela anda o que o meio fugiu (o passo é em unidades do desenho)",
                obtido=comandos[1:],
            )
            via.confere(
                perto(ponto_do_meio(), MEIO) and escala_mostrada() == "125%",
                "o meio continua no meio",
                obtido=(ponto_do_meio(), escala_mostrada()),
            )
            app.tocar_icone(ft.Icons.REMOVE)
            app.esperar(lambda: len(comandos) == 5, "o zoom de volta e a correção")
            via.confere(
                comandos[3] == ("zoom", 0.8)
                and comandos[4][0] == "pan"
                and perto(comandos[4][1:], (44.75, 126.75))
                and perto(arvore._vista(), (1.0, 0.0, -287.0)),
                "− desfaz o + e a ave volta ao mesmo lugar",
                obtido=comandos[3:],
            )
        with via.etapa("Depois que o criador arrasta, só o visualizador sabe onde a janela está"):
            app.no_loop(lambda: visor().on_interaction_start(None))
            app.drenar()
            via.confere(arvore._vista() is None, "o app deixou de saber onde a janela está")
            app.tocar_icone(ft.Icons.ADD)
            app.esperar(lambda: len(comandos) == 6, "só o zoom")
            via.confere(comandos[5] == ("zoom", 1.25), "pede o zoom sem mexer na janela", obtido=comandos[5:])
        with via.etapa("Janela mais larga que o desenho: há um mínimo de aproximação"):
            # No computador a janela costuma ser mais larga que a árvore. Mais
            # afastado do que o mínimo o desenho (com a margem) deixaria de
            # cobrir a janela: o visualizador não aceita — e ainda puxaria
            # para perto em vez de afastar.
            app.no_loop(lambda: visor().on_size_change(SimpleNamespace(width=1200, height=440)))
            app.drenar()
            minimo = 1200 / (742 + 120)  # desenho de 5 gerações: 742 de largura
            app.tocar_em("Tamanho real")
            app.esperar(lambda: len(comandos) == 8, "o tamanho real de novo")
            via.confere(
                comandos[6:] == [("reset", None), ("pan", 0, -287.0)] and perto(arvore._vista(), (1.0, 0.0, -287.0)),
                "100% e a ave no meio",
                obtido=comandos[6:],
            )
            app.tocar_icone(ft.Icons.REMOVE)
            app.drenar()
            via.confere(
                len(comandos) == 8 and escala_mostrada() == "100%", "− não afasta abaixo do mínimo", obtido=comandos[8:]
            )
            app.tocar_icone(ft.Icons.ADD)
            app.esperar(lambda: len(comandos) == 10, "o zoom e a correção")
            via.confere(
                escala_mostrada() == "139%"
                and perto(arvore._vista(), (minimo, 60 * minimo, -287 - (minimo - 1) * 507)),
                "+ vai ao mínimo que cobre a janela, com a ave no meio da altura",
                obtido=(escala_mostrada(), arvore._vista()),
            )


# ------------------------------------------------------------
# G03 — ave sem pais conhecidos
# ------------------------------------------------------------


def test_ave_sem_pais_conhecidos():
    entrar_com_conta()
    servidor.outra_alteracao(EMAIL, do_outro_aparelho("SOLTA-001", nome="Solta", sexo="M"))
    # O pai foi cadastrado num aparelho que ainda não sincronizou: a ave
    # chegou com a referência, o pai não.
    servidor.outra_alteracao(EMAIL, do_outro_aparelho("FILHA-001", nome="Filha", sexo="F", pai_id="pai-que-nao-chegou"))
    app.sincronizar_agora()

    with Via("G03", _contagem) as via:
        with via.etapa("Consulta ave sem filiação"):
            consultar("SOLTA-001", "Solta")
            via.confere(
                app.textos().count("Não informado") == 2,
                "pai e mãe marcados como não informados",
                obtido=app.textos()[:20],
            )
            via.confere(
                app.contem("Ave", "Pais") and not app.contem("Avós"),
                "só as linhas que existem",
                obtido=app.textos()[:16],
            )
            via.confere(app.contem(f"SOLTA-001/{ANO}"), "a própria ave na tabela")
        with via.etapa("Pai que ainda não chegou de outro aparelho"):
            consultar("FILHA-001", "Filha")
            app.esperar(lambda: app.contem("Não encontrada no plantel"), "o aviso do ancestral ausente")
            via.confere(
                app.textos().count("Não informado") == 1 and not app.contem("Avós"),
                "o pai ausente é apontado, a mãe fica em branco e não se inventa os avós",
                obtido=app.textos()[:22],
            )
        with via.etapa("A árvore mostra o mesmo, sem casas falsas"):
            app.tocar_em("Árvore")
            app.esperar(lambda: app.contem("Não encontrada no plantel"), "a árvore")
            via.confere(
                not app.contem("Não informado"), "na árvore entra só o que foi informado", obtido=app.textos()[:14]
            )


# ------------------------------------------------------------
# G04 — gerar PDF do pedigree
# ------------------------------------------------------------


def test_gerar_pdf_do_pedigree():
    entrar_com_conta()
    pedigree_no_servador()
    perfil_no_servador()
    app.sincronizar_agora()
    consultar(AVE, "Piolho")

    estado = {"compartilhar": None, "salvar": None, "caminho": "C:/AppFLY/Pedigree.pdf"}
    compartilhados, salvos = [], []
    real_share, real_save = ft.Share.share_files, ft.FilePicker.save_file

    async def share_files(self, files, **opcoes):
        if estado["compartilhar"]:
            raise estado["compartilhar"]
        compartilhados.append((list(files), opcoes))

    async def save_file(self, **opcoes):
        salvos.append(opcoes)
        if estado["salvar"]:
            raise estado["salvar"]
        return estado["caminho"]

    # A folha de compartilhamento e a tela de salvar são do sistema: aqui
    # se confere o que o app entrega a elas.
    ft.Share.share_files, ft.FilePicker.save_file = share_files, save_file
    titulo = f"Pedigree de {AVE}/{ANO}"
    nome = f"Pedigree-{AVE}-{ANO}.pdf"
    try:
        with Via("G04", _contagem) as via:
            with via.etapa("Toca em Gerar PDF: o PDF é gerado com o cabeçalho do criador"):
                diagnostico.limpar()
                app.tocar_em("Gerar PDF")
                app.esperar(lambda: app.titulo_do_dialogo() == titulo, "o diálogo do pedigree pronto", 10)
                via.confere(
                    app.contem_no_dialogo("O pedigree está pronto."),
                    "diálogo oferece o documento",
                    obtido=app.textos_do_dialogo(),
                )
                via.confere(
                    diagnostico.erros() == [],
                    "gerar o PDF não registra erro",
                    obtido=[e["mensagem"] for e in diagnostico.erros()],
                )
            with via.etapa("Compartilhar"):
                app.tocar_no_dialogo("Compartilhar")
                app.esperar(lambda: compartilhados, "a folha de compartilhamento", 5)
                arquivos, opcoes = compartilhados[0]
                via.confere(
                    len(arquivos) == 1 and arquivos[0].name == nome and arquivos[0].mime_type == "application/pdf",
                    "um arquivo PDF com o nome do pedigree",
                    obtido=[(a.name, a.mime_type) for a in arquivos],
                )
                conteudo = arquivos[0].data
                textos = _pdf.textos(conteudo)
                via.confere(conteudo.startswith(b"%PDF-1.") and "PEDIGREE" in textos, "é um PDF de pedigree")
                via.confere(
                    "João da Silva" in textos and "Canaril Aurora" in textos,
                    "cabeçalho com o criador do Perfil",
                    obtido=textos[:6],
                )
                via.confere(
                    f"{AVE}/{ANO}" in textos and f"GEN31/{ANO - 4}" in textos and "Tataravós" in textos,
                    "com as 5 gerações",
                    obtido=textos[6:12],
                )
                via.confere(opcoes.get("title") == titulo, "título do compartilhamento", obtido=opcoes)
                via.confere(app.titulo_do_dialogo() == titulo, "o diálogo segue aberto: ainda dá para salvar")
            with via.etapa("…ou Salvar no aparelho"):
                app.tocar_no_dialogo("Salvar no aparelho")
                app.esperar(lambda: salvos, "a tela de salvar do sistema", 5)
                via.confere(
                    salvos[0]["file_name"] == nome
                    and salvos[0]["src_bytes"] == conteudo
                    and salvos[0]["allowed_extensions"] == ["pdf"],
                    "o seletor recebe nome, conteúdo e tipo",
                    obtido=[(k, v if k != "src_bytes" else f"{len(v)} bytes") for k, v in salvos[0].items()],
                )
                app.esperar(lambda: app.dialogo() is None, "o diálogo fechar")
                via.confere(app._ultimo_aviso() == "Pedigree salvo.", "aviso de salvo", obtido=app._ultimo_aviso())
            with via.etapa("Desistir de salvar não fecha o diálogo nem avisa"):
                app.limpar_avisos()
                estado["caminho"] = None
                app.tocar_em("Gerar PDF")
                app.esperar(lambda: app.titulo_do_dialogo() == titulo, "o diálogo de novo", 10)
                app.tocar_no_dialogo("Salvar no aparelho")
                app.esperar(lambda: len(salvos) == 2, "a tela de salvar de novo", 5)
                app.drenar()
                via.confere(
                    app.titulo_do_dialogo() == titulo and app.avisos() == [],
                    "o criador desistiu: tudo como estava",
                    obtido=(app.titulo_do_dialogo(), app.avisos()),
                )
                app.responder("Fechar")
                via.confere(app.dialogo() is None, "Fechar fecha o diálogo")
            with via.etapa("Falha ao compartilhar: o diálogo explica e o erro fica no Diagnóstico"):
                estado["compartilhar"] = RuntimeError("sem aplicativo de destino")
                diagnostico.limpar()
                app.tocar_em("Gerar PDF")
                app.esperar(lambda: app.titulo_do_dialogo() == titulo, "o diálogo de novo", 10)
                app.tocar_no_dialogo("Compartilhar")
                app.esperar(
                    lambda: app.contem_no_dialogo("Não foi possível compartilhar. Tente salvar no aparelho."),
                    "a explicação no diálogo",
                    5,
                )
                erros = diagnostico.erros()
                via.confere(
                    len(erros) == 1
                    and erros[0]["origem"] == "compartilhar o pedigree"
                    and erros[0]["acao"] == "Compartilhar o pedigree",
                    "o erro registrado com a ação",
                    obtido=[(e["origem"], e["acao"]) for e in erros],
                )
                via.confere(app.titulo_do_dialogo() == titulo, "e o diálogo segue aberto")
                app.responder("Fechar")
            with via.etapa("Falha ao salvar: idem"):
                estado["compartilhar"], estado["salvar"] = None, OSError("sem espaço")
                diagnostico.limpar()
                app.tocar_em("Gerar PDF")
                app.esperar(lambda: app.titulo_do_dialogo() == titulo, "o diálogo de novo", 10)
                app.tocar_no_dialogo("Salvar no aparelho")
                app.esperar(
                    lambda: app.contem_no_dialogo("Não foi possível salvar. Tente compartilhar."), "a explicação", 5
                )
                via.confere(
                    diagnostico.erros()[0]["origem"] == "salvar o pedigree"
                    and diagnostico.erros()[0]["acao"] == "Salvar o pedigree",
                    "o erro registrado com a ação",
                    obtido=[(e["origem"], e["acao"]) for e in diagnostico.erros()],
                )
                app.responder("Fechar")
                via.confere(
                    app.nome_da_tela == "Consulta" and app.contem("Tataravós"),
                    "a consulta segue como estava",
                    obtido=app.nome_da_tela,
                )
    finally:
        ft.Share.share_files, ft.FilePicker.save_file = real_share, real_save


# ------------------------------------------------------------
# G05 — abrir a genealogia a partir da ficha
# ------------------------------------------------------------


def test_genealogia_pela_ficha():
    entrar_com_conta()
    pedigree_no_servador()
    app.sincronizar_agora()
    app.aba("Aves")
    app.esperar_tela("Aves")
    app.abrir_card("Piolho")
    app.esperar_tela("Ficha da ave")

    with Via("G05", _contagem) as via:
        with via.etapa("Abre a ficha → toca em Ver genealogia"):
            app.tocar_em("Ver genealogia")
            app.esperar_tela("Consulta")
            app.esperar(lambda: visor() is not None, "a árvore abrir")
            via.confere(
                not app.contem("Tataravós") and dica_da_arvore().visible,
                "abre já na árvore, sem passar pela tabela",
                obtido=app.textos()[:16],
            )
            via.confere(
                app.contem("Piolho", f"GEN02/{ANO - 1}", f"GEN03/{ANO - 1}"),
                "a árvore é a da ave da ficha",
                obtido=app.textos()[:16],
            )
            via.confere(
                campo_de_busca().value == f"{AVE}/{ANO}",
                "com a anilha dela no campo de busca",
                obtido=campo_de_busca().value,
            )
            app.esperar(lambda: any(c[0] == "pan" for c in app.comandos_do_visor), "o enquadramento da janela")
            via.confere(True, "pedigree de 5 gerações: abre com a ave no meio da janela")
        with via.etapa("Na árvore, voltar ao tamanho mantém a ave no meio"):
            app.tocar_em("Tamanho real")
            app.esperar(lambda: [c[0] for c in app.comandos_do_visor[-2:]] == ["reset", "pan"], "o tamanho real")
            via.confere(escala_mostrada() == "100%", "volta a 100%", obtido=escala_mostrada())
        with via.etapa("A aba Tabela continua a um toque"):
            app.tocar_em("Tabela")
            app.esperar(lambda: app.contem("Tataravós") and visor() is None, "a tabela")
            via.confere(
                app.contem("Pais", "Avós", "Bisavós", "Tataravós"),
                "o pedigree em tabela aparece",
                obtido=app.textos()[:24],
            )
        with via.etapa("Voltar retorna à ficha"):
            app.voltar()
            app.esperar_tela("Ficha da ave")
            via.confere(app.titulo() == f"{AVE}/{ANO}", "de volta à ficha", obtido=app.titulo())
        with via.etapa("Tocar na aba Consulta de novo começa outra consulta"):
            app.tocar_em("Ver genealogia")
            app.esperar_tela("Consulta")
            app.aba("Painel")
            app.esperar_tela("Painel")
            app.aba("Consulta")
            app.esperar_tela("Consulta")
            via.confere(
                app.contem("Digite a anilha ou o nome da ave") and not app.contem("Tataravós"),
                "a aba abre uma consulta nova",
                obtido=app.textos()[:10],
            )


# ------------------------------------------------------------
# G06 — consulta sem aves ou com ave inexistente
# ------------------------------------------------------------


def test_consulta_sem_ave():
    entrar_com_conta()  # conta sem nenhuma ave

    with Via("G06", _contagem) as via:
        with via.etapa("Consulta sem aves"):
            app.aba("Consulta")
            app.esperar_tela("Consulta")
            via.confere(
                app.contem("Seu plantel está vazio", "Cadastre aves para consultar o pedigree."),
                "explica que não há aves",
                obtido=app.textos()[:8],
            )
            app.tocar_em("Cadastrar ave")
            app.esperar_tela("Cadastro de ave")
            via.confere(True, "o atalho leva ao cadastro")
            app.voltar()
            app.esperar_tela("Consulta")
        with via.etapa("Busca por anilha que não existe"):
            servidor.outra_alteracao(EMAIL, do_outro_aparelho("UMA-001", nome="Única"))
            via.confere(
                app.sincronizar_agora() == "Tudo sincronizado.",
                "a ave chega do outro aparelho",
                obtido=app._ultimo_aviso(),
            )
            app.digitar("Buscar", "NAO-EXISTE")
            app.esperar(lambda: app.contem("Nenhuma ave encontrada"), "o aviso de busca vazia")
            via.confere(
                app.contem("Confira a anilha ou o nome") and not app.contem("Única"),
                "explica o que fazer e não mostra outra ave",
                obtido=app.textos()[:10],
            )
        with via.etapa("Ave que estava sendo consultada é excluída em outro aparelho"):
            consultar("UMA-001", "Única")
            via.confere(app.contem("Não informado"), "o pedigree da ave única")
            unica = aves_no_servador()["UMA-001"]
            servidor.outra_alteracao(
                EMAIL, {**unica, "deleted": True, "updated_at": (datetime.now(UTC) + timedelta(seconds=1)).isoformat()}
            )
            via.confere(app.sincronizar_agora() == "Tudo sincronizado.", "a exclusão chega", obtido=app._ultimo_aviso())
            app.esperar(lambda: app.contem("Esta ave não está mais no plantel"), "o aviso de ave sumida")
            via.confere(
                not app.contem("Não informado") and app.nome_da_tela == "Consulta",
                "a tabela sai e o criador continua na Consulta",
                obtido=app.textos()[:12],
            )


def main():
    try:
        return _suitec.main(globals(), limpar=limpar)
    finally:
        # O app do último bloco sai antes de a pasta de teste ser apagada.
        if app is not None:
            app.encerrar()


if __name__ == "__main__":
    sys.exit(main())
