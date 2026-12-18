# ============================================================
# tests/test_ferramentas_build.py — o que o build decide antes de compilar
# ------------------------------------------------------------
# Sem subir o Gradle: o endereço do servidor de teste, a troca dos
# endereços no config.py da área de build e os ajustes do manifesto
# Android (backup, Android TV e http:// simples só no APK de teste).
# O build de verdade é a via X01 (python app/tools/run_tests.py --build).
# Uso: python tests/test_ferramentas_build.py
# ============================================================
import importlib
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import _isolated  # noqa: F401 — área de testes e rede bloqueada
import _suitec
from _via import Via

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "tools"))
import build_release  # noqa: E402

_contagem = {"n": 0}


# Via(s) de tools/vias.py coberta(s) por cada bloco (lido por tools/testar_vias.py).
COBERTURA = {
    "test_endereco_do_servidor": ["X01"],
    "test_enderecos_do_apk_de_teste": ["X01"],
    "test_enderecos_de_producao": ["X01"],
    "test_manifesto_do_apk_de_teste": ["X01"],
    "test_manifesto_do_build_de_loja": ["X01"],
}

# O essencial do que o Flet gera em android/app/src/main/AndroidManifest.xml.
MANIFESTO_GERADO = """<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission android:name="android.permission.INTERNET" />
    <uses-feature android:name="android.software.leanback" android:required="false" />
    <application android:label="AppFLY" android:name="${applicationName}"
        android:icon="@mipmap/ic_launcher">
        <activity android:name=".MainActivity" android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
                <category android:name="android.intent.category.LEANBACK_LAUNCHER" />   <!-- Google TV -->
            </intent-filter>
        </activity>
    </application>
</manifest>
"""


def pasta_nova() -> Path:
    return Path(tempfile.mkdtemp(dir=_isolated._directory.name))


def manifesto_apos_o_patch(*argumentos) -> str:
    """O manifesto depois de rodar o patch_app sobre o que o Flet gera —
    duas vezes, porque ele tem de dar o mesmo resultado se repetir."""
    raiz = pasta_nova()
    alvo = raiz / "android" / "app" / "src" / "main"
    alvo.mkdir(parents=True)
    (alvo / "AndroidManifest.xml").write_text(MANIFESTO_GERADO, encoding="utf-8")
    # O patch_app lê os argumentos ao ser importado.
    argv, argv_do_patch = sys.argv, ["patch_app.py", str(raiz), *argumentos]
    try:
        sys.argv = argv_do_patch
        import patch_app

        ferramenta = importlib.reload(patch_app)
        ferramenta.main()
        ferramenta.main()
        return (alvo / "AndroidManifest.xml").read_text(encoding="utf-8")
    finally:
        sys.argv = argv
        shutil.rmtree(raiz, ignore_errors=True)


def test_endereco_do_servidor():
    via = Via("X01", _contagem)
    base = build_release._base_do_servidor
    with via.etapa("Só o IP vira http://IP:8000"):
        via.confere(base("192.168.15.8") == "http://192.168.15.8:8000", "IP sem porta", obtido=base("192.168.15.8"))
        via.confere(
            base(" 192.168.15.8:8080/ ") == "http://192.168.15.8:8080",
            "IP e porta, com espaços e barra sobrando",
            obtido=base(" 192.168.15.8:8080/ "),
        )
        via.confere(base("localhost") == "http://localhost:8000", "nome de máquina")
        via.confere(base("http://127.0.0.1:8000") == build_release.SERVIDOR_PADRAO, "sem --servidor é este computador")
        via.confere(base("https://appfly.com.br") == "https://appfly.com.br:8000", "https também é aceito")
    with via.etapa("O que não é um endereço base é recusado"):
        for errado in (
            "ftp://x",
            "http://x:8000/api",
            "http://",
            "http://x:abc",
            "meu servidor",
            "http://x?a=1",
            "",
            "http://x:0",
        ):
            try:
                base(errado)
            except ValueError:
                via.confere(True, f"recusa {errado!r}")
            else:
                via.confere(False, f"recusa {errado!r}", obtido=base(errado))


def test_enderecos_do_apk_de_teste():
    via = Via("X01", _contagem)
    area = pasta_nova()
    try:
        shutil.copy2(RAIZ / "config.py", area / "config.py")
        with via.etapa("Os endereços apontam para o servidor da rede"):
            build_release._endpoints_desenvolvimento(area, "http://192.168.15.8:8000")
            texto = (area / "config.py").read_text(encoding="utf-8")
            for nome, caminho in build_release.PAGINAS:
                via.confere(
                    f'{nome} = "http://192.168.15.8:8000{caminho}"' in texto,
                    f"{nome} trocado",
                    obtido=[linha for linha in texto.splitlines() if linha.startswith(nome)],
                )
        with via.etapa("Continua sendo um build de teste"):
            via.confere("EM_PRODUCAO = False" in texto, "não foi marcado como produção")
    finally:
        shutil.rmtree(area, ignore_errors=True)


def test_enderecos_de_producao():
    # O build de loja troca os cinco endereços; Termos e Cookies podem não estar no release.json.
    via = Via("X01", _contagem)
    area = pasta_nova()
    raiz_real = build_release.ROOT
    build_release.ROOT = pasta_nova()  # o release.json é lido daqui
    base = {
        "API_BASE_URL": "https://appfly.com.br/api/v1",
        "ACCOUNT_DELETION_URL": "https://appfly.com.br/excluir-conta",
    }
    try:
        with via.etapa("release.json antigo: Termos e Cookies ficam ao lado da Política de Privacidade"):
            (build_release.ROOT / "release.json").write_text(
                json.dumps({**base, "PRIVACY_URL": "https://appfly.com.br/privacidade"}), encoding="utf-8"
            )
            shutil.copy2(RAIZ / "config.py", area / "config.py")
            build_release._endpoints_producao(area)
            texto = (area / "config.py").read_text(encoding="utf-8")
            linhas = [linha for linha in texto.splitlines() if linha.startswith(("TERMOS_URL", "COOKIES_URL"))]
            via.confere(
                linhas
                == ['TERMOS_URL = "https://appfly.com.br/termos"', 'COOKIES_URL = "https://appfly.com.br/cookies"'],
                "os dois endereços derivados da Política de Privacidade",
                obtido=linhas,
            )
            via.confere("EM_PRODUCAO = True" in texto, "marcado como produção")
        with via.etapa("release.json com os cinco: vale o que está nele"):
            shutil.copy2(RAIZ / "config.py", area / "config.py")
            (build_release.ROOT / "release.json").write_text(
                json.dumps(
                    {
                        **base,
                        "PRIVACY_URL": "https://appfly.com.br/privacidade",
                        "TERMOS_URL": "https://ajuda.appfly.com.br/termos",
                        "COOKIES_URL": "https://ajuda.appfly.com.br/cookies",
                    }
                ),
                encoding="utf-8",
            )
            build_release._endpoints_producao(area)
            texto = (area / "config.py").read_text(encoding="utf-8")
            linhas = [linha for linha in texto.splitlines() if linha.startswith(("TERMOS_URL", "COOKIES_URL"))]
            via.confere(
                linhas
                == [
                    'TERMOS_URL = "https://ajuda.appfly.com.br/termos"',
                    'COOKIES_URL = "https://ajuda.appfly.com.br/cookies"',
                ],
                "os endereços dados no release.json",
                obtido=linhas,
            )
        with via.etapa("Endereço que não é https continua recusado"):
            (build_release.ROOT / "release.json").write_text(
                json.dumps({**base, "PRIVACY_URL": "http://appfly.com.br/privacidade"}), encoding="utf-8"
            )
            try:
                build_release._endpoints_producao(area)
                via.confere(False, "build recusado", obtido="aceitou http://")
            except RuntimeError as err:
                via.confere("PRIVACY_URL" in str(err), "build recusado", obtido=str(err))
    finally:
        build_release.ROOT = raiz_real
        shutil.rmtree(area, ignore_errors=True)


def test_manifesto_do_apk_de_teste():
    via = Via("X01", _contagem)
    manifesto = manifesto_apos_o_patch("--dev")
    with via.etapa("http:// simples permitido, uma vez só"):
        via.confere(
            manifesto.count("android:usesCleartextTraffic=") == 1
            and 'android:usesCleartextTraffic="true"' in manifesto,
            "o APK de teste fala com o servidor de desenvolvimento pela rede",
            obtido=[linha.strip() for linha in manifesto.splitlines() if "usesCleartext" in linha],
        )
    with via.etapa("Backup dos dados proibido"):
        via.confere(
            manifesto.count("android:allowBackup=") == 1 and 'android:allowBackup="false"' in manifesto,
            "allowBackup=false",
        )
    with via.etapa("Android TV sai por inteiro"):
        via.confere(
            "leanback" not in manifesto.lower(),
            "nem o recurso nem a categoria do ícone da TV",
            obtido=[linha.strip() for linha in manifesto.splitlines() if "LEANBACK" in linha.upper()],
        )
    with via.etapa("O ícone continua na tela inicial do celular"):
        via.confere(
            "android.intent.action.MAIN" in manifesto and "android.intent.category.LAUNCHER" in manifesto,
            "MAIN e LAUNCHER continuam no manifesto",
        )


def test_manifesto_do_build_de_loja():
    via = Via("X01", _contagem)
    manifesto = manifesto_apos_o_patch()
    with via.etapa("http:// simples proibido: a loja só fala https"):
        via.confere(
            manifesto.count("android:usesCleartextTraffic=") == 1
            and 'android:usesCleartextTraffic="false"' in manifesto,
            "usesCleartextTraffic=false",
            obtido=[linha.strip() for linha in manifesto.splitlines() if "usesCleartext" in linha],
        )
    with via.etapa("Android TV e backup: as mesmas regras do APK de teste"):
        via.confere(
            "leanback" not in manifesto.lower() and 'android:allowBackup="false"' in manifesto, "sem TV e sem backup"
        )


def main():
    return _suitec.main(globals())


if __name__ == "__main__":
    sys.exit(main())
