# ------------------------------------------------------------
# rodar.py — provas no cliente Flutter de verdade
# ------------------------------------------------------------
# Duas coisas do AppFLY só existem do lado Dart do Flet, que os testes de
# ponta a ponta (app/tests) não rodam — lá a página é simulada:
#
#   • test/voltar_test.dart — o botão Voltar. O app tem uma tela só (uma view
#     do Flet); sem intervenção do app, o Voltar do Android fecha o app em
#     qualquer tela. O app responde ao sistema por can_pop=False +
#     on_confirm_pop na view raiz.
#   • test/arvore_test.dart — a árvore genealógica. O desenho maior que a
#     janela não pode ser espremido nela (constrained=false), e o app conta
#     com o que o visualizador faz com os comandos pan, zoom e reset para
#     encaixar a ave no meio da janela e corrigir o zoom dos botões.
#
# As provas sobem o cliente Flet real (flet 0.86.5, Flutter 3.44.8) num teste
# de widget — sem aparelho e sem compilar nada nativo — e fazem o papel do
# Python: mandam a página ao cliente, entregam ao Flutter a mesma mensagem que
# o Android entrega no botão Voltar (popRoute) e leem a matriz do visualizador.
#
# Uso (na raiz do AppFLY; demora cerca de um minuto):
#     python prova_cliente/rodar.py
# Vale repetir quando trocar a versão do Flet ou do Flutter.
# ------------------------------------------------------------
import subprocess
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent          # AppFLY/prova_cliente
APP = AQUI.parent / "app"
sys.path.insert(0, str(APP / "tools"))
import build_env  # noqa: E402

flutter = build_env.HOME / "flutter" / build_env.FLUTTER / "bin" / "flutter.bat"
env = build_env.ambiente({"FLET_TEST_DISABLE_FVM": "1"})
if not flutter.exists():
    raise SystemExit("Ferramentas privadas do build ausentes; rode primeiro: "
                     "python app/tools/setup_build.py")

comandos = (
    # Sem --offline: o conjunto de teste do Flutter (test_api e companhia)
    # pode não estar no cache privado. O pub baixa só o que falta, nas
    # versões fixadas pelo SDK.
    ["pub", "get"],
    ["test", "test", "--reporter", "expanded"],
)
for comando in comandos:
    print(f"\n$ flutter {' '.join(comando)}", flush=True)
    codigo = subprocess.call([str(flutter), *comando], cwd=AQUI, env=env)
    if codigo:
        print(f"(código {codigo})", flush=True)
        sys.exit(codigo)
