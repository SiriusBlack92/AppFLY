# ============================================================
# components/loading.py — Componentes de carregamento
# ============================================================
import flet as ft
from config import COLOR_PRIMARY


def loading_overlay(message: str = "Carregando...") -> ft.Stack:
    """Overlay de carregamento que cobre a tela toda."""
    return ft.Stack(
        controls=[
            ft.Container(
                bgcolor="#80000000",
                expand=True,
            ),
            ft.Container(
                content=ft.Column(
                    controls=[
                        ft.ProgressRing(color=COLOR_PRIMARY, width=48, height=48, stroke_width=4),
                        ft.Text(message, color="white", size=14, text_align=ft.TextAlign.CENTER),
                    ],
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=16,
                ),
                alignment=ft.alignment.center,
                expand=True,
            ),
        ],
        expand=True,
    )


def snack_success(page: ft.Page, message: str):
    page.open(
        ft.SnackBar(
            content=ft.Text(message, color="white"),
            bgcolor="#43A047",
            duration=3000,
        )
    )


def snack_error(page: ft.Page, message: str):
    page.open(
        ft.SnackBar(
            content=ft.Text(message, color="white"),
            bgcolor="#E53935",
            duration=4000,
        )
    )


def snack_info(page: ft.Page, message: str):
    page.open(
        ft.SnackBar(
            content=ft.Text(message, color="white"),
            bgcolor="#1F2937",
            duration=4000,
        )
    )
