# ============================================================
# tests/_pagina.py — ft.Page simulado para os testes de tela
# ------------------------------------------------------------
# O mínimo de ft.Page que as telas usam: nada sai do processo e o
# que seria entregue ao loop roda na hora.
# ============================================================
import asyncio
import inspect
from types import SimpleNamespace


class ViewFalsa:
    """A view raiz da página. É por ela que o botão Voltar do sistema
    conversa com o app: com can_pop=False o sistema pergunta antes de agir
    (on_confirm_pop) e espera o app responder (confirm_pop)."""

    def __init__(self):
        self.can_pop = True
        self.on_confirm_pop = None
        self.respostas = []       # o que o app respondeu, toque após toque

    async def confirm_pop(self, should_pop):
        self.respostas.append(should_pop)


class PaginaFalsa:
    def __init__(self, width=390, height=844):
        self.services = []
        self.width = width
        self.height = height
        self.platform = "windows"
        self.app_visible = True
        self.window = SimpleNamespace(width=0, height=0)
        self.overlay = []
        self.views = [ViewFalsa()]
        self.adicionados = []
        self.dialogos = []
        self.atualizacoes = 0
        self.theme = None
        self.theme_mode = None
        self.locale_configuration = None
        self.on_app_lifecycle_state_change = None
        self.on_disconnect = None
        self.on_close = None

    def add(self, *controls):
        self.adicionados.extend(controls)

    def update(self, *args, **kwargs):
        self.atualizacoes += 1
        return None

    def open(self, dlg):
        self.dialogos.append(dlg)

    def close(self, dlg=None):
        if dlg in self.dialogos:
            self.dialogos.remove(dlg)
        return None

    def run_task(self, handler, *args, **kwargs):
        """Como o ft.Page.run_task do Flet 0.86: exige FUNÇÃO corrotina
        (passar a corrotina já criada é erro no aparelho) e pode ser
        chamado de qualquer thread."""
        if not inspect.iscoroutinefunction(handler):
            raise TypeError("handler must be a coroutine function")
        loop = getattr(self, "_appfly_ui_loop", None)
        try:
            atual = asyncio.get_running_loop()
        except RuntimeError:
            atual = None
        if loop is None or atual is loop:
            return asyncio.ensure_future(handler(*args, **kwargs))
        return asyncio.run_coroutine_threadsafe(handler(*args, **kwargs), loop)
