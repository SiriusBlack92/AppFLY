# ============================================================
# tools/build_env.py — Ambiente isolado do build
# ------------------------------------------------------------
# Tudo o que o build usa e produz fica dentro de F:\SistemFly\.build.
#
# O flet_cli e o Flutter localizam SDK, JDK, Android SDK e a configuração
# GLOBAL do usuário ("%APPDATA%\.flutter_settings", que o flet regrava a
# cada build com flutter config) a partir da home do usuário. Por isso os
# processos do build recebem uma HOME PRIVADA (USERPROFILE/APPDATA): nada é
# lido nem gravado na home real do usuário, e as ferramentas dos outros
# projetos dele nunca são executadas nem alteradas.
# ============================================================
import os
from pathlib import Path

BUILD = Path(__file__).resolve().parents[3] / ".build"
HOME = BUILD / "home"  # "casa" privada dos processos do build
FLUTTER = "3.44.8"
JDK = "17.0.13+11"

# Onde as ferramentas já estão instaladas nesta máquina (só leitura). Para
# apontar para outro lugar, defina APPFLY_FLUTTER_SDK, APPFLY_ANDROID_SDK ou
# APPFLY_JDK antes de buildar; sem elas valem os caminhos de sempre.
FLUTTER_SDK = Path(os.environ.get("APPFLY_FLUTTER_SDK", "C:/src/flutter"))
ANDROID_SDK = Path(os.environ.get("APPFLY_ANDROID_SDK", Path.home() / "android-sdk"))
JDK_INSTALADO = Path(os.environ.get("APPFLY_JDK", Path.home() / "java" / JDK))

FERRAMENTAS = (
    # (nome, origem na máquina — só leitura —, destino dentro da home privada)
    ("Flutter SDK", FLUTTER_SDK / FLUTTER, Path("flutter") / FLUTTER),
    ("Android SDK", ANDROID_SDK, Path("android-sdk")),
    ("JDK 17", JDK_INSTALADO, Path("java") / JDK),
)

PASTAS = (
    HOME / "AppData" / "Roaming",
    HOME / "AppData" / "Local",
    HOME / ".android",
    HOME / ".flet",
    BUILD / "caches" / "gradle",
    BUILD / "caches" / "pub",
    BUILD / "tmp",
    BUILD / "logs",
)


def preparar_pastas():
    for pasta in PASTAS:
        pasta.mkdir(parents=True, exist_ok=True)


def ferramentas_prontas() -> bool:
    return (
        (HOME / "flutter" / FLUTTER / "bin" / "flutter.bat").exists()
        and (HOME / "android-sdk" / "platform-tools").exists()
        and (HOME / "java" / JDK / "bin" / "javac.exe").exists()
    )


def ambiente(extras=None) -> dict:
    """Ambiente dos processos do build: home, ferramentas e caches privados."""
    preparar_pastas()
    sdk = HOME / "flutter" / FLUTTER
    jdk = HOME / "java" / JDK
    android = HOME / "android-sdk"
    env = {
        **os.environ,
        "PYTHONIOENCODING": "utf-8",
        # Home privada: é daqui que flet_cli e Flutter derivam os caminhos de
        # "~/flutter", "~/java", "~/android-sdk", "~/.flet" e da configuração.
        "USERPROFILE": str(HOME),
        "HOME": str(HOME),
        "HOMEDRIVE": HOME.drive,
        "HOMEPATH": str(HOME)[len(HOME.drive) :],
        "APPDATA": str(HOME / "AppData" / "Roaming"),
        "LOCALAPPDATA": str(HOME / "AppData" / "Local"),
        # Caches do projeto: nada vai para a home real nem para outros projetos.
        "GRADLE_USER_HOME": str(BUILD / "caches" / "gradle"),
        "PUB_CACHE": str(BUILD / "caches" / "pub"),
        "FLET_CACHE_DIR": str(HOME / ".flet" / "cache"),
        "ANDROID_USER_HOME": str(HOME / ".android"),
        "ANDROID_HOME": str(android),
        "ANDROID_SDK_ROOT": str(android),
        "JAVA_HOME": str(jdk),
        "TEMP": str(BUILD / "tmp"),
        "TMP": str(BUILD / "tmp"),
        "PATH": os.pathsep.join([str(sdk / "bin"), str(jdk / "bin"), os.environ["PATH"]]),
    }
    env.update(extras or {})
    return env
