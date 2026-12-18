# ============================================================
# tests/test_idioma.py — o idioma do app, de ponta a ponta
# ------------------------------------------------------------
# A escolha pelas bandeiras (na tela de entrada e no menu Conta), o app
# inteiro no idioma novo sem reiniciar, o servidor recebendo o idioma do
# app e os catálogos completos nos cinco idiomas.
# Uso: python tests/test_idioma.py
# ============================================================
import ast
import os
import re
import sys
from datetime import UTC, datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _app_e2e
import _controles
import _isolated  # noqa: F401 — dados fictícios, rede bloqueada, sessão de teste
import _suitec
import flet as ft
from _app_e2e import NOME_ENTRADA
from _via import Via
from services import domain, i18n
from services.api_client import api

_contagem = {"n": 0}
app = None
servidor = None
IDIOMAS = ("en", "es", "fr", "it", "de")
CAMPO = re.compile(r"\{(\w+)")


# Via(s) de tools/vias.py coberta(s) por cada bloco (lido por tools/testar_vias.py).
COBERTURA = {
    "test_idioma_pela_bandeira_na_entrada": ["I01"],
    "test_idioma_pelo_menu_conta": ["I02"],
    "test_catalogos_completos": ["I03"],
}


def limpar():
    """Cada bloco começa com o app em português (o idioma é do processo inteiro)."""
    i18n.definir_idioma(i18n.IDIOMA_PADRAO)


def ok(condicao, mensagem):
    """Uma conferência avulsa (as dos blocos de ponta a ponta são via.confere)."""
    _contagem["n"] += 1
    if not condicao:
        raise AssertionError(mensagem)


def abrir_app():
    """O celular sai da fábrica e o app abre na primeira tela."""
    global app, servidor
    app, servidor = _app_e2e.recomecar(app)
    return app


def bandeira(raiz, pais: str):
    """O controle tocável mais próximo da bandeira de um país (br, gb, de...)."""
    alvos = [
        controle
        for controle in _controles.todos(raiz)
        if getattr(controle, "on_click", None)
        and any(isinstance(c, ft.Image) and str(c.src) == f"bandeiras/{pais}.svg" for c in _controles.todos(controle))
    ]
    # Da bandeira sozinha (o botão do canto, as do menu Conta) à linha inteira (as da lista de idiomas).
    return min(alvos, key=lambda controle: sum(1 for _ in _controles.todos(controle))) if alvos else None


def frases_do_app() -> set:
    """Toda frase que o app passa a t(): as chamadas no código, os valores das tabelas Rotulos e as
    constantes de texto dos módulos que chegam a t() pelo nome (o subtítulo, em config.py)."""
    raiz = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    arquivos = []
    for pasta in ("screens", "components", "fluxo", "services"):
        for nome in sorted(os.listdir(os.path.join(raiz, pasta))):
            caminho = os.path.join(raiz, pasta, nome)
            if nome.endswith(".py") and nome != "__init__.py" and "idiomas" not in caminho and nome != "i18n.py":
                arquivos.append(caminho)
    arquivos += [os.path.join(raiz, nome) for nome in ("main.py", "config.py")]

    constantes = {}
    arvores = {}
    for caminho in arquivos:
        with open(caminho, encoding="utf-8") as arquivo:
            arvore = ast.parse(arquivo.read())
        arvores[caminho] = arvore
        for no in arvore.body:
            if (
                isinstance(no, ast.Assign)
                and len(no.targets) == 1
                and isinstance(no.targets[0], ast.Name)
                and isinstance(no.value, ast.Constant)
                and isinstance(no.value.value, str)
            ):
                constantes[(caminho, no.targets[0].id)] = no.value.value
    do_config = {nome: texto for (caminho, nome), texto in constantes.items() if caminho.endswith("config.py")}

    chaves = set()
    for caminho, arvore in arvores.items():
        for no in ast.walk(arvore):
            if not isinstance(no, ast.Call) or not no.args:
                continue
            funcao = no.func
            if isinstance(funcao, ast.Name):
                nome = funcao.id
            else:
                nome = funcao.attr if isinstance(funcao, ast.Attribute) else ""
            primeiro = no.args[0]
            if nome == "t" and isinstance(primeiro, ast.Constant) and isinstance(primeiro.value, str):
                chaves.add(primeiro.value)
            elif nome == "t" and isinstance(primeiro, ast.Name):
                chaves.add(constantes.get((caminho, primeiro.id), do_config.get(primeiro.id)))
            elif nome in ("Rotulos", "_rotulos") and isinstance(primeiro, ast.Dict):
                for valor in primeiro.values:
                    if isinstance(valor, ast.Constant) and isinstance(valor.value, str):
                        chaves.add(valor.value)
    chaves.discard(None)
    return chaves


def test_textos_no_idioma():
    """t(), as tabelas de rótulos, as datas e os códigos de idioma."""
    ok(i18n.idioma_ativo() == "pt-BR", "o app abre em português")
    ok(i18n.t("Salvar") == "Salvar", "em português, a frase é o próprio texto")
    ok(i18n.t("Olá, {a0}", a0="Ana") == "Olá, Ana", "os campos são preenchidos")
    ok(domain.data_br("2024-05-01") == "01/05/2024", "data no formato brasileiro")
    ok(domain.SEXO_ROTULOS["M"] == "Macho", "tabela de rótulos em português")
    ok(
        i18n.pagina_no_idioma("http://x/a?b=1") == "http://x/a?b=1&lang=pt-BR",
        "a página do servidor leva o idioma do app",
    )

    ok(i18n.idioma_valido("pt") == "pt-BR", "pt designa o português do app")
    ok(i18n.idioma_valido("PT_br") == "pt-BR", "o código é normalizado")
    ok(i18n.idioma_valido("en-US") == "en", "a língua com outro país cai no idioma do app")
    ok(i18n.idioma_valido("xx") is None and i18n.idioma_valido(None) is None, "código desconhecido não vira idioma")
    ok(not i18n.definir_idioma("xx") and i18n.idioma_ativo() == "pt-BR", "código inválido não troca o idioma")

    for codigo, salvar in (
        ("en", "Save"),
        ("es", "Guardar"),
        ("fr", "Enregistrer"),
        ("it", "Salva"),
        ("de", "Speichern"),
    ):
        ok(i18n.definir_idioma(codigo), f"troca para {codigo}")
        ok(i18n.t("Salvar") == salvar, f"Salvar em {codigo}")
        ok(i18n.t("Salvar") != "Salvar" or codigo == "pt-BR", f"o texto mudou em {codigo}")

    ok(i18n.idioma_ativo() == "de", "o idioma em vigor é o alemão")
    ok(i18n.t("Olá, {a0}", a0="Ana") == "Hallo, Ana", "os campos são preenchidos em alemão")
    ok(
        domain.SEXO_ROTULOS["M"] == "Hahn" and domain.SAIDA_ROTULOS["VENDA"] == "Verkauf",
        "as tabelas mudam com o idioma",
    )
    ok(domain.data_br("2024-05-01") == "01.05.2024", "data no formato alemão")
    # Sem fuso no ISO, conta como UTC e vira a hora do aparelho; o formato é o do idioma.
    sem_fuso = datetime.fromisoformat("2024-05-01T10:30:00").replace(tzinfo=UTC)
    esperada = sem_fuso.astimezone().strftime("%d.%m.%Y %H:%M")
    ok(domain.data_hora_br("2024-05-01T10:30:00") == esperada, "data com hora no formato alemão")
    ok(i18n.formato_de_hora_curta() == "%d.%m %H:%M", "dia, mês e hora no formato alemão")
    ok(
        i18n.pagina_no_idioma("http://x/termos") == "http://x/termos?lang=de",
        "a página do servidor leva o idioma do app",
    )
    ok(i18n.bandeira_de("de") == "bandeiras/de.svg", "a bandeira do idioma")
    ok(i18n.locale_de("pt-BR") == ("pt", "BR"), "o idioma dos componentes nativos")
    com_repr = i18n.t("Instante inválido: {texto!r}", texto="x")
    ok(com_repr == i18n._catalogo("de").get("Instante inválido: {texto!r}", "Instante inválido: 'x'"), "campo com !r")

    ok(i18n.definir_idioma("pt-BR"), "volta ao português")
    ok(i18n.t("Salvar") == "Salvar" and domain.SEXO_ROTULOS["M"] == "Macho", "tudo volta ao português")
    ok(
        i18n.t("Frase que ninguém traduziu, {a0}", a0=1) == "Frase que ninguém traduziu, 1",
        "frase sem tradução fica como está",
    )


def test_catalogos_completos():
    chaves = frases_do_app()
    with Via("I03", _contagem) as via:
        with via.etapa("Frases do app são recolhidas do código"):
            via.confere(len(chaves) > 400, "mais de quatrocentas frases recolhidas", obtido=len(chaves))
            via.confere(
                {
                    "Salvar",
                    "Macho",
                    "Controle de Plantel",
                    "Olá, {a0}",
                    "Confira antes de compartilhar. O relatório traz a tela, a ação e o erro — nunca a sua senha "
                    "nem os dados do seu plantel.",
                }
                <= chaves,
                "chaves das telas, das tabelas de rótulos e das constantes",
            )
        for idioma in IDIOMAS:
            catalogo = i18n._catalogo(idioma)
            with via.etapa(f"Cada idioma tem todas as frases: {idioma}"):
                faltam = sorted(chave for chave in chaves if chave not in catalogo)
                via.confere(not faltam, f"toda frase tem tradução em {idioma}", obtido=faltam[:5])
                sobram = sorted(set(catalogo) - chaves)
                via.confere(not sobram, f"{idioma}: não sobra tradução de frase que o app não usa", obtido=sobram[:5])
            with via.etapa(f"Os campos de cada frase coincidem: {idioma}"):
                erradas = sorted(
                    chave
                    for chave in chaves & set(catalogo)
                    if sorted(CAMPO.findall(chave)) != sorted(CAMPO.findall(catalogo[chave]))
                    or not catalogo[chave].strip()
                )
                via.confere(not erradas, f"os campos coincidem em {idioma}", obtido=erradas[:5])


def test_idioma_pela_bandeira_na_entrada():
    app = abrir_app()
    with Via("I01", _contagem) as via:
        with via.etapa("Toca na bandeira do idioma em uso"):
            app.esperar_tela(NOME_ENTRADA)
            via.confere(
                app.contem("Acesse com suas credenciais"), "a entrada está em português", obtido=app.textos()[:8]
            )
            alvo = bandeira(app.tela, "br")
            via.confere(alvo is not None, "a bandeira do Brasil está no canto da entrada")
            app.tocar(alvo)
            app.esperar(lambda: app.titulo_do_dialogo() == "Idioma", "a lista de idiomas abrir")
        with via.etapa("Lista de idiomas é aberta"):
            via.confere(
                app.contem_no_dialogo("Português (Brasil)", "English", "Español", "Français", "Italiano", "Deutsch"),
                "os seis idiomas, cada um com o nome escrito nele mesmo",
                obtido=app.textos_do_dialogo(),
            )
            via.confere(
                all(bandeira(app.dialogo(), pais) is not None for pais in ("br", "gb", "es", "fr", "it", "de")),
                "cada linha com a sua bandeira",
            )
        with via.etapa("Escolhe um idioma"):
            app.tocar(_controles.item_de_lista(app.dialogo(), "Deutsch"))
        with via.etapa("A tela de entrada é remontada no idioma novo"):
            app.esperar(
                lambda: app.contem("Melde dich mit deinen Zugangsdaten an"), "a entrada ser remontada em alemão", 5
            )
            via.confere(
                app.campo("E-Mail") is not None and app.campo("Passwort") is not None,
                "os campos da entrada em alemão",
                obtido=app.textos()[:10],
            )
            via.confere(app.botao("Konto erstellen") is not None, "o botão de criar conta em alemão")
            via.confere(app.dialogo() is None, "a lista de idiomas fechou")
            via.confere(bandeira(app.tela, "de") is not None, "a bandeira do canto agora é a da Alemanha")
            via.confere(app.nome_da_tela == NOME_ENTRADA, "continua na tela de entrada", obtido=app.nome_da_tela)
        with via.etapa("O cadastro também vem no idioma novo, com os documentos do site"):
            app.tocar_em("Konto erstellen")
            app.esperar_tela("Konto erstellen")
            via.confere(
                app.contem("Ich habe die ", " und die ", " gelesen und akzeptiere sie."),
                "a frase do aceite em alemão, em volta dos dois links",
                obtido=app.textos()[:14],
            )
            via.confere(
                app.botao("Nutzungsbedingungen") is not None and app.botao("Datenschutzerklärung") is not None,
                "os dois documentos do site são links, em alemão",
            )
            app.voltar()
            app.esperar_tela(NOME_ENTRADA)
        with via.etapa("Fecha e abre o app: continua no idioma escolhido"):
            app.reabrir()
            app.esperar(lambda: app.contem("Melde dich mit deinen Zugangsdaten an"), "a entrada abrir em alemão", 6)
            via.confere(i18n.idioma_ativo() == "de", "o idioma guardado é o alemão")
        with via.etapa("Volta ao português pelo mesmo caminho"):
            app.tocar(bandeira(app.tela, "de"))
            app.esperar(lambda: app.titulo_do_dialogo() == "Sprache", "a lista de idiomas abrir em alemão")
            app.tocar(_controles.item_de_lista(app.dialogo(), "Português (Brasil)"))
            app.esperar(lambda: app.contem("Acesse com suas credenciais"), "a entrada voltar ao português", 5)
            via.confere(
                app.nome_da_tela == NOME_ENTRADA and app.dialogo() is None and i18n.idioma_ativo() == "pt-BR",
                "de volta à entrada em português",
            )


def test_idioma_pelo_menu_conta():
    app = abrir_app()
    servidor.criar_conta()
    try:
        with Via("I02", _contagem) as via:
            with via.etapa("Abre o menu Conta"):
                app.entrar()
                app.aba("Conta")
                app.esperar(lambda: app.titulo_do_dialogo() == "Conta", "o menu Conta abrir")
                via.confere(
                    app.contem_no_dialogo("Idioma", "Português (Brasil)", "Termos de Uso", "Política de Cookies"),
                    "o menu traz a escolha de idioma e os documentos do site",
                    obtido=app.textos_do_dialogo()[-6:],
                )
            with via.etapa("Toca numa bandeira"):
                alvo = bandeira(app.dialogo(), "gb")
                via.confere(alvo is not None, "a bandeira do Reino Unido está no menu")
                app.tocar(alvo)
            with via.etapa("O menu fecha e a tela aberta é remontada no idioma novo"):
                app.esperar(
                    lambda: app.dialogo() is None and app.contem("Dashboard", "Birds"),
                    "o painel remontado em inglês",
                    5,
                )
                via.confere(not app.contem("Painel"), "não sobrou texto em português na barra")
                via.confere(i18n.idioma_ativo() == "en", "o idioma do app é o inglês")
            with via.etapa("Os pedidos ao servidor vão com o idioma do app"):
                servidor.idiomas_vistos.clear()
                api.me()
                via.confere(
                    servidor.idiomas_vistos == ["en"],
                    "Accept-Language traz o idioma do app",
                    obtido=servidor.idiomas_vistos,
                )
            with via.etapa("Volta ao português pelo mesmo caminho"):
                app.aba("Account")
                app.esperar(lambda: app.titulo_do_dialogo() == "Account", "o menu abrir em inglês")
                via.confere(
                    app.contem_no_dialogo("Terms of Use", "Privacy Policy", "Cookie Policy"),
                    "os documentos do site em inglês no menu",
                    obtido=app.textos_do_dialogo()[-6:],
                )
                app.tocar(bandeira(app.dialogo(), "br"))
                app.esperar(
                    lambda: app.dialogo() is None and app.contem("Painel", "Aves"), "o painel de volta em português", 5
                )
                via.confere(app.nome_da_tela == "Painel", "continua no painel", obtido=app.nome_da_tela)
    finally:
        i18n.definir_idioma(i18n.IDIOMA_PADRAO)


def main():
    return _suitec.main(globals(), limpar=limpar)


if __name__ == "__main__":
    sys.exit(main())
