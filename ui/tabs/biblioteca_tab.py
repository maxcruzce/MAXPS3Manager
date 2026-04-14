import os
import threading
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLineEdit,
                              QPushButton, QListWidget, QListWidgetItem, QFrame,
                              QLabel, QMenu, QFileDialog, QMessageBox,
                              QProgressBar, QAbstractItemView, QScrollArea, QGridLayout)
from PyQt6.QtCore import Qt, pyqtSignal, QSize, QThread
from PyQt6.QtGui import QAction, QIcon, QPixmap, QPalette, QBrush
from core.scanner import scan_folder_iter
from core.utils import get_size_format, get_cache_dir
from database.db_manager import DBManager
from ui.widgets.pkg_viewer import PKGViewerWindow


class ScanWorker(QThread):
    progress = pyqtSignal(str)
    game_found = pyqtSignal(dict)
    finished = pyqtSignal(int)
    error = pyqtSignal(str)
    
    def __init__(self, folder_path: str, platform: str = "Todos"):
        super().__init__()
        self.folder_path = folder_path
        self.platform = platform
        self._stopped = False
    
    def run(self):
        try:
            count = 0
            for game in scan_folder_iter(
                self.folder_path,
                platform_target=self.platform,
                find_folders=True,
                find_pkgs=True,
                find_isos=True,
                status_cb=lambda m: self.progress.emit(m),
                should_stop=lambda: self._stopped
            ):
                if self._stopped:
                    break
                
                count += 1
                self.game_found.emit(game)
            
            self.finished.emit(count)
        except Exception as e:
            self.error.emit(str(e))
    
    def stop(self):
        self._stopped = True


class BibliotecaTab(QWidget):
    game_selected = pyqtSignal(dict)
    filter_changed = pyqtSignal(str)
    progress_update = pyqtSignal(int, str)
    scan_started = pyqtSignal()
    scan_finished = pyqtSignal(int)
    
    def __init__(self):
        super().__init__()
        self.db = DBManager()
        self.cache_dir = get_cache_dir()
        self.current_filter = "all"
        self.scan_worker = None
        self.games_data = []
        self._setup_ui()
        self._load_games_from_db()
        
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)
        
        top_bar = self._create_top_bar()
        content = self._create_content()
        progress_bar = self._create_progress_bar()
        
        layout.addLayout(top_bar)
        layout.addLayout(content)
        layout.addWidget(progress_bar)
        
    def _create_top_bar(self):
        top_bar = QHBoxLayout()
        top_bar.setSpacing(8)
        
        self.search_bar = QLineEdit()
        self.search_bar.setPlaceholderText("Buscar jogo...")
        self.search_bar.setStyleSheet("""
            padding: 6px; border-radius: 12px; 
            background: #252526; color: white; border: 1px solid #333;
            font-size: 12px;
        """)
        self.search_bar.textChanged.connect(self._on_search_changed)
        
        self.btn_filter = QPushButton("▼")
        self.btn_filter.setFixedWidth(30)
        self.btn_filter.setStyleSheet("""
            background: #252526; border: 1px solid #333;
            border-radius: 12px; font-size: 10px;
        """)
        self._setup_filter_menu()
        
        self.btn_scan = QPushButton("🔍")
        self.btn_scan.setFixedWidth(35)
        self.btn_scan.setStyleSheet("background: #007acc; border: none; border-radius: 12px;")
        self.btn_scan.clicked.connect(self._start_scan)
        
        self.btn_clear = QPushButton("🗑️")
        self.btn_clear.setFixedWidth(35)
        self.btn_clear.setStyleSheet("background: #333; border: 1px solid #444; border-radius: 12px;")
        self.btn_clear.clicked.connect(self._clear_library)
        
        top_bar.addWidget(self.search_bar, 1)
        top_bar.addWidget(self.btn_filter)
        top_bar.addWidget(self.btn_scan)
        top_bar.addWidget(self.btn_clear)
        
        return top_bar
    
    def _setup_filter_menu(self):
        self.filter_menu = QMenu(self)
        
        action_all = QAction("Todas as Plataformas", self)
        action_all.triggered.connect(lambda: self._apply_filter("all"))
        self.filter_menu.addAction(action_all)
        
        self.filter_menu.addSeparator()
        
        platforms = [
            ("PlayStation 3", "PlayStation 3"),
            ("PlayStation 2", "PlayStation 2"),
            ("PlayStation 1", "PlayStation 1"),
            ("PSP", "PSP"),
            ("Nintendo 64", "Nintendo 64"),
            ("Wii", "Wii"),
        ]
        
        for label, value in platforms:
            action = QAction(label, self)
            action.triggered.connect(lambda checked, v=value: self._apply_filter(v))
            self.filter_menu.addAction(action)
        
        self.btn_filter.setMenu(self.filter_menu)
        
    def _create_content(self):
        content = QHBoxLayout()
        content.setSpacing(10)
        
        self.game_list = QListWidget()
        self.game_list.setStyleSheet("""
            QListWidget {
                background-color: #1a1a1a;
                border: 1px solid #333;
                border-radius: 6px;
                padding: 3px;
            }
            QListWidget::item {
                padding: 6px 8px;
                border-radius: 4px;
                margin: 2px;
            }
            QListWidget::item:selected {
                background-color: #007acc;
                color: white;
            }
            QListWidget::item:hover {
                background-color: #252526;
            }
        """)
        self.game_list.setSpacing(2)
        
        self.game_list.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.game_list.customContextMenuRequested.connect(self._show_context_menu)
        self.game_list.itemClicked.connect(self._on_game_clicked)
        
        self.details_panel = QFrame()
        self.details_panel.setStyleSheet("""
            background: #1a1a1a; 
            border-radius: 8px;
            border: 1px solid #333;
        """)
        
        det_layout = QVBoxLayout(self.details_panel)
        det_layout.setContentsMargins(10, 10, 10, 10)
        det_layout.setSpacing(6)
        
        self.details_icon = QLabel()
        self.details_icon.setFixedSize(220, 160)
        self.details_icon.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.details_icon.setStyleSheet("""
            background: #252526;
            border-radius: 6px;
            border: 1px solid #444;
        """)
        
        self.details_title = QLabel("Selecione um jogo")
        self.details_title.setStyleSheet("""
            color: white; 
            font-size: 13px; 
            font-weight: bold;
            padding: 2px 5px;
            min-height: 20px;
            max-width: 200px;
        """)
        self.details_title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.details_title.setWordWrap(False)
        self.details_title.setTextFormat(Qt.TextFormat.PlainText)
        self.details_title.setOpenExternalLinks(False)
        
        info_grid = QGridLayout()
        info_grid.setSpacing(4)
        
        self.info_format = QLabel()
        self.info_format.setStyleSheet("color: #4a90d9; font-size: 11px; font-weight: bold;")
        
        self.info_platform = QLabel()
        self.info_platform.setStyleSheet("color: #888; font-size: 10px;")
        
        self.info_size = QLabel()
        self.info_size.setStyleSheet("color: #888; font-size: 10px;")
        
        self.info_id = QLabel()
        self.info_id.setStyleSheet("color: #00aaff; font-size: 11px; font-weight: bold;")
        
        self.info_compressed = QLabel()
        self.info_compressed.setStyleSheet("color: #f0ad4e; font-size: 10px;")
        
        self.info_path = QLabel()
        self.info_path.setStyleSheet("color: #555; font-size: 9px;")
        self.info_path.setWordWrap(True)
        
        info_grid.addWidget(self.info_format, 0, 0)
        info_grid.addWidget(self.info_platform, 0, 1)
        info_grid.addWidget(self.info_size, 1, 0)
        info_grid.addWidget(self.info_id, 1, 1)
        info_grid.addWidget(self.info_compressed, 2, 0, 1, 2)
        
        synops_label = QLabel("📝 SINOPSE")
        synops_label.setStyleSheet("color: #666; font-size: 10px; font-weight: bold; margin-top: 5px;")
        
        self.details_synopsis = QLabel("Carregando informações...")
        self.details_synopsis.setStyleSheet("""
            color: #777; font-size: 10px; font-style: italic;
            background: #252526; border-radius: 4px; padding: 8px;
            min-height: 60px;
        """)
        self.details_synopsis.setWordWrap(True)
        
        self.details_actions = QHBoxLayout()
        self.details_actions.setSpacing(5)
        
        det_layout.addWidget(self.details_icon)
        det_layout.addWidget(self.details_title, alignment=Qt.AlignmentFlag.AlignCenter)
        det_layout.addLayout(info_grid)
        det_layout.addWidget(self.info_path)
        det_layout.addWidget(synops_label)
        det_layout.addWidget(self.details_synopsis)
        det_layout.addStretch()
        det_layout.addLayout(self.details_actions)
        
        content.addWidget(self.game_list, 3)
        content.addWidget(self.details_panel, 1)
        
        return content
    
    def _create_progress_bar(self):
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setFixedHeight(18)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                background-color: #252526;
                border: 1px solid #333;
                border-radius: 4px;
                text-align: center;
                color: white;
                font-size: 10px;
            }
            QProgressBar::chunk {
                background-color: #007acc;
                border-radius: 4px;
            }
        """)
        return self.progress_bar
    
    def _load_games_from_db(self):
        try:
            rows = self.db.get_all_games()
            self.games_data = []
            for row in rows:
                game = {
                    "title": row[0] if len(row) > 0 else "",
                    "game_id": row[1] if len(row) > 1 else "",
                    "format": row[2] if len(row) > 2 else "",
                    "size": row[3] if len(row) > 3 else "",
                    "path": row[4] if len(row) > 4 else "",
                    "icon_path": row[5] if len(row) > 5 else "",
                    "platform": row[6] if len(row) > 6 else "",
                    "content": row[7] if len(row) > 7 else ""
                }
                self.games_data.append(game)
            self._populate_list()
            self._update_stats()
        except Exception as e:
            print(f"Erro ao carregar jogos: {e}")
    
    def _populate_list(self):
        self.game_list.clear()
        for game in self.games_data:
            self._add_game_item(game)
    
    def _add_game_item(self, game: dict):
        item = QListWidgetItem()
        item.setData(Qt.ItemDataRole.UserRole, game)
        
        platform = game.get("platform", "").upper()
        gtype = game.get("format", "").upper()
        title = game.get("title", "Unknown")
        size = game.get("size", "")
        game_id = game.get("game_id", "")
        
        platform_icons = {
            "PLAYSTATION 3": "🎮",
            "PLAYSTATION 2": "🎯",
            "PLAYSTATION 1": "👾",
            "PSP": "📱",
            "NINTENDO 64": "🕹️",
            "WII": "🎪",
        }
        
        icon = platform_icons.get(platform, "📦")
        
        is_compressed = "ARC" in gtype or "ZIP" in gtype or "7Z" in gtype or "RAR" in gtype
        compressed_indicator = "📦 " if is_compressed else ""
        
        display_text = f"{icon} {title} {compressed_indicator}"
        
        item.setText(display_text)
        item.setSizeHint(QSize(0, 28))
        
        self.game_list.addItem(item)
    
    def _apply_filter(self, filter_type: str):
        self.current_filter = filter_type
        self._filter_games()
    
    def _filter_games(self):
        search = self.search_bar.text().lower()
        
        for i in range(self.game_list.count()):
            item = self.game_list.item(i)
            game = item.data(Qt.ItemDataRole.UserRole)
            
            show = True
            
            if search and search not in game.get("title", "").lower():
                show = False
                
            if self.current_filter != "all":
                platform = game.get("platform", "")
                if platform != self.current_filter:
                    show = False
            
            item.setHidden(not show)
    
    def _on_search_changed(self, text: str):
        self._filter_games()
    
    def _on_game_clicked(self, item: QListWidgetItem):
        game = item.data(Qt.ItemDataRole.UserRole)
        self._update_details(game)
        self.game_selected.emit(game)
    
    def _load_game_icon(self, icon_path: str, game_id: str) -> QPixmap:
        pixmap = QPixmap(220, 160)
        pixmap.fill(Qt.GlobalColor.transparent)
        
        path_icon = None
        
        if icon_path and os.path.isfile(icon_path):
            path_icon = os.path.normpath(os.path.abspath(icon_path))
        elif game_id and game_id.strip() and game_id != "---":
            cached = os.path.join(self.cache_dir, f"{game_id}.png")
            if os.path.isfile(cached):
                path_icon = cached
        
        if path_icon:
            try:
                pm = QPixmap(path_icon)
                if not pm.isNull():
                    pixmap = pm.scaled(220, 160, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)
            except:
                pass
        
        return pixmap
    
    def _update_details(self, game: dict):
        platform = game.get("platform", "Unknown").upper()
        
        game_id = game.get("game_id", "")
        icon_path = game.get("icon_path", "")
        gtype = game.get("format", "").upper()
        size = game.get("size", "")
        
        pixmap = self._load_game_icon(icon_path, game_id)
        
        platform_icons_ps = {
            "PLAYSTATION 3": ("🎮", "PS3"),
            "PLAYSTATION 2": ("🎯", "PS2"),
            "PLAYSTATION 1": ("👾", "PS1"),
            "PSP": ("📱", "PSP"),
            "NINTENDO 64": ("🕹️", "N64"),
            "WII": ("🎪", "Wii"),
        }
        
        ps3_title_ids = ["BLES", "BLUS", "BCES", "NPUB", "NPJB", "NPEB", "ULUS", "ULJM", "UCES", "UCUS", "NPEB"]
        
        is_ps3_game = game_id and any(game_id.startswith(prefix) for prefix in ps3_title_ids)
        is_compressed = "ARC" in gtype or "ZIP" in gtype or "7Z" in gtype or "RAR" in gtype
        
        if is_ps3_game:
            platform = "PLAYSTATION 3"
        
        if not pixmap.isNull():
            self.details_icon.setPixmap(pixmap)
            self.details_icon.setStyleSheet("""
                background: #252526;
                border-radius: 6px;
                border: 1px solid #444;
            """)
        else:
            icon_info = platform_icons_ps.get(platform, ("📦", "Unknown"))
            
            if "PKG" in gtype:
                icon_info = ("📦", "PKG")
            elif is_compressed:
                icon_info = ("📦", "Compactado")
            
            self.details_icon.setText(f"<span style='font-size: 48px;'>{icon_info[0]}</span>")
            self.details_icon.setStyleSheet("""
                background: #252526;
                border-radius: 6px;
                border: 1px solid #444;
            """)
        
        title = game.get("title", "Unknown")
        self.details_title.setText(title)
        self.details_title.setToolTip(title)
        
        format_indicator = gtype
        if "FOLDER" in gtype:
            format_indicator = "📁 JB Folder"
        elif "ISO" in gtype:
            format_indicator = "💿 ISO"
        elif "PKG" in gtype:
            format_indicator = "📦 PKG"
        elif "ARC" in gtype:
            format_indicator = f"📦 {gtype}"
        
        self.info_format.setText(format_indicator)
        
        platform_key = platform
        
        if is_ps3_game:
            platform_key = "PLAYSTATION 3"
        
        if "PKG" in gtype:
            platform_key = "PKG"
        
        icon_info = platform_icons_ps.get(platform_key, ("📦", platform_key))
        
        if "PKG" in gtype:
            icon_info = ("📦", "PKG")
        self.info_platform.setText(f"{icon_info[0]} {icon_info[1]}")
        
        self.info_size.setText(f"💾 {size}")
        
        self.info_id.setText(f"ID: {game_id}" if game_id else "ID: ---")
        
        is_compressed = "ARC" in gtype or "ZIP" in gtype or "7Z" in gtype or "RAR" in gtype
        if is_compressed:
            self.info_compressed.setText("🔒 Compactado")
        else:
            self.info_compressed.setText("")
        
        path = game.get("path", "")
        self.info_path.setText(path[:45] + "..." if len(path) > 45 else path)
        
        self.details_synopsis.setText("📝 Sinopse não disponível.\nEm breve via API...")
        
        for i in range(self.details_actions.count()):
            w = self.details_actions.takeAt(0).widget()
            if w:
                w.deleteLater()
        
        actions = [
            ("🚀 Enviar", "#007acc"),
            ("📂 Abrir", "#5cb85c"),
            ("ℹ️ Info", "#f0ad4e")
        ]
        
        for action_text, color in actions:
            btn = QPushButton(action_text)
            btn.setStyleSheet(f"""
                QPushButton {{
                    background: {color}; border: none;
                    padding: 5px 10px; border-radius: 4px;
                    font-size: 10px; font-weight: bold;
                }}
                QPushButton:hover {{ filter: brightness(1.1); }}
            """)
            self.details_actions.addWidget(btn)
    
    def _start_scan(self):
        folder = QFileDialog.getExistingDirectory(
            self, "Selecione a pasta raiz dos jogos", "",
            QFileDialog.Option.ShowDirsOnly
        )
        if not folder:
            return
        
        self.progress_bar.setVisible(True)
        self.progress_bar.setValue(0)
        self.progress_bar.setFormat("Iniciando...")
        
        self.btn_scan.setEnabled(False)
        self.scan_started.emit()
        
        self.scan_worker = ScanWorker(folder, self.current_filter if self.current_filter != "all" else "Todos")
        self.scan_worker.progress.connect(self._on_scan_progress)
        self.scan_worker.game_found.connect(self._on_game_found)
        self.scan_worker.finished.connect(self._on_scan_complete)
        self.scan_worker.error.connect(self._on_scan_error)
        self.scan_worker.start()
    
    def _on_scan_progress(self, message: str):
        if len(message) > 60:
            message = message[:57] + "..."
        self.progress_bar.setFormat(message)
        self.progress_update.emit(0, message)
    
    def _on_game_found(self, game_data: dict):
        data = (
            game_data.get("title"),
            game_data.get("platform"),
            game_data.get("format"),
            game_data.get("size"),
            game_data.get("path"),
            "",
            game_data.get("id"),
            game_data.get("icon_path"),
            game_data.get("content"),
            None, None, None, None
        )
        
        self.db.add_game(data)
        
        self.games_data.append(game_data)
        self._add_game_item(game_data)
    
    def _on_scan_complete(self, count: int):
        self.progress_bar.setVisible(False)
        self.btn_scan.setEnabled(True)
        
        self.scan_finished.emit(count)
        
        QMessageBox.information(
            self, "Escaneamento Concluído",
            f"✅ {count} jogos encontrados!"
        )
        
        self._update_stats()
    
    def _on_scan_error(self, error: str):
        self.progress_bar.setVisible(False)
        self.btn_scan.setEnabled(True)
        QMessageBox.warning(self, "Erro", f"Erro:\n{error}")
    
    def _clear_library(self):
        reply = QMessageBox.question(
            self, "Confirmar",
            "Limpar toda a biblioteca?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            self.db.clear_all()
            self.games_data = []
            self.game_list.clear()
            self._update_stats()
    
    def _update_stats(self):
        total = len(self.games_data)
        self.progress_update.emit(0, f"Biblioteca: {total} jogos")
    
    def _show_context_menu(self, position):
        item = self.game_list.itemAt(position)
        if not item:
            return
        
        game = item.data(Qt.ItemDataRole.UserRole)
        game_type = game.get("format", "").lower()
        platform = game.get("platform", "").lower()
        
        menu = QMenu(self)
        
        if platform == "playstation 3":
            if "folder" in game_type:
                menu.addAction("🔄 Converter para ISO")
                menu.addAction("🛠️ Corrigir Permissões")
                menu.addAction("🚀 Enviar para PS3 (FTP)")
            elif game_type == "iso":
                menu.addAction("🌐 Montar via Rede (ps3netsrv)")
                menu.addAction("📦 Extrair Arquivos")
            elif game_type == "pkg":
                action_view = QAction("👁️ Visualizar Conteúdo (Navegar PKG)", self)
                action_view.triggered.connect(lambda: self._open_pkg_viewer(game))
                menu.addAction(action_view)
                menu.addAction("🚀 Instalar no PS3")
        
        if game_type in ["iso"]:
            menu.addAction("▶️ Jogar no Emulador")
        
        menu.addSeparator()
        menu.addAction("🗑️ Deletar da Biblioteca")
        
        menu.exec(self.game_list.viewport().mapToGlobal(position))
    
    def load_games(self, games: list):
        self.games_data = games
        self._populate_list()
    
    def _open_pkg_viewer(self, game: dict):
        pkg_path = game.get("path", "")
        if not pkg_path:
            QMessageBox.warning(self, "Aviso", "Caminho do arquivo não encontrado.")
            return
        
        if not os.path.exists(pkg_path):
            QMessageBox.warning(self, "Aviso", f"Arquivo não encontrado:\n{pkg_path}")
            return
        
        viewer = PKGViewerWindow(pkg_path, self)
        viewer.exec()
    
    def add_example_games(self):
        pass