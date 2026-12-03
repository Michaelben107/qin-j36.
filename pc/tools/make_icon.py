"""Génère l'icône Windows (qin.ico) à partir du sceau dessiné par l'appli."""

import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from qinkosher.ui import theme  # noqa: E402
from qinkosher.ui.widgets import Seal  # noqa: E402


def main(out: str) -> None:
    QApplication([])
    theme.load_fonts()
    tmp = out + ".png"
    Seal.render_icon(256).save(tmp)
    Image.open(tmp).save(out, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    os.remove(tmp)
    print("icône :", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "qin.ico")
