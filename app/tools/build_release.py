r"""Build local do AppFLY, com origem verificável.

Uso (na raiz do AppFLY):
  python app/tools/build_release.py --dev                       APK de validação (assinatura de depuração)
  python app/tools/build_release.py --dev --servidor 192.168.15.8  o mesmo, falando com o servidor
                                                                 desta máquina pela rede Wi-Fi
  python app/tools/build_release.py 1.0.0 apk                   APK release (exige keystore)
  python app/tools/build_release.py 1.0.0 aab                   AAB para a Play Store (keystore + release.json)

O APK de validação aponta, por padrão, para o servidor que roda neste
computador (127.0.0.1:8000) e aceita http:// — serve para instalar num
aparelho ligado por USB (adb reverse) ou para testar a ferramenta de build.
Para usar o app no celular pela rede Wi-Fi, passe --servidor com o endereço
desta máquina na rede; esse APK sai com outro nome (appfly-<versão>-dev-rede.apk),
para o build comum não escrever por cima dele.

Tudo o que o build usa e produz fica dentro de F:\SistemFly\.build: fontes
sincronizados em .build/appfly, home privada com as cópias de Flutter,
Android SDK e JDK em .build/home (tools/setup_build.py), caches em
.build/caches e temporários em .build/tmp. As ferramentas dos outros apps
do usuário nunca são executadas nem alteradas (tools/build_env.py).
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

from build_env import FLUTTER, ambiente, ferramentas_prontas
from sync_sources import sync

ROOT = Path(__file__).resolve().parents[2]  # AppFLY/
SISTEM = ROOT.parent  # F:\SistemFly
BUILD = SISTEM / ".build"
ALIAS = "appfly"
PROJETO = "plantel"
SERVIDOR_PADRAO = "http://127.0.0.1:8000"


def _trocar(texto: str, nome: str, valor: str) -> str:
    padrao = re.compile(rf'^{nome} = "[^"]*"$', re.M)
    if len(padrao.findall(texto)) != 1:
        raise RuntimeError(f"Não foi possível definir {nome} no config.py")
    return padrao.sub(lambda _: f'{nome} = "{valor}"', texto, count=1)


# O que o app procura no servidor: a API e as páginas que abre no navegador.
PAGINAS = (
    ("API_BASE_URL", "/api/v1"),
    ("PRIVACY_URL", "/privacidade"),
    ("ACCOUNT_DELETION_URL", "/excluir-conta"),
    ("TERMOS_URL", "/termos"),
    ("COOKIES_URL", "/cookies"),
)


def _endpoints_producao(area: Path):
    """Release da loja só sai com os endereços reais de produção."""
    arquivo = ROOT / "release.json"
    if not arquivo.is_file():
        raise RuntimeError("release.json ausente na raiz do AppFLY; informe os endereços de produção")
    urls = json.loads(arquivo.read_text(encoding="utf-8"))
    # Termos e Cookies ficam ao lado da Política de Privacidade: um release.json antigo, sem
    # os dois endereços, continua valendo.
    partes = urlsplit(str(urls.get("PRIVACY_URL", "")))
    for nome, caminho in PAGINAS[3:]:
        urls.setdefault(nome, f"{partes.scheme}://{partes.netloc}{caminho}")
    config = area / "config.py"
    texto = config.read_text(encoding="utf-8")
    for nome in [pagina[0] for pagina in PAGINAS]:
        valor = str(urls.get(nome, ""))
        if not valor.startswith("https://"):
            raise RuntimeError(f"{nome} em release.json precisa ser um endereço https://")
        texto = _trocar(texto, nome, valor)
    if "EM_PRODUCAO = False" not in texto:
        raise RuntimeError("Não foi possível marcar o build como produção")
    config.write_text(texto.replace("EM_PRODUCAO = False", "EM_PRODUCAO = True", 1), encoding="utf-8")


def _base_do_servidor(valor: str) -> str:
    """O endereço base do servidor de desenvolvimento, em qualquer destas
    formas: 192.168.15.8, 192.168.15.8:8000, http://192.168.15.8:8000."""
    base = valor.strip()
    if "://" not in base:
        base = "http://" + base
    esquema, _, resto = base.partition("://")
    partes = urlsplit(f"{esquema}://{resto.rstrip('/')}")
    if (
        esquema not in ("http", "https")
        or not re.fullmatch(r"[A-Za-z0-9.\-]+", partes.hostname or "")
        or partes.path
        or partes.query
        or partes.fragment
        or partes.port == 0
    ):
        raise ValueError("--servidor deve ser o endereço base do servidor, sem caminho (ex.: http://192.168.15.8:8000)")
    return f"{esquema}://{partes.netloc}" + ("" if partes.port else ":8000")


def _endpoints_desenvolvimento(area: Path, base: str):
    """Build de validação: o app fala com o servidor de desenvolvimento
    deste computador (127.0.0.1) ou da rede local."""
    config = area / "config.py"
    texto = config.read_text(encoding="utf-8")
    for nome, caminho in PAGINAS:
        texto = _trocar(texto, nome, base + caminho)
    config.write_text(texto, encoding="utf-8")


def _travar_versoes_dart(area: Path):
    """Resolvendo do zero, o pub escolhe pacotes Dart novos incompatíveis com o
    Flet 0.86.5 (jni_flutter 1.1.0 exige jni ^1.2.0, mas o template trava
    jni 1.0.0). Reaproveita o conjunto de versões já validado em build real
    desta mesma versão do Flet, guardado em tools/flutter_pubspec.lock."""
    projeto = area / "build" / "flutter"
    shutil.copy2(ROOT / "app" / "tools" / "flutter_pubspec.lock", projeto / "pubspec.lock")
    (projeto / ".dart_tool" / "package_config.json").unlink(missing_ok=True)


def build():
    sys.stdout.reconfigure(encoding="utf-8")
    cli = argparse.ArgumentParser(description="Build local do AppFLY.")
    cli.add_argument("version", nargs="?", help="precisa bater com APP_VERSION do config.py")
    cli.add_argument("kind", nargs="?", default="apk", choices=("apk", "aab"))
    cli.add_argument(
        "--dev", action="store_true", help="validação: assinatura de depuração e sem endpoints de produção"
    )
    cli.add_argument(
        "--servidor",
        default="",
        help="só com --dev: endereço do servidor de desenvolvimento na rede "
        "(ex.: 192.168.15.8:8000); sem ele, este computador (127.0.0.1:8000)",
    )
    args = cli.parse_args()

    dev = args.dev
    servidor = SERVIDOR_PADRAO
    if args.servidor:
        if not dev:
            raise ValueError("--servidor só vale para o build de validação (--dev); o de loja usa release.json")
        servidor = _base_do_servidor(args.servidor)

    source = ROOT / "app"
    versao_fonte = re.search(r'^APP_VERSION = "([^"]+)"$', (source / "config.py").read_text(encoding="utf-8"), re.M)
    version = versao_fonte[1] if versao_fonte else ""
    if (args.version or version) != version or not re.fullmatch(r"\d+\.\d+\.\d+", version):
        raise ValueError("Versão deve corresponder a config.py, no formato X.Y.Z")
    kind = args.kind
    if not ferramentas_prontas():
        raise RuntimeError("Ferramentas privadas do build ausentes; rode primeiro: python app/tools/setup_build.py")

    assinatura = {}
    if not dev:
        keys = SISTEM / "keystores"
        keyfile = keys / f"{ALIAS}-release.jks"
        passwordfile = keys / f"senha-{ALIAS}.txt"
        if not keyfile.is_file() or not passwordfile.is_file():
            raise RuntimeError(
                "Release exige keystore e senha em F:\\SistemFly\\keystores; assinatura debug não é permitida"
            )
        password = passwordfile.read_text().strip()
        if not password:
            raise RuntimeError("Senha de assinatura não configurada")
        assinatura = {
            "FLET_ANDROID_SIGNING_KEY_STORE": str(keyfile),
            "FLET_ANDROID_SIGNING_KEY_STORE_PASSWORD": password,
            "FLET_ANDROID_SIGNING_KEY_PASSWORD": password,
            "FLET_ANDROID_SIGNING_KEY_ALIAS": ALIAS,
        }

    area = Path(os.environ.get("APPFLY_BUILD_DIR", BUILD / "appfly")).resolve()
    metadata = sync(source, area)
    metadata["distribution"] = "dev" if dev else ("play_store" if kind == "aab" else "direct_apk")
    if kind == "aab" and not dev:
        _endpoints_producao(area)
    elif dev and servidor != SERVIDOR_PADRAO:
        _endpoints_desenvolvimento(area, servidor)
    metadata["servidor"] = servidor if dev else "produção (release.json)"

    env = ambiente(assinatura)
    logs = BUILD / "logs"
    senha = assinatura.get("FLET_ANDROID_SIGNING_KEY_STORE_PASSWORD", "")

    def run(comando, nome_log, permitir_falha=False):
        caminho = logs / nome_log
        with caminho.open("w", encoding="utf-8") as log:
            processo = subprocess.Popen(
                [str(a) for a in comando],
                cwd=area,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
            )
            for linha in processo.stdout:
                limpa = linha.replace(senha, "[redacted]") if senha else linha
                log.write(limpa)
                log.flush()
            resultado = processo.wait()
        if resultado and not permitir_falha:
            raise RuntimeError(f"Etapa falhou (código {resultado}); consulte {caminho}")
        return resultado

    major, minor, patch = map(int, version.split("."))
    numero = major * 10000 + minor * 100 + patch
    # Sem --yes de propósito: se faltar ferramenta, o build PARA em vez de
    # instalar algo fora da área privada.
    comando = [
        sys.executable,
        "-m",
        "flet_cli.cli",
        "build",
        kind,
        "--skip-flutter-doctor",
        "--python-version",
        "3.14",
        "--build-number",
        str(numero),
        "--build-version",
        version,
        # O fundo de cada splash é o da própria arte (assets/splash.png e
        # splash_dark.png): o sistema usa esta cor na moldura, ao redor dela.
        "--splash-color",
        "#FFFFFF",
        "--splash-dark-color",
        "#111112",
    ]
    print(f"Preparando {version} ({metadata['distribution']}); fontes {metadata['source_sha256'][:16]}", flush=True)
    # Primeira etapa gera o shell (pode falhar antes dos ajustes nativos e da
    # trava de versões). Os dois vêm ANTES da entrega final.
    run(comando, "01-generate.log", permitir_falha=True)
    _travar_versoes_dart(area)
    run(
        [sys.executable, area / "tools/patch_app.py", area / "build/flutter", *(["--dev"] if dev else [])],
        "02-patch.log",
    )
    run(comando, "03-release.log")
    artefato = area / "build/apk" / f"{PROJETO}.apk" if kind == "apk" else next((area / "build/aab").glob("*.aab"))

    # Confere que o shell final conserva as garantias obrigatórias.
    manifesto = (area / "build/flutter/android/app/src/main/AndroidManifest.xml").read_text()
    proibidas = ["android.permission.RECORD_AUDIO", "android.permission.CAMERA"]
    if kind == "aab":
        proibidas.append("android.permission.REQUEST_INSTALL_PACKAGES")
    if 'android:allowBackup="false"' not in manifesto:
        raise RuntimeError("Manifesto final perdeu a proteção contra backup")
    # Tanto o recurso leanback quanto a categoria LEANBACK_LAUNCHER.
    if "leanback" in manifesto.lower():
        raise RuntimeError("Manifesto final ainda declara Android TV (leanback)")
    # http:// simples é para o APK de validação (servidor de desenvolvimento);
    # o build de loja só fala https.
    http_simples = 'android:usesCleartextTraffic="true"' in manifesto
    if http_simples != dev:
        raise RuntimeError(
            "Manifesto final permite http:// simples"
            if http_simples
            else "O APK de validação não permite http:// simples"
        )
    vazadas = [p for p in proibidas if p in manifesto]
    if vazadas:
        raise RuntimeError(f"Manifesto final contém permissões não previstas: {vazadas}")

    if not dev:
        java = shutil.which("java", path=env["PATH"])
        keytool = shutil.which("keytool", path=env["PATH"])
        if not java or not keytool:
            raise RuntimeError("Java/keytool ausentes; entrega bloqueada")
        keyfile = assinatura["FLET_ANDROID_SIGNING_KEY_STORE"]
        confiado = subprocess.run(
            [
                keytool,
                "-J-Duser.language=en",
                "-list",
                "-v",
                "-keystore",
                keyfile,
                "-storepass:env",
                "FLET_ANDROID_SIGNING_KEY_STORE_PASSWORD",
                "-alias",
                ALIAS,
            ],
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        esperado = re.search(r"SHA256:\s*([0-9A-F:]+)", confiado.stdout, re.I)
        if not esperado:
            raise RuntimeError("Certificado release não pôde ser verificado")
        if kind == "apk":
            jars = sorted((Path(env["ANDROID_HOME"]) / "build-tools").glob("*/lib/apksigner.jar"))
            if not jars:
                raise RuntimeError("apksigner não encontrado; entrega bloqueada")
            assinado = subprocess.run(
                [java, "-jar", str(jars[-1]), "verify", "--print-certs", str(artefato)],
                env=env,
                capture_output=True,
                text=True,
                check=True,
            )
            assinante = re.search(r"certificate SHA-256 digest:\s*([0-9a-f]+)", assinado.stdout, re.I)
            if not assinante or esperado[1].replace(":", "").lower() != assinante[1].lower():
                raise RuntimeError("Assinatura diferente da chave release esperada")
            metadata["signer_sha256"] = assinante[1]
        else:
            certificado = subprocess.run(
                [keytool, "-J-Duser.language=en", "-printcert", "-jarfile", str(artefato)],
                env=env,
                capture_output=True,
                text=True,
                check=True,
            )
            real = re.search(r"SHA256:\s*([0-9A-F:]+)", certificado.stdout, re.I)
            if not real or real[1].lower() != esperado[1].lower():
                raise RuntimeError("AAB não foi assinado pela chave release esperada")
            metadata["signer_sha256"] = real[1].replace(":", "").lower()

    metadata.update(
        version=version,
        version_code=numero,
        python="3.14",
        flutter=FLUTTER,
        sha256=hashlib.sha256(artefato.read_bytes()).hexdigest(),
    )
    # O APK de teste feito para a rede tem nome próprio: um build --dev comum
    # (que aponta para este computador) não pode escrever por cima dele.
    rede = "-rede" if dev and servidor != SERVIDOR_PADRAO else ""
    saida = ROOT / (f"appfly-{version}-dev{rede}.{kind}" if dev else f"appfly-{version}.{kind}")
    shutil.copy2(artefato, saida)
    saida.with_suffix(saida.suffix + ".json").write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print(f"Build verificado: {saida}", flush=True)
    if dev:
        print(f"Build de validação: assinatura de depuração, não publicar. Servidor: {servidor}")


if __name__ == "__main__":
    build()
