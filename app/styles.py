STYLESHEET = """
QMainWindow {
    background-color: #121212;
}

QTabWidget::pane {
    border: 1px solid #252526;
    background: #1e1e1e;
    border-radius: 8px;
}

QTabBar::tab {
    background: #121212;
    color: #888;
    padding: 12px 25px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
}

QTabBar::tab:selected {
    background: #1e1e1e;
    color: #00aaff;
    border-bottom: 2px solid #00aaff;
}

QTabBar::tab:hover {
    background: #1e1e1e;
    color: #ccc;
}

/* Widgets Comuns */
QWidget {
    background-color: #121212;
    color: #e0e0e0;
    font-family: "Segoe UI", Arial, sans-serif;
}

QLineEdit {
    background-color: #252526;
    border: 1px solid #333;
    border-radius: 5px;
    padding: 8px;
    color: white;
}

QLineEdit:focus {
    border: 1px solid #00aaff;
}

QLineEdit::placeholder {
    color: #666;
}

/* Botões */
QPushButton {
    background-color: #333;
    border: 1px solid #444;
    border-radius: 5px;
    padding: 8px 16px;
    color: white;
    min-height: 24px;
}

QPushButton:hover {
    background-color: #444;
    border-color: #555;
}

QPushButton:pressed {
    background-color: #222;
}

QPushButton:disabled {
    background-color: #252526;
    color: #555;
    border-color: #333;
}

/* Botão Primário */
QPushButton#primary {
    background-color: #007acc;
    border: none;
    font-weight: bold;
}

QPushButton#primary:hover {
    background-color: #0088e0;
}

/* Botão de Filtro */
QPushButton#FilterBtn {
    background-color: #252526;
    border: 1px solid #333;
    padding: 8px 15px;
    border-radius: 20px;
    font-weight: bold;
}

/* Menus */
QMenu {
    background-color: #252526;
    color: white;
    border: 1px solid #444;
    border-radius: 5px;
    padding: 5px;
}

QMenu::item {
    padding: 8px 25px;
    border-radius: 3px;
}

QMenu::item:selected {
    background-color: #007acc;
}

QMenu::separator {
    height: 1px;
    background-color: #444;
    margin: 5px 0;
}

/* Lista de Jogos */
QListWidget {
    background-color: #1a1a1a;
    border: 1px solid #333;
    border-radius: 8px;
    padding: 5px;
    outline: none;
}

QListWidget::item {
    background-color: transparent;
    padding: 10px;
    border-radius: 5px;
    margin: 2px;
}

QListWidget::item:selected {
    background-color: #007acc;
    color: white;
}

QListWidget::item:hover {
    background-color: #252526;
}

/* Scrollbar */
QScrollBar:vertical {
    background-color: #1a1a1a;
    width: 12px;
    border-radius: 6px;
}

QScrollBar::handle:vertical {
    background-color: #444;
    border-radius: 6px;
    min-height: 30px;
}

QScrollBar::handle:vertical:hover {
    background-color: #555;
}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    height: 0px;
}

QScrollBar:horizontal {
    background-color: #1a1a1a;
    height: 12px;
    border-radius: 6px;
}

QScrollBar::handle:horizontal {
    background-color: #444;
    border-radius: 6px;
    min-width: 30px;
}

/* Cards */
QFrame#Card {
    background-color: #252526;
    border-radius: 10px;
    border: 1px solid #333;
}

QFrame#Card:hover {
    border-color: #00aaff;
}

/* Labels */
QLabel {
    background-color: transparent;
    color: #e0e0e0;
}

QLabel#title {
    font-weight: bold;
    font-size: 16px;
    color: white;
}

QLabel#subtitle {
    color: #888;
    font-size: 12px;
}

QLabel#tag {
    background-color: #007acc;
    color: white;
    padding: 2px 8px;
    border-radius: 3px;
    font-size: 10px;
    font-weight: bold;
}

QLabel#tag-iso { background-color: #4a90d9; }
QLabel#tag-jb { background-color: #5cb85c; }
QLabel#tag-pkg { background-color: #f0ad4e; }
QLabel#tag-ps2 { background-color: #d9534f; }

/* Grupos */
QGroupBox {
    border: 1px solid #333;
    border-radius: 8px;
    margin-top: 10px;
    padding-top: 10px;
    font-weight: bold;
    color: #aaa;
}

QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    padding: 0 5px;
    color: #888;
}

/* Progress Bar */
QProgressBar {
    background-color: #252526;
    border: 1px solid #333;
    border-radius: 5px;
    text-align: center;
    color: white;
}

QProgressBar::chunk {
    background-color: #007acc;
    border-radius: 5px;
}

/* ToolTip */
QToolTip {
    background-color: #252526;
    color: white;
    border: 1px solid #444;
    padding: 5px;
    border-radius: 5px;
}

/* Status Bar */
QStatusBar {
    background-color: #1a1a1a;
    color: #888;
    border-top: 1px solid #333;
}

QStatusBar::item {
    border: none;
}
"""