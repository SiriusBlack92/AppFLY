# ============================================================
# components/ — peças de interface do AppFLY
# ------------------------------------------------------------
# Importar qualquer componente instala primeiro os aliases de
# compatibilidade com o Flet 0.86 (ft.padding..., ft.alignment...,
# page.open/close). Assim telas, testes e ferramentas funcionam em
# qualquer ordem de importação.
# ============================================================
from importlib import import_module

import_module(".flet_compat", __name__)
