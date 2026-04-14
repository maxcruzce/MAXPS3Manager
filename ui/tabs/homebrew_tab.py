import os
import requests
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                              QPushButton, QScrollArea, QGridLayout, QFrame,
                              QMessageBox, QProgressDialog, QFileDialog)
from PyQt6.QtCore import Qt, QThread, pyqtSignal


class DownloadThread(QThread):
    progress = pyqtSignal(int, int)
    finished = pyqtSignal(str)
    error = pyqtSignal(str)
    
    def __init__(self, url: str, dest: str):
        super().__init__()
        self.url = url
        self.dest = dest
    
    def run(self):
        try:
            response = requests.get(self.url, stream=True, timeout=30)
            total_size = int(response.headers.get('content-length', 0))
            
            with open(self.dest, "wb") as f:
                downloaded = 0
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
                        downloaded += len(chunk)
                        if total_size > 0:
                            percent = int((downloaded / total_size) * 100)
                            self.progress.emit(percent, total_size)
            
            self.finished.emit(self.dest)
        except Exception as e:
            self.error.emit(str(e))


class HomebrewCard(QFrame):
    install_clicked = pyqtSignal(dict)
    
    def __init__(self, data: dict):
        super().__init__()
        self.data = data
        self.setObjectName("Card")
        self.setFixedSize(220, 280)
        self._setup_ui()
        
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        layout.setSpacing(8)
        
        icon = self.data.get("icon", "📦")
        self.icon_label = QLabel(icon)
        self.icon_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.icon_label.setStyleSheet("font-size: 48px; background: #1a1a1a; border-radius: 10px; padding: 10px;")
        
        self.name_label = QLabel(self.data.get("name", ""))
        self.name_label.setObjectName("title")
        self.name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.name_label.setWordWrap(True)
        
        self.info_label = QLabel(f"v{self.data.get('version', '')} | {self.data.get('author', '')}")
        self.info_label.setObjectName("subtitle")
        self.info_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        self.desc_label = QLabel(self.data.get("description", ""))
        self.desc_label.setWordWrap(True)
        self.desc_label.setStyleSheet("color: #aaa; font-size: 11px;")
        
        self.btn_install = QPushButton("Instalar")
        self.btn_install.setObjectName("primary")
        self.btn_install.clicked.connect(lambda: self.install_clicked.emit(self.data))
        
        layout.addWidget(self.icon_label)
        layout.addWidget(self.name_label)
        layout.addWidget(self.info_label)
        layout.addWidget(self.desc_label)
        layout.addStretch()
        layout.addWidget(self.btn_install)


class HomebrewStoreTab(QWidget):
    def __init__(self):
        super().__init__()
        self.active_downloads = {}
        self._setup_ui()
        
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 10, 10, 10)
        
        header = self._create_header()
        
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setStyleSheet("QScrollArea { border: none; }")
        
        container = QWidget()
        self.grid = QGridLayout(container)
        self.grid.setSpacing(15)
        self.grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
        
        self._populate_homebrews()
        
        scroll.setWidget(container)
        
        layout.addLayout(header)
        layout.addWidget(scroll)
        
    def _create_header(self):
        header = QHBoxLayout()
        
        title = QLabel("Catálogo de Homebrews e Aplicativos")
        title.setObjectName("title")
        
        self.btn_refresh = QPushButton("🔄 Atualizar")
        self.btn_refresh.setFixedWidth(120)
        
        header.addWidget(title, 1)
        header.addWidget(self.btn_refresh)
        
        return header
    
    def _populate_homebrews(self):
        homebrews = [
            {
                "name": "webMAN MOD",
                "version": "1.47.45",
                "author": "aldostools",
                "description": "Controle de cooler, montagem de ISOs via XMB, debug functions.",
                "icon": "🎮",
                "url": "https://github.com/aldostools/webMAN-MOD/releases"
            },
            {
                "name": "multiMAN",
                "version": "04.80.00",
                "author": "deank",
                "description": "Gerenciador de backups multi-tarefa com suporte a temas.",
                "icon": "📀",
                "url": "https://github.com/deank/multiMAN"
            },
            {
                "name": "IRISMAN",
                "version": "4.90.11",
                "author": "aldostools",
                "description": "Gerenciador de arquivos com suporte NTFS completo.",
                "icon": "🔍",
                "url": "https://github.com/aldostools/IRISMAN"
            },
            {
                "name": "ManaGunZ",
                "version": "1.42",
                "author": "Zzarazz",
                "description": "Gerenciador de backups com interface customizável.",
                "icon": "🔫",
                "url": "https://github.com/Zzarazz/ManaGunZ"
            },
            {
                "name": "Apollo Save Tool",
                "version": "1.4.0",
                "author": "bucanero",
                "description": "Gerencie, desbloqueie e edite saves de PS3/PS2/PSP.",
                "icon": "💾",
                "url": "https://github.com/bucanero/apollo-save-tool"
            },
            {
                "name": "RetroArch",
                "version": "1.15.0",
                "author": "Libretro",
                "description": "Emulador multi-sistema para rodar clássicos.",
                "icon": "🎯",
                "url": "https://github.com/libretro/RetroArch"
            },
            {
                "name": "PKGi",
                "version": "1.2.4",
                "author": "bucanero",
                "description": "Download de conteúdo diretamente no PS3.",
                "icon": "⬇️",
                "url": "https://github.com/bucanero/PKGi"
            },
            {
                "name": "WebMAN-Patches",
                "version": "2.50b",
                "author": "aldostools",
                "description": "Patches em tempo real para jogos.",
                "icon": "🩹",
                "url": "https://github.com/aldostools/webMAN-PATCHES"
            },
            {
                "name": "OpenPS3FTP",
                "version": "1.2.0",
                "author": "Sandugo",
                "description": "Servidor FTP rápido para PS3.",
                "icon": "📡",
                "url": "https://github.com/Sandugo/OpenPS3FTP"
            },
            {
                "name": "Syscall Manager",
                "version": "1.3",
                "author": "deank",
                "description": "Gerenciador de syscalls e plugins.",
                "icon": "⚙️",
                "url": "https://github.com/deank/Syscall-Manager"
            },
        ]
        
        row, col = 0, 0
        cols = 5
        
        for hb in homebrews:
            card = HomebrewCard(hb)
            card.install_clicked.connect(self._on_install_clicked)
            self.grid.addWidget(card, row, col)
            col += 1
            if col >= cols:
                col = 0
                row += 1
        
        spacer = QLabel()
        spacer.setMinimumHeight(50)
        self.grid.addWidget(spacer, row + 1, 0, 1, cols)
    
    def _on_install_clicked(self, app_data: dict):
        name = app_data.get("name", "app")
        
        reply = QMessageBox.question(
            self, "Instalar",
            f"Deseja baixar '{name}'?\n\nURL: {app_data.get('url', 'N/A')}\n\nO download será salvo na pasta 'downloads'.",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if reply == QMessageBox.StandardButton.Yes:
            self._start_download(app_data)
    
    def _start_download(self, app_data: dict):
        url = app_data.get("url", "")
        name = app_data.get("name", "app")
        
        if not url:
            QMessageBox.warning(self, "Aviso", "URL de download não disponível.")
            return
        
        downloads_dir = os.path.join(os.getcwd(), "downloads")
        if not os.path.exists(downloads_dir):
            os.makedirs(downloads_dir)
        
        dest = os.path.join(downloads_dir, f"{name}.pkg")
        
        self.progress = QProgressDialog(f"Baixando {name}...", "Cancelar", 0, 100, self)
        self.progress.setWindowModality(Qt.WindowModality.WindowModal)
        self.progress.setWindowTitle("Download")
        self.progress.show()
        
        self.downloader = DownloadThread(url, dest)
        self.downloader.progress.connect(self._on_download_progress)
        self.downloader.finished.connect(lambda p: self._on_download_finished(p, name))
        self.downloader.error.connect(self._on_download_error)
        self.downloader.start()
    
    def _on_download_progress(self, percent: int, total: int):
        self.progress.setValue(percent)
    
    def _on_download_finished(self, path: str, name: str):
        self.progress.close()
        QMessageBox.information(
            self, "Sucesso",
            f"Download concluído!\n\nArquivo salvo em:\n{path}\n\nPara instalar no PS3, use o cliente FTP ou transfira via USB."
        )
    
    def _on_download_error(self, error: str):
        self.progress.close()
        QMessageBox.critical(self, "Erro", f"Falha no download:\n{error}")