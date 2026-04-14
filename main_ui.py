import sys
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QTabWidget,
                             QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QListWidget, QGroupBox, QScrollArea, QFrame, 
                             QMenu, QGridLayout, QLineEdit)
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QIcon, QFont, QAction, QCursor

# --- Estilo Visual Refinado ---
STYLESHEET = """
    QMainWindow { background-color: #121212; }
    QTabWidget::pane { border: 1px solid #252526; background: #1e1e1e; border-radius: 8px; }
    QTabBar::tab { 
        background: #121212; color: #888; padding: 12px 25px; 
        border-top-left-radius: 8px; border-top-right-radius: 8px;
    }
    QTabBar::tab:selected { background: #1e1e1e; color: #00aaff; border-bottom: 2px solid #00aaff; }
    
    /* Botão de Filtro e Menus */
    QPushButton#FilterBtn {
        background-color: #252526; border: 1px solid #333;
        padding: 10px; border-radius: 20px; font-weight: bold;
    }
    QMenu { background-color: #252526; color: white; border: 1px solid #444; }
    QMenu::item:selected { background-color: #007acc; }

    /* Estilo de Card para Homebrew */
    QFrame#HomebrewCard {
        background-color: #252526; border-radius: 10px; border: 1px solid #333;
    }
    QFrame#HomebrewCard:hover { border-color: #00aaff; }
"""

class HomebrewCard(QFrame):
    """Card organizado para a Homebrew Store"""
    def __init__(self, name, version, author, description):
        super().__init__()
        self.setObjectName("HomebrewCard")
        self.setFixedWidth(200)
        self.setFixedHeight(250)
        
        layout = QVBoxLayout(self)
        
        # Icon Placeholder
        icon = QLabel("ICON")
        icon.setFixedSize(80, 80)
        icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        icon.setStyleSheet("background: #333; border-radius: 10px; margin: 0 auto;")
        
        title = QLabel(name)
        title.setStyleSheet("font-weight: bold; font-size: 14px; color: white;")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        info = QLabel(f"v{version} | {author}")
        info.setStyleSheet("color: #777; font-size: 11px;")
        info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        desc = QLabel(description)
        desc.setWordWrap(True)
        desc.setStyleSheet("color: #aaa; font-size: 11px;")
        desc.setAlignment(Qt.AlignmentFlag.AlignTop)
        
        btn_install = QPushButton("Instalar")
        btn_install.setStyleSheet("background: #007acc; font-weight: bold; border-radius: 5px;")
        
        layout.addWidget(icon, alignment=Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)
        layout.addWidget(info)
        layout.addWidget(desc)
        layout.addStretch()
        layout.addWidget(btn_install)

class BibliotecaTab(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        
        # --- Barra Superior: Busca e Filtro ---
        top_bar = QHBoxLayout()
        
        self.search_bar = QLineEdit()
        self.search_bar.setPlaceholderText("Buscar jogo na biblioteca...")
        self.search_bar.setStyleSheet("padding: 8px; border-radius: 15px; background: #252526; color: white; border: 1px solid #333;")
        
        # Botão de Filtro com Menu Suspenso
        self.btn_filter = QPushButton(" Filtrar Jogos ▼")
        self.btn_filter.setObjectName("FilterBtn")
        
        filter_menu = QMenu(self)
        # Formatos que você pediu
        filter_menu.addAction("Todos os Formatos")
        filter_menu.addSeparator()
        filter_menu.addAction("PS3 ISO")
        filter_menu.addAction("PS3 JB Folder (Pasta)")
        filter_menu.addAction("PS3 PKG (Digital)")
        filter_menu.addSeparator()
        filter_menu.addAction("PS2 Classics (Original)")
        filter_menu.addAction("PS2 Classics (Custom)")
        filter_menu.addSeparator()
        filter_menu.addAction("PS1 / PSP / Retro")
        
        self.btn_filter.setMenu(filter_menu)
        
        top_bar.addWidget(self.search_bar)
        top_bar.addWidget(self.btn_filter)
        
        # --- Área de Conteúdo ---
        content = QHBoxLayout()
        self.game_list = QListWidget()
        # Exemplo de itens com tags de formato
        self.game_list.addItems([
            "[ISO] God of War III",
            "[JB] GTA V",
            "[PKG] Minecraft PS3 Edition",
            "[PS2-C] Silent Hill 2",
            "[PS2-Custom] Black"
        ])
        
        details = QFrame()
        details.setStyleSheet("background: #181818; border-radius: 10px;")
        det_layout = QVBoxLayout(details)
        det_layout.addWidget(QLabel("Selecione um jogo para ver detalhes e ações"), alignment=Qt.AlignmentFlag.AlignCenter)
        
        content.addWidget(self.game_list, 1)
        content.addWidget(details, 2)
        
        layout.addLayout(top_bar)
        layout.addLayout(content)

class HomebrewStoreTab(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        
        container = QWidget()
        self.grid = QGridLayout(container)
        self.grid.setSpacing(20)
        
        # Populando com alguns exemplos
        homebrews = [
            ("webMAN MOD", "1.47.45", "aldostools", "Controle de cooler e montagem de ISOs via XMB."),
            ("Apollo Save Tool", "1.4.0", "bucanero", "Gerencie, desbloqueie e edite saves de PS3/PS2."),
            ("IRISMAN", "4.90", "aldostools", "Gerenciador de arquivos e backups com suporte NTFS."),
            ("Managunz", "1.42", "Zzarazz", "Gerenciador de backups com interface customizável."),
            ("RetroArch", "1.15", "Libretro", "Emulador multi-sistema para rodar clássicos."),
            ("PKGi", "1.2.4", "bucanero", "Download de conteúdo diretamente no PS3.")
        ]
        
        row, col = 0, 0
        for hb in homebrews:
            self.grid.addWidget(HomebrewCard(*hb), row, col)
            col += 1
            if col > 3: # 4 colunas por linha
                col = 0
                row += 1
        
        self.grid.addItem(QVBoxLayout().addStretch(), row + 1, 0)
        
        scroll.setWidget(container)
        layout.addWidget(scroll)

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PS3 Ultimate Manager Pro")
        self.resize(1100, 800)
        
        central = QWidget()
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        
        self.tabs = QTabWidget()
        self.tabs.addTab(BibliotecaTab(), "Biblioteca de Jogos")
        self.tabs.addTab(HomebrewStoreTab(), "Homebrew Store")
        self.tabs.addTab(QWidget(), "Desbloqueio & Exploit")
        self.tabs.addTab(QWidget(), "Config. Emuladores")
        self.tabs.addTab(QWidget(), "Ferramentas & FTP")
        
        layout.addWidget(self.tabs)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLESHEET)
    win = MainWindow()
    win.show()
    sys.exit(app.exec())