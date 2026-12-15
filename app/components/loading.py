# ============================================================
# components/loading.py — Avisos rápidos (SnackBar)
# ============================================================
import flet as ft
from config import COLOR_SNACK_ERROR, COLOR_SNACK_SUCCESS, COLOR_SURFACE


def snack_success(page: ft.Page, message: str):
    page.open(
        ft.SnackBar(
            content=ft.Text(message, color="white"),
            bgcolor=COLOR_SNACK_SUCCESS,
            duration=3000,
        )
    )


def snack_error(page: ft.Page, message: str):
    page.open(
        ft.SnackBar(
            content=ft.Text(message, color="white"),
            bgcolor=COLOR_SNACK_ERROR,
            duration=4000,
        )
    )


def snack_info(page: ft.Page, message: str):
    page.open(
        ft.SnackBar(
            content=ft.Text(message, color="white"),
            bgcolor=COLOR_SURFACE,
            duration=4000,
        )
    )
