"""Caminhos únicos, substituíveis antes dos imports pelas suítes isoladas."""
import os
from pathlib import Path

# Dados do app ao lado do código (app/data): no desktop ficam dentro do
# projeto; no Android o pacote é extraído para uma área gravável do app.
# As suítes de teste redirecionam tudo por APPFLY_DATA_DIR.
DATA_DIR = Path(os.environ.get("APPFLY_DATA_DIR") or
                Path(__file__).resolve().parent.parent / "data")
