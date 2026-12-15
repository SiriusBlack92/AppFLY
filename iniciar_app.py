# ------------------------------------------------------------
# iniciar_app.py — abre o AppFLY neste computador (uso local)
# ------------------------------------------------------------
# Sobe o servidor se ele ainda não estiver rodando (numa janela própria;
# são os dados do plantel que ficam guardados lá) e abre o app no navegador.
#
# Uso: dois cliques em iniciar_app.bat
#      (ou: .venv\Scripts\python.exe iniciar_app.py)
# ------------------------------------------------------------
import os
import socket
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
SERVIDOR = (
    AQUI.parent / "PlataformaFLY" / "backend"
    if (AQUI.parent / "PlataformaFLY" / "backend").exists()
    else AQUI.parent / "ServerAPPFLY"
)
ENDERECO = ("127.0.0.1", 8000)
LOG = AQUI.parent / ".build" / "logs" / "app.log"


def servidor_no_ar() -> bool:
    try:
        with socket.create_connection(ENDERECO, timeout=1):
            return True
    except OSError:
        return False


def subir_servidor_em_outra_janela():
    """O servidor precisa ficar rodando enquanto o app está aberto: por isso
    ele ganha uma janela própria, com o endereço na rede e os códigos."""
    subprocess.Popen(["cmd", "/c", "start", "Servidor do AppFLY", "iniciar_servidor.bat"], cwd=SERVIDOR)


def garantir_servidor(subir=subir_servidor_em_outra_janela) -> bool:
    """Sobe o servidor e espera ele atender (se ele já estiver no ar, não
    sobe outro)."""
    if servidor_no_ar():
        return True
    if not (SERVIDOR / "iniciar_servidor.bat").exists():
        print(f"Servidor não encontrado em {SERVIDOR}")
        return False
    print("Subindo o servidor (numa janela própria)…")
    subir()
    for _ in range(60):
        time.sleep(1)
        if servidor_no_ar():
            return True
    print("O servidor não atendeu em 60 s. Veja a janela do servidor.")
    return False


def rodar_app(python: Path) -> int:
    """Abre o app: o que ele escreve aparece nesta janela e fica também em
    .build/logs/app.log, para dar uma olhada depois se algo der errado."""
    LOG.parent.mkdir(parents=True, exist_ok=True)
    if LOG.exists() and LOG.stat().st_size > 2_000_000:
        LOG.replace(LOG.with_name("app.log.antigo"))
    processo = subprocess.Popen(
        [str(python), "-u", "main.py"],
        cwd=AQUI / "app",
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
        env={**os.environ, "PYTHONIOENCODING": "utf-8"},
    )
    with LOG.open("a", encoding="utf-8") as arquivo:
        arquivo.write(f"\n=== app aberto em {datetime.now():%d/%m/%Y %H:%M:%S} ===\n")
        try:
            for linha in processo.stdout:
                print(linha, end="", flush=True)
                arquivo.write(linha)
                arquivo.flush()  # dá para acompanhar o log com o app ainda aberto
        except KeyboardInterrupt:
            pass  # o Ctrl+C chega também ao app, que se encerra sozinho
        return processo.wait()


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    python = AQUI / ".venv" / "Scripts" / "python.exe"
    if not python.exists():
        print("Ambiente do app não encontrado (.venv). Veja o README.")
        return 1
    if not garantir_servidor():
        return 1
    print("Abrindo o app no navegador (feche esta janela para encerrar)…")
    return rodar_app(python)


if __name__ == "__main__":
    sys.exit(main())
