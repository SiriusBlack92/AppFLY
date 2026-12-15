# ============================================================
# components/flet_compat.py — shims de compat com Flet 0.86
# ------------------------------------------------------------
# Na linha nova do Flet (0.86):
#  - diálogos: page.open/close → show_dialog/pop_dialog
#  - helpers geométricos: funções de módulo (ft.padding.symmetric)
#    viraram classmethods (ft.Padding.symmetric)
#  - constantes de alinhamento em MAIÚSCULAS (ft.Alignment.CENTER)
# Importar este módulo INSTALA os aliases acima e deixa o app usar a
# forma compacta (ft.padding.all(14), ft.alignment.center, ...).
# Usado por: main.py, tests/ e tools/checa_flet_api.py.
# ============================================================
import types as _types

import flet as ft

if not hasattr(ft.Page, "open"):
    ft.Page.open = ft.Page.show_dialog

if not hasattr(ft.Page, "close"):

    def _close_dialog_compat(self, dlg=None):
        self.pop_dialog()

    ft.Page.close = _close_dialog_compat

ft.padding = _types.SimpleNamespace(
    symmetric=ft.Padding.symmetric, all=ft.Padding.all, only=ft.Padding.only, zero=ft.Padding.zero
)
ft.margin = _types.SimpleNamespace(symmetric=ft.Margin.symmetric, all=ft.Margin.all, only=ft.Margin.only)
ft.border = _types.SimpleNamespace(all=ft.Border.all, symmetric=ft.Border.symmetric, only=ft.Border.only)
ft.border_radius = _types.SimpleNamespace(
    all=ft.BorderRadius.all, horizontal=ft.BorderRadius.horizontal, vertical=ft.BorderRadius.vertical
)
ft.alignment = _types.SimpleNamespace(
    center=ft.Alignment.CENTER,
    top_left=ft.Alignment.TOP_LEFT,
    top_center=ft.Alignment.TOP_CENTER,
    top_right=ft.Alignment.TOP_RIGHT,
    center_left=ft.Alignment.CENTER_LEFT,
    center_right=ft.Alignment.CENTER_RIGHT,
    bottom_left=ft.Alignment.BOTTOM_LEFT,
    bottom_center=ft.Alignment.BOTTOM_CENTER,
    bottom_right=ft.Alignment.BOTTOM_RIGHT,
)
