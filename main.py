"""main.py - run MeloSing."""
import sys
from pathlib import Path

from PyQt6.QtGui import QFontDatabase
from PyQt6.QtWidgets import QApplication

import theme
from database import Database
from gui import MainWindow
from service import ReservationService

BASE = Path(__file__).resolve().parent


def load_fonts():
    """Load any .ttf/.otf files in the fonts folder (optional; fallbacks are used if none)."""
    folder = BASE / "fonts"
    if folder.is_dir():
        for path in sorted(list(folder.glob("*.ttf")) + list(folder.glob("*.otf"))):
            QFontDatabase.addApplicationFont(str(path))


def main():
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    load_fonts()
    app.setStyleSheet(theme.STYLE)
    database = Database(str(BASE / "melosing.db"))
    window = MainWindow(ReservationService(database))
    window.showMaximized()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
