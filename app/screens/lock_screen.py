# ============================================================
# screens/lock_screen.py — Bloqueio por digital ao abrir
# ------------------------------------------------------------
# Aparece quando o criador ligou o bloqueio (Conta → Bloqueio por
# digital) e o app foi aberto com a sessão salva. Nenhum dado do
# plantel é montado enquanto a digital não for confirmada.
#   • on_desbloquear() — digital confirmada: abre o app;
#   • on_usar_senha() — encerra a sessão e vai para a entrada.
# ============================================================
import flet as ft
from components.form import link
from config import APP_NAME, COLOR_PRETO, COLOR_SURFACE, COLOR_SURFACE_LIGHT, COLOR_TEXT_ON_DARK_SOFT, COLOR_WHITE
from services.i18n import t


def LockScreen(page: ft.Page, on_desbloquear, on_usar_senha) -> ft.Container:
    anel = ft.Container(
        width=96,
        height=96,
        border_radius=48,
        bgcolor=COLOR_SURFACE_LIGHT,
        alignment=ft.alignment.center,
        content=ft.Icon(ft.Icons.LOCK_OUTLINE, size=44, color=COLOR_WHITE),
    )

    def _pedir_digital(e=None):
        from services import biometria

        biometria.autenticar(
            page,
            on_ok=on_desbloquear,
            on_falha=lambda msg: page.open(
                ft.SnackBar(
                    content=ft.Text(msg or t("Digital não reconhecida. Tente de novo."), color=COLOR_WHITE),
                    bgcolor="#E53935",
                    duration=3000,
                )
            ),
        )

    # O botão vive direto no fundo preto: ali o destaque é invertido, e ele é branco.
    desbloquear = ft.Container(
        height=50,
        width=300,
        border_radius=ft.border_radius.all(14),
        bgcolor=COLOR_WHITE,
        ink=True,
        on_click=_pedir_digital,
        content=ft.Row(
            [
                ft.Icon(ft.Icons.FINGERPRINT, size=22, color=COLOR_PRETO),
                ft.Text(t("Desbloquear com digital"), size=15, weight=ft.FontWeight.BOLD, color=COLOR_PRETO),
            ],
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=10,
        ),
    )

    return ft.Container(
        expand=True,
        bgcolor=COLOR_SURFACE,
        alignment=ft.alignment.center,
        padding=ft.padding.symmetric(horizontal=24),
        content=ft.Column(
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=0,
            controls=[
                anel,
                ft.Container(height=24),
                ft.Text(
                    t("{APP_NAME} está bloqueado", APP_NAME=APP_NAME),
                    size=20,
                    weight=ft.FontWeight.BOLD,
                    color=COLOR_WHITE,
                    text_align=ft.TextAlign.CENTER,
                ),
                ft.Container(height=6),
                ft.Text(
                    t("Confirme sua digital para ver o seu plantel."),
                    size=13,
                    color=COLOR_TEXT_ON_DARK_SOFT,
                    text_align=ft.TextAlign.CENTER,
                ),
                ft.Container(height=28),
                desbloquear,
                ft.Container(height=10),
                link(t("Entrar com a senha"), on_usar_senha, cor=COLOR_WHITE),
            ],
        ),
    )
