"""Atalho para o comando único de testes: tools/testar_vias.py.

Roda todos os testes do app e mostra o relatório via a via — o que
passou, onde caiu (etapa, esperado e obtido) e o que ainda não tem
teste. Aceita as mesmas opções:
  python app/tools/run_tests.py               só o app
  python app/tools/run_tests.py --servidor    inclui a suíte do servidor Django
  python app/tools/run_tests.py --build       inclui o build de validação do APK
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from testar_vias import main  # noqa: E402

if __name__ == "__main__":
    sys.exit(main())
