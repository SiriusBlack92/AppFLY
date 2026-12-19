# ============================================================
# components/pill_filter.py — Filtros em pílula (padrão Spectrum)
# ------------------------------------------------------------
# Pílula ativa: preenchida de preto com sombra; inativa: branca com
# borda. A linha rola na horizontal (cabe mais filtros que a largura
# do celular).
# ============================================================
import flet as ft
from config import COLOR_PRETO, COLOR_TEXT_SOFT, COLOR_WHITE


def filtros_pill(itens, ativo: str, ao_escolher):
    """`itens`: [(chave, rótulo)]. Devolve (controle, selecionar).

    selecionar(chave) só repinta (não chama ao_escolher); o toque do
    usuário repinta e chama ao_escolher(chave).
    """
    estado = {"ativo": ativo}
    pils = {}

    def _estilo(btn, chave):
        ligada = chave == estado["ativo"]
        btn.bgcolor = COLOR_PRETO if ligada else COLOR_WHITE
        btn.border = ft.border.all(1.2, COLOR_PRETO) if ligada else ft.border.all(1, "#E4E4E7")
        btn.content.color = COLOR_WHITE if ligada else COLOR_TEXT_SOFT
        btn.shadow = ft.BoxShadow(blur_radius=10, color="#3109090B") if ligada else None

    def selecionar(chave):
        estado["ativo"] = chave
        for pilha, chave_pilha in pils.items():
            _estilo(pilha, chave_pilha)

    def _toque(chave):
        def _run(e):
            selecionar(chave)
            for pilha in pils.values():
                try:
                    pilha.update()
                except Exception:
                    pass  # pílula fora da página (recém-montada): entra já estilizada
            ao_escolher(chave)

        return _run

    for chave, rotulo in itens:
        pilula = ft.Container(
            content=ft.Text(rotulo, size=11, weight=ft.FontWeight.W_700),
            padding=ft.padding.symmetric(horizontal=12, vertical=8),
            border_radius=ft.border_radius.all(20),
            ink=True,
            on_click=_toque(chave),
        )
        _estilo(pilula, chave)
        pils[pilula] = chave

    controle = ft.Row(list(pils.keys()), spacing=8, scroll=ft.ScrollMode.AUTO)
    return controle, selecionar
