# ============================================================
# tools/setup_build.py — Ferramentas PRIVATIVAS do build do AppFLY
# ------------------------------------------------------------
# Copia para F:\SistemFly\.build\home as ferramentas que o build precisa,
# sem alterar os originais da máquina. O build usa SÓ as cópias (ver
# tools/build_env.py): Flutter, Android SDK e JDK dos outros apps do
# usuário nunca são executados nem alterados.
#
# Uso: python tools/setup_build.py
#   Cópias já existentes são reaproveitadas; é seguro rodar de novo.
# ============================================================
import subprocess
import sys
from pathlib import Path

from build_env import BUILD, FLUTTER, FERRAMENTAS, HOME, ambiente, ferramentas_prontas

CACHE_FLET_ORIGEM = Path.home() / ".flet" / "cache"


def copiar(nome: str, origem: Path, destino: Path, rotulo: str):
    destino.parent.mkdir(parents=True, exist_ok=True)
    if destino.exists():
        print(f"[OK] {nome}: cópia já existe em {destino}", flush=True)
        return
    if not origem.exists():
        raise RuntimeError(f"{nome} não encontrado em {origem}")
    # robocopy: multithread e caminhos longos; códigos de saída < 8 são sucesso.
    log = BUILD / "logs" / f"robocopy-{rotulo}.log"
    log.parent.mkdir(parents=True, exist_ok=True)
    print(f"[..] Copiando {nome} de {origem}", flush=True)
    resultado = subprocess.run(
        ["robocopy", str(origem), str(destino), "/E", "/MT:16", "/R:1", "/W:1",
         "/NFL", "/NDL", "/NP", f"/LOG:{log}"])
    if resultado.returncode >= 8:
        raise RuntimeError(f"Cópia do {nome} falhou (robocopy {resultado.returncode}); "
                           f"consulte {log}")
    print(f"[OK] {nome} copiado", flush=True)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    for nome, origem, relativo in FERRAMENTAS:
        copiar(nome, origem, HOME / relativo, relativo.name)
    # Cache do Flet (template do build e interpretador Python p/ Android): copia
    # o já baixado na máquina para não depender da home real durante o build.
    if CACHE_FLET_ORIGEM.exists():
        copiar("Cache do Flet", CACHE_FLET_ORIGEM, HOME / ".flet" / "cache", "flet-cache")
    if not ferramentas_prontas():
        raise RuntimeError("Ferramentas incompletas após a cópia")
    # Primeira execução na cópia, já com a home privada: grava a configuração
    # — dentro de .build, nunca na home real — e valida a versão.
    flutter = HOME / "flutter" / FLUTTER / "bin" / "flutter.bat"
    subprocess.run([str(flutter), "config", "--no-version-check", "--suppress-analytics",
                    "--no-analytics"], env=ambiente(), capture_output=True, shell=True)
    versao = subprocess.run([str(flutter), "--version", "--no-version-check",
                             "--suppress-analytics"],
                            env=ambiente(), capture_output=True, text=True,
                            encoding="utf-8", errors="replace", shell=True)
    print((versao.stdout or versao.stderr).strip(), flush=True)


if __name__ == "__main__":
    main()
