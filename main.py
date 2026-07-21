import sys
from PyQt6.QtWidgets import QApplication

import ssl_fix  # noqa: F401 — patch httpx before network clients load
from hud import JournalHUD


def main():
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)  # keep running when pill is tiny

    hud = JournalHUD()
    hud.show()

    sys.exit(app.exec())


if __name__ == '__main__':
    main()
