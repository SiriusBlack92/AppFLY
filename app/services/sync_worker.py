# ============================================================
# services/sync_worker.py — Sincronização em segundo plano
# ============================================================
# Uma thread só para sincronizar (nunca duas ao mesmo tempo, para os
# lotes não se atropelarem). Comportamento:
#   • pedidos que chegam juntos viram UMA execução (espera curta);
#   • depois de falhar por falta de rede, volta a tentar sozinho, com
#     espera crescente;
#   • com o app em uso e online, confere o servidor de tempos em tempos,
#     para pegar o que foi alterado em outro aparelho.
import threading
import time


class SyncWorker:
    ESPERA_DEBOUNCE = 1.2  # junta alterações digitadas em sequência
    INTERVALO_ATIVO = 120.0  # segundos entre conferências com o app aberto
    ESPERA_REDE_INICIAL = 10.0  # primeira espera depois de ficar sem rede
    ESPERA_REDE_MAXIMA = 300.0

    def __init__(self, acao, ao_terminar=None, em_uso=None):
        """acao() roda a sincronização e devolve um Resultado (ou levanta
        APIError de sessão). ao_terminar(resultado_ou_excecao, manual) é
        chamado na MESMA thread. em_uso() diz se o app está na tela (para
        as conferências periódicas)."""
        self._acao = acao
        self._ao_terminar = ao_terminar
        self._em_uso = em_uso
        self._lock = threading.Lock()
        self._pedido = threading.Event()
        self._parar = threading.Event()
        self._atraso = 0.0
        self._manual = False
        self._thread = None
        self._espera_rede = self.ESPERA_REDE_INICIAL

    @property
    def ativo(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def iniciar(self):
        with self._lock:
            if self.ativo:
                return
            self._parar.clear()
            self._thread = threading.Thread(target=self._rodar, name="appfly-sync", daemon=True)
            self._thread.start()

    def parar(self):
        """Encerra a thread; uma execução em curso termina sozinha (ela
        percebe a troca de conta e não grava nada na conta nova)."""
        self._parar.set()
        self._pedido.set()

    def pedir(self, atraso: float = ESPERA_DEBOUNCE, manual: bool = False) -> bool:
        """Agenda uma execução. manual=True é pedido do criador (botão
        "Sincronizar agora"): sem espera e com resultado na tela."""
        with self._lock:
            if not self.ativo:
                return False
            if manual:
                self._manual = True
                self._atraso = 0.0
            elif not self._manual:
                self._atraso = min(self._atraso, atraso)
            self._pedido.set()
        return True

    def _rodar(self):
        em_espera_de_rede = None
        while not self._parar.is_set():
            # Até quando dormir: sem rede → próxima tentativa; app em uso →
            # próxima conferência; senão → até alguém pedir.
            limite = em_espera_de_rede
            if limite is None and self._em_uso and self._em_uso():
                limite = time.monotonic() + self.INTERVALO_ATIVO
            acordou = self._pedido.wait(timeout=None if limite is None else max(0.0, limite - time.monotonic()))
            if self._parar.is_set():
                break
            manual = False
            if acordou:
                with self._lock:
                    atraso, manual = self._atraso, self._manual
                    self._pedido.clear()
                    self._atraso, self._manual = 0.0, False
                if atraso and self._parar.wait(atraso):
                    break
            if self._parar.is_set():
                break
            em_espera_de_rede = self._executar(manual)

    def _executar(self, manual: bool):
        """Roda uma vez e devolve quando tentar de novo se faltar rede."""
        try:
            resultado = self._acao()
            sem_rede = bool(getattr(resultado, "sem_rede", False))
        except Exception as err:
            # Sessão encerrada (401) ou erro interno: o ao_terminar trata.
            resultado, sem_rede = err, False
        if sem_rede:
            espera = self._espera_rede
            self._espera_rede = min(self._espera_rede * 2, self.ESPERA_REDE_MAXIMA)
        else:
            self._espera_rede = self.ESPERA_REDE_INICIAL
            espera = None
        if self._ao_terminar and (manual or not sem_rede):
            try:
                self._ao_terminar(resultado, manual)
            except Exception as err:
                # O resultado sincronizado não chegou à tela: o suporte
                # precisa saber (a thread do worker segue viva).
                from services import diagnostico

                diagnostico.erro(err, "mostrar o resultado da sincronização")
                print(f"[SYNC] ao_terminar: {type(err).__name__}: {err}", flush=True)
        return None if espera is None else time.monotonic() + espera
