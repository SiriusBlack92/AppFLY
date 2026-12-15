r"""tools/testar_vias.py — confere o mapa de vias de ponta a ponta.

Uso (na raiz do AppFLY):
  python app/tools/testar_vias.py             roda os testes e mostra o relatório via a via
  python app/tools/testar_vias.py --mapa      gera docs/VIAS-PONTA-A-PONTA.md
  python app/tools/testar_vias.py --servidor  inclui a suíte e o roteiro do servidor Django (X02)
  python app/tools/testar_vias.py --build     inclui o build de validação do APK (X01, demora)

O relatório responde, para cada via do mapa (tools/vias.py):
    PASSOU     todos os testes ligados à via passaram
    FALHOU     caiu: mostra o teste, a etapa, o esperado e o obtido
    SEM TESTE  a via existe no app mas nenhum teste está ligado a ela
    PULADO     o teste existe mas não rodou nesta máquina (falta o servidor)
    A CONSTRUIR  função ainda não foi feita
    SOB DEMANDA  roda só com --servidor / --build
    FORA DO MAPA  teste que caiu sem via ligada, ou arquivo que caiu fora de um bloco
Via pronta sem teste conta como falha do mapa: nada fica descoberto em silêncio.
"""

import argparse
import ast
import os
import re
import subprocess
import sys
import time
from pathlib import Path

APP = Path(__file__).resolve().parent.parent
ROOT = APP.parent  # AppFLY/
sys.path.insert(0, str(APP))
from tools.vias import A_CONSTRUIR, AREAS, VIAS  # noqa: E402

TESTES = APP / "tests"
MANUAIS = {"test_ui_live.py"}  # abrem o app para conferência visual
SOB_DEMANDA = {"X01": "--build", "X02": "--servidor"}
_LINHA_OK = re.compile(r"^\s+ok\s+(\S+)", re.M)
_LINHA_FALHOU = re.compile(r"^\s+FALHOU\s+(\S+)", re.M)
ROTULOS = ("PASSOU", "FALHOU", "SEM TESTE", "PULADO", "A CONSTRUIR", "SOB DEMANDA")


def _tamanho(titulo: str) -> int:
    return sum(2 if ord(letra) > 0x2000 else 1 for letra in titulo)


def _ajustar(texto: str, largura: int) -> str:
    texto = str(texto)
    corte = max(0, largura - 1)
    if _tamanho(texto) > largura:
        while _tamanho(texto) > corte and texto:
            texto = texto[:-1]
        texto += "…"
    return texto + " " * (largura - _tamanho(texto))


# ------------------------------------------------------------
# Cobertura declarada em cada arquivo de teste
# ------------------------------------------------------------


def ler_cobertura() -> dict:
    """{via: [(arquivo, função)]}, lido do dicionário COBERTURA de cada
    teste (sem importar o arquivo: só o texto)."""
    por_via = {}
    for caminho in sorted(TESTES.glob("test_*.py")):
        if caminho.name in MANUAIS:
            continue
        try:
            arvore = ast.parse(caminho.read_text(encoding="utf-8"))
        except SyntaxError as err:
            raise SystemExit(f"{caminho.name} não compila: {err}") from None
        declarado = None
        for noh in arvore.body:
            if isinstance(noh, ast.Assign) and any(
                isinstance(alvo, ast.Name) and alvo.id == "COBERTURA" for alvo in noh.targets
            ):
                declarado = ast.literal_eval(noh.value)
        if not declarado:
            continue
        for funcao, vias in declarado.items():
            for codigo in vias:
                if codigo not in VIAS:
                    raise SystemExit(f"{caminho.name}: via {codigo} não existe em tools/vias.py")
                por_via.setdefault(codigo, []).append((caminho.name, funcao))
    return por_via


# ------------------------------------------------------------
# Execução dos testes
# ------------------------------------------------------------


def rodar_arquivo(caminho: Path, timeout: int) -> dict:
    """Roda um arquivo de teste e lê o resultado de cada bloco."""
    env = {
        **os.environ,
        "PYTHONIOENCODING": "utf-8",
        "TEMP": os.environ.get("TEMP", ""),
        "TMP": os.environ.get("TMP", ""),
    }
    inicio = time.monotonic()
    try:
        processo = subprocess.run(
            [sys.executable, str(caminho)],
            cwd=APP,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
        )
        saida, codigo = processo.stdout + processo.stderr, processo.returncode
    except subprocess.TimeoutExpired:
        return {"ok": set(), "falhou": {}, "arquivo_falhou": f"excedeu {timeout}s", "pulado": False}
    ok = set(_LINHA_OK.findall(saida))
    falhou = {}
    blocos = re.split(r"(?m)^(?=\s+FALHOU\s+)", saida)
    for parte in blocos[1:]:
        nome = _LINHA_FALHOU.match(parte)
        if not nome:
            continue
        # As linhas da queda vão até o bloco seguinte.
        linhas = []
        for linha in parte.splitlines()[1:]:
            if not linha.strip() or _LINHA_OK.match(linha) or linha.startswith(("RESULTADO", "PULADO")):
                break
            linhas.append(linha.strip())
        falhou[nome.group(1)] = " | ".join(linhas)[:600]
    pulou = bool(re.search(r"(?m)^PULADO", saida))
    arquivo_falhou = ""
    if codigo and not falhou:
        # Caiu fora de um bloco (na preparação, por exemplo).
        cauda = [linha for linha in saida.splitlines() if linha.strip()][-4:]
        arquivo_falhou = " · ".join(cauda)[:600] or f"código de saída {codigo}"
    return {
        "ok": ok,
        "falhou": falhou,
        "arquivo_falhou": arquivo_falhou,
        "pulado": pulou,
        "saida": saida,
        "codigo": codigo,
        "segundos": time.monotonic() - inicio,
    }


def rodar_servidor() -> tuple:
    """X02: suíte do Django + roteiro HTTP contra o servidor de pé."""
    servidor = (
        ROOT.parent / "PlataformaFLY" / "backend"
        if (ROOT.parent / "PlataformaFLY" / "backend").exists()
        else ROOT.parent / "ServerAPPFLY"
    )
    python = servidor / ".venv" / "Scripts" / "python.exe"
    if not python.exists():
        python = servidor / ".venv" / "bin" / "python"
    if not python.exists():
        return False, "ambiente do servidor não encontrado (.venv)"
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    testes = subprocess.run(
        [str(python), "manage.py", "test"],
        cwd=servidor,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=900,
    )
    # O Django escreve o resultado da suíte na saída de erro, não na padrão.
    saida = [linha.strip() for linha in (testes.stdout + testes.stderr).splitlines() if linha.strip()]
    if testes.returncode:
        return False, "manage.py test falhou: " + " ".join(saida[-3:])[:500]
    rodou = next((linha for linha in saida if linha.startswith("Ran ")), "suíte do servidor")
    # Roteiro por HTTP: servidor em banco temporário e porta livre.
    import socket
    import tempfile

    with socket.socket() as soquete:
        soquete.bind(("127.0.0.1", 0))
        porta = soquete.getsockname()[1]
    pasta = Path(tempfile.mkdtemp(prefix="appfly-roteiro-"))
    env.update(
        DJANGO_ENV="development",
        SECRET_KEY="roteiro-do-testar-vias",
        DATABASE_URL="sqlite:///" + (pasta / "db.sqlite3").as_posix(),
        PYTHONUNBUFFERED="1",
    )
    subprocess.run(
        [str(python), "manage.py", "migrate", "--noinput"], cwd=servidor, env=env, capture_output=True, timeout=180
    )
    log = (pasta / "servidor.log").open("w", encoding="utf-8")
    processo = subprocess.Popen(
        [str(python), "manage.py", "runserver", f"127.0.0.1:{porta}", "--noreload"],
        cwd=servidor,
        env=env,
        stdout=log,
        stderr=subprocess.STDOUT,
    )
    try:
        import urllib.request

        for _ in range(80):
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{porta}/api/v1/health/", timeout=2) as r:
                    if r.status == 200:
                        break
            except Exception:
                time.sleep(0.25)
        else:
            return False, "servidor de teste não respondeu"
        env.update(SMOKE_BASE_URL=f"http://127.0.0.1:{porta}", SMOKE_MAIL_LOG=str(pasta / "servidor.log"))
        roteiro = subprocess.run(
            [str(python), "smoke_test.py"],
            cwd=servidor,
            env=env,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=240,
        )
    finally:
        if os.name == "nt":
            subprocess.run(["taskkill", "/PID", str(processo.pid), "/T", "/F"], capture_output=True)
        else:
            processo.terminate()
        try:
            processo.wait(15)
        except Exception:
            processo.kill()
        log.close()
    if roteiro.returncode:
        falhas = [linha for linha in roteiro.stdout.splitlines() if "FALHOU" in linha]
        return False, "roteiro HTTP: " + " ".join(falhas[:3])[:500] or "roteiro HTTP falhou"
    return True, f"{rodou} · {saida[-1] if saida else 'OK'} · roteiro HTTP completo"


def rodar_build() -> tuple:
    """X01: build de validação do APK (--dev). Com APPFLY_SERVIDOR definido
    na chamada (ex.: 192.168.15.8), o APK já sai apontando para o servidor
    desta máquina na rede local."""
    inicio = time.monotonic()
    servidor = os.environ.get("APPFLY_SERVIDOR", "").strip()
    comando = [sys.executable, str(APP / "tools" / "build_release.py"), "--dev"]
    if servidor:
        comando += ["--servidor", servidor]
    try:
        processo = subprocess.run(
            comando, cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=3600
        )
    except subprocess.TimeoutExpired:
        return False, "build excedeu 1 hora"
    if processo.returncode:
        cauda = [linha for linha in (processo.stdout + processo.stderr).splitlines() if linha.strip()]
        return False, " · ".join(cauda[-3:])[:500]
    onde = f", servidor {servidor}" if servidor else ""
    return True, f"APK de validação gerado em {int(time.monotonic() - inicio)}s{onde}"


# ------------------------------------------------------------
# Relatório e documento
# ------------------------------------------------------------


def _falhas_dos_testes(ligacoes, resultados: dict) -> list:
    """As quedas entre os testes ligados à via."""
    return [
        f"{arquivo}::{funcao} → {resultados[arquivo]['falhou'][funcao]}"
        for arquivo, funcao in ligacoes
        if arquivo in resultados and funcao in resultados[arquivo]["falhou"]
    ]


def situacao_de(via, cobertura: dict, resultados: dict) -> tuple:
    """(rótulo, detalhe) de uma via."""
    if via.situacao == A_CONSTRUIR:
        return "A CONSTRUIR", ""
    ligacoes = cobertura.get(via.codigo, [])
    if via.codigo in SOB_DEMANDA:
        # O passo sob demanda roda só quando pedido, mas um teste comum ligado
        # à via roda sempre: se ele caiu, a via caiu.
        falhas = _falhas_dos_testes(ligacoes, resultados)
        if falhas:
            return "FALHOU", " ‖ ".join(falhas)
        return "SOB DEMANDA", f"roda com {SOB_DEMANDA[via.codigo]}"
    if not ligacoes:
        return "SEM TESTE", ""
    falhas = _falhas_dos_testes(ligacoes, resultados)
    pulados, ausentes = [], []
    for arquivo, funcao in ligacoes:
        resultado = resultados.get(arquivo)
        if resultado is None:
            ausentes.append(f"{arquivo} não rodou")
        elif funcao in resultado["falhou"]:
            continue
        elif funcao not in resultado["ok"]:
            (pulados if resultado.get("pulado") else ausentes).append(f"{arquivo}::{funcao}")
    if falhas:
        return "FALHOU", " ‖ ".join(falhas)
    if ausentes:
        return "FALHOU", "teste ligado à via não rodou: " + ", ".join(ausentes)
    if pulados and len(pulados) == len(ligacoes):
        return "PULADO", ", ".join(pulados)
    return "PASSOU", ""


def quedas_fora_do_mapa(cobertura: dict, resultados: dict) -> list:
    """Quedas que linha nenhuma do mapa mostra: teste que caiu sem estar ligado
    a via nenhuma, ou arquivo de teste que caiu fora de um bloco (na
    preparação, por exemplo)."""
    ligados = {(arquivo, funcao) for ligacoes in cobertura.values() for arquivo, funcao in ligacoes}
    fora = []
    for arquivo, resultado in resultados.items():
        if resultado.get("arquivo_falhou"):
            fora.append(f"{arquivo} caiu fora de um bloco: {resultado['arquivo_falhou']}")
        fora += [
            f"{arquivo}::{funcao} (teste sem via no mapa) → {detalhe}"
            for funcao, detalhe in resultado["falhou"].items()
            if (arquivo, funcao) not in ligados
        ]
    return fora


def imprimir_relatorio(cobertura: dict, resultados: dict, sob_demanda: dict) -> bool:
    mapa_de_situacao = {}
    print()
    print("=" * 78)
    print("MAPA DE VIAS DE PONTA A PONTA — AppFLY")
    print("=" * 78)
    totais = {rotulo: 0 for rotulo in ROTULOS}
    for letra, area, descricao in AREAS:
        print(f"\n{letra} · {area.upper()} — {descricao}")
        print("-" * 78)
        for via in [v for v in VIAS.values() if v.area == letra]:
            rotulo, detalhe = situacao_de(via, cobertura, resultados)
            if rotulo == "SOB DEMANDA" and via.codigo in sob_demanda:
                passou, motivo = sob_demanda[via.codigo]
                rotulo, detalhe = ("PASSOU" if passou else "FALHOU"), motivo
            totais[rotulo] += 1
            mapa_de_situacao[via.codigo] = rotulo
            print(f" {via.codigo}  [{rotulo:^12}] {_ajustar(via.nome, 44)} {via.situacao}")
            if detalhe:
                for linha in detalhe.split(" ‖ "):
                    print(f"          ↳ {linha}")
    problemas = totais["FALHOU"] + totais["SEM TESTE"]
    fora = quedas_fora_do_mapa(cobertura, resultados)
    if fora:
        print(f"\nQUEDAS FORA DO MAPA ({len(fora)}) — nenhuma linha acima as mostrava:")
        for linha in fora:
            print(f"  ✗ {linha}")
        problemas += len(fora)
    print("\n" + "=" * 78)
    resumo = " · ".join(f"{rotulo}: {totais[rotulo]}" for rotulo in ROTULOS if totais[rotulo])
    if fora:
        resumo += f" · FORA DO MAPA: {len(fora)}"
    print(f"RESUMO — {len(VIAS)} vias · {resumo}")
    if problemas:
        print(f"ATENÇÃO: {problemas} via(s) ou queda(s) precisam de atenção (FALHOU, SEM TESTE ou fora do mapa).")
    else:
        print("Tudo coberto: nenhuma via pronta falhou ou ficou sem teste.")
    return problemas == 0


def gerar_documento(caminho: Path, cobertura: dict) -> str:
    linhas = [
        "# AppFLY — vias de ponta a ponta",
        "",
        "Cada via é um caminho completo que o criador percorre no app, do primeiro toque ao "
        "resultado — incluindo os caminhos de erro. Este documento é gerado de "
        "`app/tools/vias.py` (`python app/tools/testar_vias.py --mapa`); não edite à mão.",
        "",
        "Para saber onde algo caiu: `python app/tools/testar_vias.py` mostra via a via o que "
        "passou e, quando cai, a etapa, o esperado e o obtido.",
        "",
    ]
    for letra, area, descricao in AREAS:
        vias = [v for v in VIAS.values() if v.area == letra]
        linhas += [f"## {letra} · {area}", "", descricao, ""]
        for via in vias:
            ligacoes = cobertura.get(via.codigo, [])
            testes = ", ".join(f"`{arquivo}::{funcao}`" for arquivo, funcao in ligacoes) or "_sem teste_"
            if via.situacao == A_CONSTRUIR:
                testes = "a construir — " + (testes if ligacoes else "sem teste")
            linhas.append(f"### {via.codigo} · {via.nome}")
            linhas.append("")
            linhas.append(f"**Resultado esperado:** {via.resultado}")
            linhas.append("")
            for numero, etapa in enumerate(via.etapas, 1):
                linhas.append(f"{numero}. {etapa}")
            linhas.append("")
            linhas.append(f"**Testes:** {testes}")
            linhas.append("")
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text("\n".join(linhas), encoding="utf-8")
    return str(caminho)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    cli = argparse.ArgumentParser(description="Confere o mapa de vias contra os testes.")
    cli.add_argument("--mapa", action="store_true", help="só gera o documento do mapa")
    cli.add_argument("--servidor", action="store_true", help="inclui a suíte do servidor (X02)")
    cli.add_argument("--build", action="store_true", help="inclui o build de validação (X01)")
    cli.add_argument("--limite", type=int, default=300, help="tempo máximo por arquivo (s)")
    args = cli.parse_args()

    cobertura = ler_cobertura()
    documento = gerar_documento(ROOT / "docs" / "VIAS-PONTA-A-PONTA.md", cobertura)
    if args.mapa:
        print(f"Mapa gerado: {documento} ({len(VIAS)} vias)")
        return 0

    print(f"Rodando os testes do app ({len(list(TESTES.glob('test_*.py')))} arquivos)…")
    resultados = {}
    for caminho in sorted(TESTES.glob("test_*.py")):
        if caminho.name in MANUAIS:
            continue
        print(f"  {caminho.name} …", flush=True)
        resultados[caminho.name] = rodar_arquivo(caminho, args.limite)

    sob_demanda = {}
    # Um passo sob demanda que caia não pode derrubar o relatório das vias.
    for codigo, pedido, rodar in (("X02", args.servidor, rodar_servidor), ("X01", args.build, rodar_build)):
        if not pedido:
            continue
        print(f"  {SOB_DEMANDA[codigo]} ({codigo}) …", flush=True)
        try:
            sob_demanda[codigo] = rodar()
        except Exception as err:
            sob_demanda[codigo] = False, f"a ferramenta caiu ao rodar: {type(err).__name__}: {err}"

    ok = imprimir_relatorio(cobertura, resultados, sob_demanda)
    saida = ROOT / ".test-output"
    saida.mkdir(exist_ok=True)
    relatorio = saida / "relatorio-vias.txt"
    # Guarda a saída completa de cada arquivo para consulta.
    with relatorio.open("w", encoding="utf-8") as arquivo:
        for nome, resultado in resultados.items():
            arquivo.write(f"==== {nome} (código {resultado.get('codigo', '?')}) ====\n")
            arquivo.write(resultado.get("saida", "") + "\n")
    print(f"\nSaída completa dos testes: {relatorio}")
    print(f"Mapa: {documento}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
