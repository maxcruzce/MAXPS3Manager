import sys
import os
from PyQt6.QtWidgets import QApplication
from app.main_window import MainWindow
from app.styles import STYLESHEET
from database.db_manager import DBManager


def init_project():
    folders = ['downloads', 'backups', 'temp', 'data']
    for f in folders:
        path = os.path.join(os.getcwd(), f)
        if not os.path.exists(path):
            os.makedirs(path)
    
    db = DBManager()


def main():
    init_project()
    
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLESHEET)
    
    window = MainWindow()
    window.show()
    
    sys.exit(app.exec())


if __name__ == "__main__":
    main()