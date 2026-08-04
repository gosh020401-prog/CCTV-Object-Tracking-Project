import sys
from PySide6.QtWidgets import QApplication
from cctv_gui import CCTVApp

if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = CCTVApp()
    window.show()
    sys.exit(app.exec())
