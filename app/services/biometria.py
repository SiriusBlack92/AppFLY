# ============================================================
# services/biometria.py — Entrar com digital (biometria)
# ============================================================
# Usa a extensão própria appfly-local-auth (plugin Flutter local_auth).
# Fluxo: conta salva no aparelho + digital validada → login direto.
# Ativo apenas no Android, com biometria cadastrada no aparelho.
import os
import threading

from services.i18n import t

_estado = {"page": None, "svc": None, "disponivel": False, "checado": False}


def _ativo() -> bool:
    return os.environ.get("ANDROID_ROOT") is not None


def iniciar(page):
    """Registra o serviço biométrico e verifica a disponibilidade."""
    if not _ativo():
        return
    try:
        from appfly_local_auth import AppflyLocalAuth

        svc = AppflyLocalAuth()
        page.services.append(svc)

        async def _checar():
            try:
                ok = await svc.available()
            except Exception:
                ok = False  # sem serviço no aparelho: a digital só não é oferecida
            _estado["disponivel"] = bool(ok)
            _estado["checado"] = True
            print(f"[BIO] biometria disponível: {ok}", flush=True)

        page.run_task(_checar)
        _estado["page"] = page
        _estado["svc"] = svc
    except Exception as err:
        print(f"[BIO] falha ao iniciar: {err}", flush=True)


def disponivel() -> bool:
    return bool(_estado.get("svc")) and _estado.get("disponivel")


def autenticar(page, on_ok, on_falha=None):
    """Abre o leitor de digital; chama on_ok() se validada."""
    svc = _estado.get("svc")
    if not svc:
        if on_falha:
            on_falha(t("Biometria indisponível neste aparelho."))
        return

    def _run():
        async def _job():
            try:
                ok = await svc.authenticate(t("Entrar no AppFLY"))
            except Exception as err:
                print(f"[BIO] autenticação falhou: {err}", flush=True)
                ok = False
            if ok:
                try:
                    on_ok()
                except Exception as err:
                    print(f"[BIO] callback: {err}", flush=True)
            elif on_falha:
                try:
                    on_falha(t("Digital não reconhecida."))
                except Exception as err:
                    # O aviso de falha não chegou à tela: o criador ficaria
                    # sem explicação. Fica registrado e o app segue fechado.
                    from services import diagnostico

                    diagnostico.erro(err, "avisar que a digital falhou")

        page.run_task(_job)

    threading.Thread(target=_run, daemon=True).start()
