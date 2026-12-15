# ============================================================
# tools/patch_app.py — Ajustes pós-geração do projeto Android
# ------------------------------------------------------------
# 1) MainActivity -> FlutterFragmentActivity (exigência do local_auth,
#    usado pelo cofre de chaves e pela digital).
# 2) allowBackup=false: sessão e plantel ficam só no aparelho.
# 3) Remove o Android TV por inteiro: o app é só celular; sem isto a
#    Play Store lista o app como compatível com TV (o recurso leanback e
#    a categoria LEANBACK_LAUNCHER do ícone na tela inicial da TV).
# 4) http:// simples: permitido SÓ no build de validação (--dev), que
#    fala com o servidor de desenvolvimento pela rede local. Sem --dev
#    fica proibido: o build de loja só fala https.
# Rodar depois da primeira geração do shell e ANTES do build final. Idempotente.
# Uso: python tools/patch_app.py [raiz_do_build_flutter] [--dev]
# ============================================================
import os
import re
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
_args = [a for a in sys.argv[1:] if not a.startswith("--")]
BUILD_FLUTTER = _args[0] if _args else os.path.join(os.getcwd(), "build", "flutter")
DEV = "--dev" in sys.argv[1:]


def _manifesto(build_flutter):
    return os.path.join(build_flutter, "android", "app", "src", "main",
                        "AndroidManifest.xml")


def _ler(build_flutter):
    with open(_manifesto(build_flutter), encoding="utf-8") as stream:
        return stream.read()


def _gravar(build_flutter, manifest):
    with open(_manifesto(build_flutter), "w", encoding="utf-8") as stream:
        stream.write(manifest)


def _fragment_activity(build_flutter):
    """O plugin local_auth exige que a MainActivity seja uma
    FlutterFragmentActivity (o template do Flet usa FlutterActivity)."""
    base = os.path.join(build_flutter, "android", "app", "src", "main", "kotlin")
    trocados = 0
    for raiz, _dirs, arquivos in os.walk(base):
        for nome in arquivos:
            if nome != "MainActivity.kt":
                continue
            caminho = os.path.join(raiz, nome)
            with open(caminho, "r", encoding="utf-8") as f:
                texto = f.read()
            if "FlutterFragmentActivity" in texto:
                continue
            novo = texto.replace(
                "import io.flutter.embedding.FlutterActivity",
                "import io.flutter.embedding.FlutterActivity\n"
                "import io.flutter.embedding.FlutterFragmentActivity")
            novo = novo.replace("class MainActivity : FlutterActivity()",
                                "class MainActivity : FlutterFragmentActivity()")
            if novo != texto:
                with open(caminho, "w", encoding="utf-8") as f:
                    f.write(novo)
                trocados += 1
    print(f"[PATCH+] MainActivity -> FlutterFragmentActivity ({trocados})")


def _definir_atributo(manifest: str, atributo: str, valor: str) -> str:
    """Põe `atributo="valor"` na tag <application>, criando ou trocando."""
    padrao = rf'{atributo}="[^"]*"'
    if re.search(padrao, manifest):
        return re.sub(padrao, f'{atributo}="{valor}"', manifest, count=1)
    return manifest.replace("<application", f'<application {atributo}="{valor}"', 1)


def _disable_backup(build_flutter):
    _gravar(build_flutter, _definir_atributo(_ler(build_flutter),
                                             "android:allowBackup", "false"))
    print("[PATCH+] allowBackup=false")


def _http_simples(build_flutter, permitir: bool):
    valor = "true" if permitir else "false"
    _gravar(build_flutter, _definir_atributo(
        _ler(build_flutter), "android:usesCleartextTraffic", valor))
    motivo = ("build de validação: fala com o servidor de desenvolvimento pela rede"
              if permitir else "build de loja: só https")
    print(f"[PATCH+] usesCleartextTraffic={valor} ({motivo})")


def _remover_leanback(build_flutter):
    texto = _ler(build_flutter)
    # O recurso (exigência de TV) e a categoria do ícone na tela inicial da TV.
    novo = re.sub(r"[ \t]*<uses-feature[^>]*leanback[^>]*/>\s*\n?", "", texto, flags=re.I)
    novo = re.sub(r"[ \t]*<category[^>]*LEANBACK_LAUNCHER[^>]*/>[^\n]*\n?", "", novo)
    if novo != texto:
        _gravar(build_flutter, novo)
        print("[PATCH+] Android TV removido (leanback e LEANBACK_LAUNCHER)")
    else:
        print("[PATCH+] Android TV já ausente")


def main():
    if not os.path.exists(_manifesto(BUILD_FLUTTER)):
        raise RuntimeError("AndroidManifest.xml não encontrado; rode primeiro o flet build")
    _disable_backup(BUILD_FLUTTER)
    _fragment_activity(BUILD_FLUTTER)
    _remover_leanback(BUILD_FLUTTER)
    _http_simples(BUILD_FLUTTER, DEV)


if __name__ == "__main__":
    main()
