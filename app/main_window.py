from PyQt6.QtWidgets import (QMainWindow, QWidget, QTabWidget, QVBoxLayout,
                              QStatusBar, QToolBar, QPushButton, QLabel, QSizePolicy)
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QAction, QIcon

from ui.tabs.biblioteca_tab import BibliotecaTab
from ui.tabs.homebrew_tab import HomebrewStoreTab
from ui.tabs.exploit_tab import ExploitTab
from ui.tabs.emulator_tab import EmulatorTab
from ui.tabs.tools_tab import ToolsTab


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PS3 Ultimate Manager Pro")
        self.setMinimumSize(1100, 750)
        self.resize(1200, 800)
        
        self._setup_ui()
        self._setup_connections()
        self._setup_toolbar()
        self._setup_statusbar()
        
    def _setup_connections(self):
        self.biblioteca_tab.progress_update.connect(self._on_progress_update)
        self.biblioteca_tab.scan_finished.connect(self._on_scan_finished)
        
    def _on_progress_update(self, percent: int, message: str):
        self.statusbar.showMessage(message)
        
    def _on_scan_finished(self, total: int):
        self.statusbar.showMessage(f"Escaneamento concluído: {total} jogos encontrados")
        
    def _setup_connections(self):
        self.biblioteca_tab.add_example_games()
        
    def _setup_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(10, 10, 10, 10)
        
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        
        self.biblioteca_tab = BibliotecaTab()
        self.homebrew_tab = HomebrewStoreTab()
        self.exploit_tab = ExploitTab()
        self.emulator_tab = EmulatorTab()
        self.tools_tab = ToolsTab()
        
        self.tabs.addTab(self.biblioteca_tab, "📚 Biblioteca")
        self.tabs.addTab(self.homebrew_tab, "🎮 Homebrew Store")
        self.tabs.addTab(self.exploit_tab, "🔓 Desbloqueio & Exploit")
        self.tabs.addTab(self.emulator_tab, "🎯 Emuladores")
        self.tabs.addTab(self.tools_tab, "🛠️ Ferramentas & FTP")
        
        layout.addWidget(self.tabs)
        
    def _setup_toolbar(self):
        toolbar = QToolBar()
        toolbar.setMovable(False)
        toolbar.setIconSize(QSize(24, 24))
        toolbar.setStyleSheet("""
            QToolBar {
                background: #1a1a1a;
                border-bottom: 1px solid #333;
                spacing: 10px;
                padding: 5px;
            }
            QToolButton {
                background: transparent;
                border: none;
                padding: 8px;
                border-radius: 5px;
            }
            QToolButton:hover {
                background: #252526;
            }
        """)
        
        btn_settings = QPushButton("⚙️")
        btn_settings.setFixedSize(40, 40)
        btn_settings.setStyleSheet("font-size: 18px;")
        
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        
        toolbar.addWidget(spacer)
        toolbar.addWidget(btn_settings)
        
        self.addToolBar(toolbar)
        
    def _setup_statusbar(self):
        self.statusbar = QStatusBar()
        self.statusbar.showMessage("Pronto")
        self.setStatusBar(self.statusbar)
        
    def update_status(self, message: str):
        self.statusbar.showMessage(message)