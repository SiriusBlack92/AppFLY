# ============================================================
# components/exportacao.py — Entregar um arquivo ao criador
# ------------------------------------------------------------
# Depois de gerar um PDF, o app abre um diálogo no padrão do app:
# Compartilhar (a folha de compartilhamento do aparelho) ou Salvar no
# aparelho (a tela de “salvar como” do sistema). Usado pelo pedigree
# (Consulta) e pela ficha de anotações (Reprodução).
# ============================================================
import flet as ft
from config import COLOR_SNACK_SUCCESS, COLOR_SURFACE, COLOR_WHITE
from services import diagnostico

from components.loading import snack_success

TIPO_PDF = "application/pdf"


def _seletor(page) -> ft.FilePicker:
    # Um só seletor por página, sempre no overlay (como o app modelo faz
    # com os serviços que guarda na página).
    seletor = getattr(page, "_appfly_seletor_arquivo", None)
    if seletor is None:
        seletor = ft.FilePicker()
        page.overlay.append(seletor)
        page._appfly_seletor_arquivo = seletor
    return seletor


async def _compartilhar(nome: str, conteudo: bytes, titulo: str) -> None:
    await ft.Share().share_files([ft.ShareFile(name=nome, data=conteudo, mime_type=TIPO_PDF)], title=titulo)


async def _salvar(page, nome: str, conteudo: bytes, titulo: str):
    """Devolve o caminho escolhido, ou None se o criador desistiu."""
    return await _seletor(page).save_file(
        dialog_title=titulo,
        file_name=nome,
        file_type=ft.FilePickerFileType.CUSTOM,
        allowed_extensions=["pdf"],
        src_bytes=conteudo,
    )  # com os bytes em mãos, o Flet grava no lugar escolhido


def abrir_exportacao(
    page,
    nome: str,
    conteudo: bytes,
    titulo: str,
    o_que: str = "PDF",
    artigo: str = "o",
    pronto: str = None,
    salvo: str = None,
):
    """Diálogo que aparece depois que o arquivo está pronto: Compartilhar,
    Salvar no aparelho ou Fechar. `o_que` nomeia o documento nas mensagens
    (“pedigree”, “ficha de anotações”) e `artigo` o seu gênero (“o”, “a”),
    para as frases concordarem."""
    estado = {"aberto": True}
    if artigo == "a":
        pronto = pronto or f"A {o_que} está pronta. Compartilhe ou salve no aparelho."
        salvo = salvo or f"{o_que.capitalize()} salva."
    else:
        pronto = pronto or f"O {o_que} está pronto. Compartilhe ou salve no aparelho."
        salvo = salvo or f"{o_que.capitalize()} salvo."
    texto = ft.Text(pronto, size=13.5, color="#E5E7EB")
    botao_compartilhar = ft.TextButton("Compartilhar", icon=ft.Icons.SHARE_OUTLINED)
    botao_salvar = ft.TextButton(
        "Salvar no aparelho", icon=ft.Icons.SAVE_OUTLINED, style=ft.ButtonStyle(color=COLOR_SNACK_SUCCESS)
    )

    def aberto():
        return estado["aberto"]

    def fechar(event=None):
        estado["aberto"] = False
        page.close(dialog)

    async def compartilhar(event=None):
        if not aberto():
            return
        # O que o criador respondeu fica no Diagnóstico se cair.
        with diagnostico.fazendo(f"Compartilhar {artigo} {o_que}"):
            try:
                await _compartilhar(nome, conteudo, titulo)
            except Exception as err:
                diagnostico.erro(err, f"compartilhar {artigo} {o_que}")
                if aberto():
                    texto.value = "Não foi possível compartilhar. Tente salvar no aparelho."
                    page.update()

    async def salvar(event=None):
        if not aberto():
            return
        with diagnostico.fazendo(f"Salvar {artigo} {o_que}"):
            try:
                caminho = await _salvar(page, nome, conteudo, titulo)
            except Exception as err:
                diagnostico.erro(err, f"salvar {artigo} {o_que}")
                if aberto():
                    texto.value = "Não foi possível salvar. Tente compartilhar."
                    page.update()
                return
        if aberto() and caminho:
            fechar()
            snack_success(page, salvo)

    botao_compartilhar.on_click = compartilhar
    botao_salvar.on_click = salvar
    dialog = ft.AlertDialog(
        modal=True,
        title=ft.Text(titulo, color=COLOR_WHITE, weight=ft.FontWeight.BOLD),
        bgcolor=COLOR_SURFACE,
        content=ft.Container(
            width=290,
            content=ft.Column(
                [texto, ft.Row([botao_compartilhar, botao_salvar], wrap=True, spacing=4)], tight=True, spacing=12
            ),
        ),
        actions=[ft.TextButton("Fechar", style=ft.ButtonStyle(color="#E5E7EB"), on_click=fechar)],
    )
    page.open(dialog)
    return dialog
