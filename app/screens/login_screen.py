# ============================================================
# screens/login_screen.py — Tela de Login (identidade Spectrum)
# ------------------------------------------------------------
# Entrada com e-mail e senha. O fluxo (fluxo/entrada.py) entrega os callbacks:
#   • on_login(email, senha) — autentica e troca de tela; levanta APIError
#       se for recusado (e-mail ou senha errada marca o próprio campo);
#   • on_register() / on_recover() / on_privacidade() — criar conta,
#       recuperar senha e abrir os Termos de Uso e a Política de Privacidade;
#   • on_diagnostico() — abre o Diagnóstico, que funciona até sem conta.
# `mensagem` é um aviso vindo de fora (sessão encerrada, conta excluída) e
# `email_inicial` pré-preenche o e-mail lembrado neste aparelho.
# Aparece na primeira vez, depois de "Sair" e quando o servidor
# encerra a sessão. Quem tem sessão salva abre direto o painel.
# ============================================================
import threading

import flet as ft
from components import idioma
from components.loading import snack_error
from config import (
    APP_NAME,
    APP_SUBTITLE,
    APP_VERSION,
    COLOR_BG,
    COLOR_PRETO,
    COLOR_SURFACE,
    COLOR_TEXT,
    COLOR_TEXT_ON_DARK_SOFT,
    COLOR_WHITE,
)
from services import diagnostico, ui
from services.api_client import APIError, api
from services.i18n import t


def LoginScreen(
    page: ft.Page,
    on_login,
    on_register,
    on_recover,
    on_privacidade=None,
    mensagem: str = None,
    on_termos=None,
    email_inicial: str = "",
    on_diagnostico=None,
) -> ft.Container:
    email_field = ft.TextField(
        label=t("E-mail"),
        prefix_icon=ft.Icons.MAIL_OUTLINED,
        border_radius=12,
        bgcolor=COLOR_BG,
        border_color="#E4E4E7",
        focused_border_color=COLOR_PRETO,
        content_padding=ft.padding.symmetric(horizontal=14, vertical=14),
        keyboard_type=ft.KeyboardType.EMAIL,
        autocorrect=False,
        value=email_inicial or "",
    )

    password_field = ft.TextField(
        label=t("Senha"),
        password=True,
        can_reveal_password=True,
        prefix_icon=ft.Icons.LOCK_OUTLINE,
        border_radius=12,
        bgcolor=COLOR_BG,
        border_color="#E4E4E7",
        focused_border_color=COLOR_PRETO,
        content_padding=ft.padding.symmetric(horizontal=14, vertical=14),
    )

    loading_ring = ft.ProgressRing(
        visible=False,
        color=COLOR_WHITE,
        width=20,
        height=20,
        stroke_width=3,
    )

    card_titulo = ft.Text(t("Acesse com suas credenciais"), size=15, weight=ft.FontWeight.BOLD, color=COLOR_TEXT)

    btn_text = ft.Text(t("Entrar"), color=COLOR_WHITE, size=15, weight=ft.FontWeight.BOLD)

    def do_login(e=None):
        email = (email_field.value or "").strip()
        senha = password_field.value or ""
        email_field.error = None if email else t("Informe seu e-mail")
        password_field.error = None if senha else t("Informe sua senha")
        if not email or not senha:
            page.update()
            return
        loading_ring.visible = True
        btn_text.value = t("Entrando...")
        login_btn.opacity = 0.7
        page.update()

        def _fim(erro=None):
            loading_ring.visible = False
            btn_text.value = t("Entrar")
            login_btn.opacity = 1.0
            page.update()
            if erro:
                snack_error(page, erro)

        marcado = diagnostico.marcar("Entrar")

        def _run():
            with diagnostico.no_contexto(marcado):
                try:
                    # Recusa vira APIError; em sucesso o main já trocou de tela.
                    on_login(email, senha)
                    erro = None
                except APIError as err:
                    erro = err.message
                    # Senha digitada errada: marca o campo, sem apagar o que foi digitado.
                    if err.status_code == 401:
                        password_field.error = err.message
                        erro = None
                except Exception as err:
                    diagnostico.erro(err, "entrar")
                    print(f"[LOGIN] {type(err).__name__}: {err}", flush=True)
                    erro = t("Não foi possível entrar. Tente novamente.")
            if erro or password_field.error:
                # Em sucesso o main já trocou de tela; só há o que desfazer em erro.
                ui.post(page, _fim, erro)

        threading.Thread(target=_run, daemon=True).start()

    login_btn = ft.Container(
        height=50,
        border_radius=ft.border_radius.all(14),
        bgcolor=COLOR_PRETO,
        ink=True,
        on_click=do_login,
        shadow=ft.BoxShadow(blur_radius=14, color="#2609090B"),
        content=ft.Row(
            controls=[loading_ring, btn_text],
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=10,
        ),
    )

    password_field.on_submit = do_login

    # Aviso de falta de conexão (quando houver)
    offline_banner = ft.Container(visible=False)

    def _check_offline():
        def _run():
            try:
                online = api.check_online()
            except Exception:
                online = True
            if not online:
                ui.post(page, _mostrar_offline)

        def _mostrar_offline():
            offline_banner.content = ft.Container(
                bgcolor="#FEE2E2",
                border=ft.border.all(1, "#EF4444"),
                border_radius=ft.border_radius.all(12),
                padding=ft.padding.symmetric(horizontal=14, vertical=10),
                content=ft.Row(
                    [
                        ft.Icon(ft.Icons.WIFI_OFF, size=18, color="#B91C1C"),
                        ft.Column(
                            [
                                ft.Text(t("Sem internet"), size=13, weight=ft.FontWeight.W_700, color="#7F1D1D"),
                                ft.Text(
                                    t(
                                        "Entrar numa conta exige conexão. Se você já usa este aparelho, feche e abra o "
                                        "app de novo: sua sessão continua valendo.",
                                    ),
                                    size=11.5,
                                    color="#991B1B",
                                ),
                            ],
                            spacing=2,
                            expand=True,
                        ),
                    ],
                    spacing=10,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                ),
            )
            offline_banner.visible = True
            page.update()

        threading.Thread(target=_run, daemon=True).start()

    _check_offline()

    # Aviso do main.py: sessão encerrada, conta excluída, saída com pendências.
    aviso_banner = ft.Container(visible=False)
    if mensagem:
        aviso_banner.content = ft.Container(
            bgcolor="#DBEAFE",
            border=ft.border.all(1, "#2563EB"),
            border_radius=ft.border_radius.all(12),
            padding=ft.padding.symmetric(horizontal=14, vertical=10),
            content=ft.Row(
                [
                    ft.Icon(ft.Icons.INFO_OUTLINE, size=18, color="#1E40AF"),
                    ft.Text(mensagem, size=12.5, color="#1E3A8A", expand=True),
                ],
                spacing=10,
                vertical_alignment=ft.CrossAxisAlignment.START,
            ),
        )
        aviso_banner.visible = True

    def _privacidade():
        if on_privacidade:
            on_privacidade()

    def _termos():
        if on_termos:
            on_termos()

    def _estilo_link(cor=COLOR_PRETO):
        return ft.ButtonStyle(color=cor)

    links = ft.Row(
        controls=[
            ft.TextButton(t("Criar conta"), style=_estilo_link(), on_click=lambda e: on_register()),
            ft.Container(width=8),
            ft.TextButton(t("Esqueci a senha"), style=_estilo_link(), on_click=lambda e: on_recover()),
        ],
        alignment=ft.MainAxisAlignment.CENTER,
        spacing=4,
    )

    # Links do rodapé: Termos de Uso, Política de Privacidade e, quando o app oferece, o
    # Diagnóstico (um erro antes de entrar também precisa poder ser visto). Eles ficam fora do
    # cartão, sobre o fundo preto: o destaque deles é o branco.
    rodape_links = []
    if on_termos:
        rodape_links.append(
            ft.TextButton(t("Termos de Uso"), style=_estilo_link(COLOR_WHITE), on_click=lambda e: _termos())
        )
    if on_privacidade:
        rodape_links.append(
            ft.TextButton(
                t("Política de Privacidade"), style=_estilo_link(COLOR_WHITE), on_click=lambda e: _privacidade()
            )
        )
    if on_diagnostico:
        rodape_links.append(
            ft.TextButton(t("Diagnóstico"), style=_estilo_link(COLOR_WHITE), on_click=lambda e: on_diagnostico())
        )
    rodape = [ft.Row(rodape_links, alignment=ft.MainAxisAlignment.CENTER, spacing=4, wrap=True)] if rodape_links else []

    login_view = ft.Container(
        expand=True,
        bgcolor=COLOR_SURFACE,
        content=ft.Stack(
            expand=True,
            controls=[
                # Brilho branco bem suave no topo, para o preto da tela não ficar plano
                ft.Container(
                    height=340,
                    gradient=ft.LinearGradient(
                        begin=ft.alignment.top_center,
                        end=ft.alignment.bottom_center,
                        colors=["#26FFFFFF", "#00FFFFFF"],
                    ),
                ),
                # A bandeira do idioma em uso: um toque troca o idioma do app inteiro.
                ft.Container(
                    right=16,
                    top=12,
                    content=idioma.botao_idioma(page),
                ),
                ft.Container(
                    expand=True,
                    padding=ft.padding.symmetric(vertical=36),
                    content=ft.Column(
                        scroll=ft.ScrollMode.AUTO,
                        horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                        controls=[
                            # Símbolo da marca (o emblema da NinhoTech sem o nome; o
                            # ícone do launcher, assets/icon.png, é a mesma arte)
                            ft.Container(
                                width=112,
                                height=112,
                                border_radius=ft.border_radius.all(26),
                                clip_behavior=ft.ClipBehavior.ANTI_ALIAS,
                                shadow=ft.BoxShadow(blur_radius=24, color="#66000000"),
                                content=ft.Image(
                                    src="simbolo.webp",
                                    fit=ft.BoxFit.COVER,
                                    width=112,
                                    height=112,
                                ),
                            ),
                            ft.Container(height=16),
                            ft.Text(
                                APP_NAME,
                                size=24,
                                weight=ft.FontWeight.BOLD,
                                color=COLOR_WHITE,
                            ),
                            ft.Text(
                                t(APP_SUBTITLE),
                                size=13,
                                color="#A1A1AA",
                                text_align=ft.TextAlign.CENTER,
                            ),
                            ft.Container(height=20),
                            # Avisos do main.py e de falta de conexão (quando houver)
                            ft.Container(width=340, content=aviso_banner),
                            ft.Container(width=340, content=offline_banner),
                            # Card de credenciais
                            ft.Container(
                                width=340,
                                border_radius=ft.border_radius.all(20),
                                bgcolor=COLOR_WHITE,
                                padding=ft.padding.all(26),
                                shadow=ft.BoxShadow(blur_radius=24, color="#40000000"),
                                content=ft.Column(
                                    spacing=16,
                                    controls=[
                                        card_titulo,
                                        email_field,
                                        password_field,
                                        login_btn,
                                        links,
                                    ],
                                ),
                            ),
                            ft.Container(height=20),
                            ft.Text(
                                t("Seu plantel sempre com você"),
                                size=11,
                                color="#A1A1AA",
                                text_align=ft.TextAlign.CENTER,
                            ),
                            *rodape,
                            ft.Text(
                                t("Versão {APP_VERSION}", APP_VERSION=APP_VERSION),
                                size=10,
                                color=COLOR_TEXT_ON_DARK_SOFT,
                                text_align=ft.TextAlign.CENTER,
                            ),
                        ],
                    ),
                ),
            ],
        ),
    )
    return login_view
