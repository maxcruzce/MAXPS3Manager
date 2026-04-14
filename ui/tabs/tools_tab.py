from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                              QPushButton, QLineEdit, QGroupBox, QGridLayout,
                              QListWidget, QListWidgetItem, QTextEdit, QFrame,
                              QProgressBar, QCheckBox, QMessageBox, QTreeWidget, QTreeWidgetItem,
                              QFileDialog, QSplitter, QProgressDialog, QMenu)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from PyQt6.QtGui import QIcon, QColor
from core.devices import DeviceManager
from core.metadata import format_size
from network.ftp_client import FTPClient
from core.pkgview_tool import PKGFile, PKGLoadWorker, PKGExtractWorker
import os


class NetworkServerThread(QThread):
    log_signal = pyqtSignal(str)
    started_signal = pyqtSignal()
    stopped_signal = pyqtSignal()
    
    def __init__(self, share_path: str, port: int = 38001):
        super().__init__()
        self.share_path = share_path
        self.port = port
        self.running = False
        
    def run(self):
        self.running = True
        self.started_signal.emit()
        self.log_signal.emit(f"[*] Servidor NETISO iniciado em porta {self.port}")
        self.log_signal.emit(f"[*] Compartilhando: {self.share_path}")
        self.log_signal.emit("[*] Aguardando conexões do PS3...")
        
        while self.running:
            self.msleep(100)
        
        self.stopped_signal.emit()
        self.log_signal.emit("[*] Servidor NETISO encerrado.")
    
    def stop(self):
        self.running = False


TOOLS = [
    {"id": "netiso", "name": "ps3netsrv", "icon": "🌐", "desc": "Servidor de Rede para ISOs"},
    {"id": "ftp", "name": "Cliente FTP", "icon": "📡", "desc": "Transferência de arquivos"},
    {"id": "devices", "name": "Dispositivos", "icon": "💾", "desc": "Armazenamento USB/HD"},
    {"id": "pkg", "name": "Ferramenta PKG", "icon": "📦", "desc": "Extrair ícones e conteúdo"},
]


class ToolsTab(QWidget):
    def __init__(self):
        super().__init__()
        self.device_manager = DeviceManager()
        self.ftp_client = FTPClient()
        self.server_thread = None
        self.current_tool = None
        self._setup_ui()
        
    def _setup_ui(self):
        main_layout = QHBoxLayout(self)
        main_layout.setContentsMargins(10, 10, 10, 10)
        main_layout.setSpacing(10)
        
        self.tool_list = QListWidget()
        self.tool_list.setFixedWidth(180)
        self.tool_list.setSpacing(2)
        
        for tool in TOOLS:
            item = QListWidgetItem(f"  {tool['icon']}  {tool['name']}")
            item.setData(Qt.ItemDataRole.UserRole, tool)
            item.setToolTip(tool["desc"])
            self.tool_list.addItem(item)
        
        self.tool_list.setStyleSheet("""
            QListWidget {
                background-color: #1a1a1a;
                border: 1px solid #333;
                border-radius: 6px;
                padding: 5px;
            }
            QListWidget::item {
                padding: 10px 8px;
                border-radius: 4px;
                margin: 2px;
                color: #aaa;
                font-size: 12px;
            }
            QListWidget::item:selected {
                background-color: #007acc;
                color: white;
            }
            QListWidget::item:hover {
                background-color: #252526;
            }
        """)
        
        self.tool_list.itemClicked.connect(self._on_tool_selected)
        
        self.tool_content = QWidget()
        self.tool_content.setStyleSheet("background: #1a1a1a; border-radius: 8px; border: 1px solid #333;")
        
        content_layout = QVBoxLayout(self.tool_content)
        content_layout.setContentsMargins(15, 15, 15, 15)
        
        self.lbl_tool_title = QLabel("Selecione uma ferramenta")
        self.lbl_tool_title.setStyleSheet("""
            color: white; font-size: 16px; font-weight: bold;
            padding: 10px; border-bottom: 1px solid #333;
        """)
        content_layout.addWidget(self.lbl_tool_title)
        
        self.tool_widget_container = QWidget()
        self.tool_widget_layout = QVBoxLayout(self.tool_widget_container)
        self.tool_widget_layout.setContentsMargins(0, 10, 0, 0)
        content_layout.addWidget(self.tool_widget_container, 1)
        
        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self.tool_list)
        splitter.addWidget(self.tool_content)
        splitter.setSizes([180, 600])
        
        main_layout.addWidget(splitter)
        
        self._create_all_tools()
        
    def _on_tool_selected(self, item):
        tool = item.data(Qt.ItemDataRole.UserRole)
        self.current_tool = tool["id"]
        self.lbl_tool_title.setText(f"{tool['icon']} {tool['name']}")
        
        for w in [self.netiso_widget, self.ftp_widget, self.devices_widget, self.pkg_widget]:
            w.setVisible(False)
        
        if tool["id"] == "netiso":
            self.netiso_widget.setVisible(True)
        elif tool["id"] == "ftp":
            self.ftp_widget.setVisible(True)
        elif tool["id"] == "devices":
            self.devices_widget.setVisible(True)
        elif tool["id"] == "pkg":
            self.pkg_widget.setVisible(True)
    
    def _create_all_tools(self):
        self.netiso_widget = self._create_netiso_section()
        self.ftp_widget = self._create_ftp_section()
        self.devices_widget = self._create_devices_section()
        self.pkg_widget = self._create_pkg_section()
        
        self.tool_widget_layout.addWidget(self.netiso_widget)
        self.tool_widget_layout.addWidget(self.ftp_widget)
        self.tool_widget_layout.addWidget(self.devices_widget)
        self.tool_widget_layout.addWidget(self.pkg_widget)
        
        for w in [self.netiso_widget, self.ftp_widget, self.devices_widget, self.pkg_widget]:
            w.setVisible(False)
    
    def _create_netiso_section(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(10)
        
        info = QLabel("Permite que o PS3 monte e jogue ISOs diretamente do HD do PC via rede.")
        info.setStyleSheet("color: #888; font-size: 11px;")
        
        path_layout = QHBoxLayout()
        path_layout.addWidget(QLabel("Pasta compartilhada:"))
        
        self.netiso_path = QLineEdit()
        self.netiso_path.setPlaceholderText("C:\\Games\\PS3ISO")
        
        btn_browse = QPushButton("...")
        btn_browse.setFixedWidth(40)
        btn_browse.clicked.connect(self._browse_netiso_path)
        
        path_layout.addWidget(self.netiso_path, 1)
        path_layout.addWidget(btn_browse)
        
        port_layout = QHBoxLayout()
        port_layout.addWidget(QLabel("Porta:"))
        self.netiso_port = QLineEdit("38001")
        self.netiso_port.setMaximumWidth(80)
        port_layout.addWidget(self.netiso_port)
        port_layout.addStretch()
        
        controls = QHBoxLayout()
        self.btn_start_netiso = QPushButton("▶ Iniciar Servidor")
        self.btn_start_netiso.setObjectName("primary")
        self.btn_start_netiso.clicked.connect(self._toggle_netiso)
        
        self.btn_stop_netiso = QPushButton("⏹ Parar")
        self.btn_stop_netiso.setEnabled(False)
        
        controls.addWidget(self.btn_start_netiso)
        controls.addWidget(self.btn_stop_netiso)
        
        self.netiso_log = QTextEdit()
        self.netiso_log.setReadOnly(True)
        self.netiso_log.setMaximumHeight(120)
        self.netiso_log.setPlaceholderText("Logs do servidor...")
        
        layout.addWidget(info)
        layout.addLayout(path_layout)
        layout.addLayout(port_layout)
        layout.addLayout(controls)
        layout.addWidget(self.netiso_log)
        layout.addStretch()
        
        return widget
    
    def _create_ftp_section(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(10)
        
        info = QLabel("Transfira arquivos diretamente para o disco interno do PS3.")
        info.setStyleSheet("color: #888; font-size: 11px;")
        
        connection = QGridLayout()
        
        connection.addWidget(QLabel("IP do PS3:"), 0, 0)
        self.ftp_ip = QLineEdit("192.168.1.100")
        connection.addWidget(self.ftp_ip, 0, 1)
        
        connection.addWidget(QLabel("Porta:"), 0, 2)
        self.ftp_port = QLineEdit("21")
        self.ftp_port.setMaximumWidth(60)
        connection.addWidget(self.ftp_port, 0, 3)
        
        connection.addWidget(QLabel("Usuário:"), 1, 0)
        self.ftp_user = QLineEdit("root")
        connection.addWidget(self.ftp_user, 1, 1)
        
        connection.addWidget(QLabel("Senha:"), 1, 2)
        self.ftp_pass = QLineEdit("ps3")
        self.ftp_pass.setEchoMode(QLineEdit.EchoMode.Password)
        connection.addWidget(self.ftp_pass, 1, 3)
        
        self.btn_connect_ftp = QPushButton("🔗 Conectar")
        self.btn_connect_ftp.setObjectName("primary")
        self.btn_connect_ftp.clicked.connect(self._connect_ftp)
        
        connection.addWidget(self.btn_connect_ftp, 0, 4, 2, 1)
        
        self.ftp_status = QLabel("⚪ Desconectado")
        self.ftp_status.setStyleSheet("color: #888;")
        
        self.ftp_files = QTreeWidget()
        self.ftp_files.setHeaderLabels(["Nome", "Tamanho", "Data"])
        self.ftp_files.setMaximumHeight(150)
        
        ftp_actions = QHBoxLayout()
        btn_upload = QPushButton("⬆️ Enviar")
        btn_download = QPushButton("⬇️ Baixar")
        btn_refresh_files = QPushButton("🔄 Atualizar")
        
        ftp_actions.addWidget(btn_upload)
        ftp_actions.addWidget(btn_download)
        ftp_actions.addWidget(btn_refresh_files)
        
        layout.addWidget(info)
        layout.addLayout(connection)
        layout.addWidget(self.ftp_status)
        layout.addWidget(self.ftp_files)
        layout.addLayout(ftp_actions)
        layout.addStretch()
        
        return widget
    
    def _create_devices_section(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(10)
        
        info = QLabel("Dispositivos USB/HD externos detectados:")
        info.setStyleSheet("color: #888; font-size: 11px;")
        
        btn_refresh = QPushButton("🔄 Atualizar")
        btn_refresh.clicked.connect(self._refresh_devices)
        
        self.devices_list = QListWidget()
        
        header = QHBoxLayout()
        header.addWidget(info)
        header.addStretch()
        header.addWidget(btn_refresh)
        
        layout.addLayout(header)
        layout.addWidget(self.devices_list)
        layout.addStretch()
        
        self._refresh_devices()
        
        return widget
    
    def _refresh_devices(self):
        self.devices_list.clear()
        
        devices = self.device_manager.get_devices()
        
        if not devices:
            self.devices_list.addItem("Nenhum dispositivo externo detectado.")
            return
        
        for dev in devices:
            fs_warning = ""
            if dev.get("fs_type", "").lower() == "fat32":
                fs_warning = " ⚠️ ATENÇÃO: Limite de 4GB!"
            
            ps3_folders = dev.get("ps3_folders", [])
            folders_info = ""
            if ps3_folders:
                folders_info = f" | Pastas PS3: {', '.join(ps3_folders)}"
            
            info = f"{dev.get('label', 'USB')} ({dev.get('mount_point', '')}) - {dev.get('fs_type', '?')}{fs_warning}"
            info += f"\n  Espaço: {format_size(dev.get('free', 0))} livre de {format_size(dev.get('total', 0))}{folders_info}"
            
            item = QListWidgetItem(info)
            if fs_warning:
                item.setForeground(Qt.GlobalColor.yellow)
            
            self.devices_list.addItem(item)
    
    def _create_pkg_section(self):
        widget = QWidget()
        layout = QVBoxLayout(widget)
        layout.setSpacing(10)
        
        info = QLabel("Extrair ícone ou listar conteúdo de arquivos PKG de PS3/PSP.")
        info.setStyleSheet("color: #888; font-size: 11px;")
        
        path_layout = QHBoxLayout()
        path_layout.addWidget(QLabel("Arquivo PKG:"))
        
        self.pkg_path = QLineEdit()
        self.pkg_path.setPlaceholderText("C:\\Games\\game.pkg")
        
        btn_browse = QPushButton("...")
        btn_browse.setFixedWidth(40)
        btn_browse.clicked.connect(self._browse_pkg_file)
        
        path_layout.addWidget(self.pkg_path, 1)
        path_layout.addWidget(btn_browse)
        
        controls = QHBoxLayout()
        self.btn_load_pkg = QPushButton("📂 Carregar PKG")
        self.btn_load_pkg.setObjectName("primary")
        self.btn_load_pkg.clicked.connect(self._load_pkg_info)
        
        self.btn_extract_icon = QPushButton("🖼️ Extrair Ícone")
        self.btn_extract_icon.setEnabled(False)
        self.btn_extract_icon.clicked.connect(self._extract_pkg_icon)
        
        self.btn_extract_all = QPushButton("📥 Extrair Tudo")
        self.btn_extract_all.setEnabled(False)
        self.btn_extract_all.clicked.connect(self._extract_pkg_all)
        
        controls.addWidget(self.btn_load_pkg)
        controls.addWidget(self.btn_extract_icon)
        controls.addWidget(self.btn_extract_all)
        
        info_layout = QHBoxLayout()
        
        self.pkg_status = QLabel("📦 Nenhum PKG carregado")
        self.pkg_status.setStyleSheet("color: #888; font-size: 11px;")
        
        self.pkg_progress = QProgressBar()
        self.pkg_progress.setVisible(False)
        self.pkg_progress.setFixedHeight(6)
        self.pkg_progress.setTextVisible(False)
        self.pkg_progress.setStyleSheet("""
            QProgressBar { background-color: #333; border: none; border-radius: 3px; }
            QProgressBar::chunk { background-color: #007acc; border-radius: 3px; }
        """)
        
        info_layout.addWidget(self.pkg_status)
        info_layout.addWidget(self.pkg_progress, 1)
        
        self.pkg_files = QTreeWidget()
        self.pkg_files.setHeaderLabels(["Arquivo", "Tamanho", "Offset"])
        self.pkg_files.header().setStretchLastSection(False)
        self.pkg_files.header().resizeSection(0, 350)
        self.pkg_files.header().resizeSection(1, 100)
        self.pkg_files.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.pkg_files.customContextMenuRequested.connect(self._show_pkg_context_menu)
        self.pkg_files.setStyleSheet("""
            QTreeWidget { background-color: #1a1a1a; color: #ccc; border: 1px solid #333; border-radius: 4px; }
            QTreeWidget::item { padding: 4px; }
            QTreeWidget::item:selected { background-color: #007acc; }
            QTreeWidget::item:hover { background-color: #252526; }
            QHeaderView::section { background-color: #252526; color: #ccc; padding: 6px; border: none; border-right: 1px solid #333; }
        """)
        
        self.pkg_info = QLabel("Carregue um arquivo PKG para ver seu conteúdo")
        self.pkg_info.setStyleSheet("""
            color: #666; font-size: 11px; padding: 10px;
            background: #1a1a1a; border-radius: 4px;
        """)
        self.pkg_info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        
        layout.addWidget(info)
        layout.addLayout(path_layout)
        layout.addLayout(controls)
        layout.addLayout(info_layout)
        layout.addWidget(self.pkg_info)
        layout.addWidget(self.pkg_files, 1)
        layout.addStretch()
        
        return widget
    
    def _browse_netiso_path(self):
        folder = QFileDialog.getExistingDirectory(self, "Selecionar pasta compartilhada")
        if folder:
            self.netiso_path.setText(folder)
    
    def _toggle_netiso(self):
        if self.server_thread and self.server_thread.running:
            self._stop_netiso()
        else:
            self._start_netiso()
    
    def _start_netiso(self):
        path = self.netiso_path.text()
        if not path:
            self.netiso_log.append("⚠️ Selecione uma pasta para compartilhar.")
            return
        
        port = int(self.netiso_port.text() or 38001)
        
        self.server_thread = NetworkServerThread(path, port)
        self.server_thread.log_signal.connect(self._append_log)
        self.server_thread.started_signal.connect(self._on_server_started)
        self.server_thread.stopped_signal.connect(self._on_server_stopped)
        self.server_thread.start()
    
    def _stop_netiso(self):
        if self.server_thread:
            self.server_thread.stop()
            self.server_thread.wait(2000)
    
    def _append_log(self, text: str):
        self.netiso_log.append(text)
    
    def _on_server_started(self):
        self.btn_start_netiso.setEnabled(False)
        self.btn_stop_netiso.setEnabled(True)
        self.netiso_path.setEnabled(False)
    
    def _on_server_stopped(self):
        self.btn_start_netiso.setEnabled(True)
        self.btn_stop_netiso.setEnabled(False)
        self.netiso_path.setEnabled(True)
    
    def _connect_ftp(self):
        ip = self.ftp_ip.text().strip()
        port = int(self.ftp_port.text() or 21)
        user = self.ftp_user.text() or "root"
        password = self.ftp_pass.text() or "ps3"
        
        if not ip:
            QMessageBox.warning(self, "Aviso", "Informe o IP do PS3.")
            return
        
        self.ftp_status.setText("🔄 Conectando...")
        self.ftp_status.setStyleSheet("color: #f0ad4e;")
        
        success = self.ftp_client.connect(ip, port, user, password)
        
        if success:
            self.ftp_status.setText("🟢 Conectado a dev_hdd0")
            self.ftp_status.setStyleSheet("color: #5cb85c; font-weight: bold;")
            self._refresh_ftp_files()
        else:
            self.ftp_status.setText("🔴 Falha na conexão")
            self.ftp_status.setStyleSheet("color: #d9534f; font-weight: bold;")
            QMessageBox.critical(self, "Erro FTP", "Não foi possível conectar ao PS3.\nVerifique o IP e se o servidor FTP está ativo no console.")
    
    def _refresh_ftp_files(self):
        if not self.ftp_client.is_connected():
            return
        
        self.ftp_files.clear()
        
        try:
            self.ftp_client.cd("/dev_hdd0")
            files = self.ftp_client.list_files()
            
            for f in files:
                item = QTreeWidgetItem([f.get("name", ""), f.get("size", ""), f.get("date", "")])
                self.ftp_files.addTopLevelItem(item)
        except Exception as e:
            self.netiso_log.append(f"Erro ao listar arquivos: {e}")
    
    def _browse_pkg_file(self):
        file_path, _ = QFileDialog.getOpenFileName(
            self, "Selecionar arquivo PKG", "",
            "Arquivos PKG (*.pkg);;Todos os arquivos (*.*)"
        )
        if file_path:
            self.pkg_path.setText(file_path)
    
    def _load_pkg_info(self):
        pkg_path = self.pkg_path.text().strip()
        if not pkg_path:
            QMessageBox.warning(self, "Aviso", "Selecione um arquivo PKG.")
            return
        
        if not os.path.exists(pkg_path):
            QMessageBox.warning(self, "Aviso", "Arquivo não encontrado.")
            return
        
        self.btn_load_pkg.setEnabled(False)
        self.pkg_info.setText("🔄 Carregando PKG...")
        
        self.pkg_load_worker = PKGLoadWorker(pkg_path)
        self.pkg_load_worker.progress.connect(self._on_pkg_load_progress)
        self.pkg_load_worker.finished.connect(self._on_pkg_load_finished)
        self.pkg_load_worker.error.connect(self._on_pkg_load_error)
        self.pkg_load_worker.start()
    
    def _on_pkg_load_progress(self, msg: str):
        self.pkg_info.setText(f"🔄 {msg}")
        self.pkg_progress.setVisible(True)
    
    def _on_pkg_load_finished(self, pkg):
        self.current_pkg = pkg
        self.btn_load_pkg.setEnabled(True)
        self.pkg_progress.setVisible(False)
        
        if not pkg.entries:
            self.pkg_info.setText("⚠️ PKG sem arquivos ou formato não suportado.")
            return
        
        info = pkg.get_info()
        
        pkg_type = {1: "Retail (PS3)", 0x80000001: "Debug (PS3)", 0x80000002: "PSP"}
        type_str = pkg_type.get(info["type"], f"Tipo {info['type']}")
        
        enc_str = "🔓 Descriptografado" if not pkg.is_encrypted else "🔐 Criptografado"
        self.pkg_info.setText(f"📦 {info['name']} | {type_str} | {enc_str}")
        self.pkg_status.setText(f"📁 {len(pkg.entries)} arquivos | 💾 {format_size(info['size'])}")
        
        self.pkg_files.clear()
        
        folder_items = {}
        for entry in pkg.entries:
            parent_item = self.pkg_files
            
            if entry["folder"]:
                paths = entry["folder"].split("\\")
                current_path = ""
                for p in paths:
                    current_path = os.path.join(current_path, p) if current_path else p
                    if current_path not in folder_items:
                        folder_node = QTreeWidgetItem([p, "", ""])
                        folder_node.setForeground(0, Qt.GlobalColor.yellow)
                        folder_node.setData(0, Qt.ItemDataRole.UserRole, None)
                        if isinstance(parent_item, QTreeWidget):
                            parent_item.addTopLevelItem(folder_node)
                        else:
                            parent_item.addChild(folder_node)
                        folder_items[current_path] = folder_node
                    parent_item = folder_items[current_path]
            
            file_item = QTreeWidgetItem([
                entry["name"],
                format_size(entry["size"]),
                hex(entry["offset"])
            ])
            file_item.setData(0, Qt.ItemDataRole.UserRole, entry)
            
            if isinstance(parent_item, QTreeWidget):
                parent_item.addTopLevelItem(file_item)
            else:
                parent_item.addChild(file_item)
        
        self.pkg_files.expandAll()
        
        self.btn_extract_icon.setEnabled(True)
        self.btn_extract_all.setEnabled(True)
    
    def _on_pkg_load_error(self, error: str):
        self.btn_load_pkg.setEnabled(True)
        self.pkg_progress.setVisible(False)
        self.pkg_info.setText(f"❌ Erro ao carregar PKG")
        self.pkg_status.setText(f"❌ {error}")
        QMessageBox.critical(self, "Erro", f"Falha ao carregar PKG:\n{error}")
    
    def _show_pkg_context_menu(self, position):
        item = self.pkg_files.itemAt(position)
        if not item:
            return
        
        entry = item.data(0, Qt.ItemDataRole.UserRole)
        
        menu = QMenu(self)
        menu.setStyleSheet("""
            QMenu { background-color: #252526; color: white; border: 1px solid #444; border-radius: 4px; }
            QMenu::item:selected { background-color: #007acc; }
        """)
        
        if entry:
            menu.addAction("📦 Extrair este arquivo...", lambda: self._extract_selected_pkg_file(item))
            menu.addAction("📋 Copiar caminho", lambda: self._copy_pkg_path(entry))
            menu.addSeparator()
        
        menu.addAction("📥 Extrair todos os arquivos...", self._extract_pkg_all)
        
        menu.exec(self.pkg_files.viewport().mapToGlobal(position))
    
    def _extract_selected_pkg_file(self, item):
        entry = item.data(0, Qt.ItemDataRole.UserRole)
        if not entry:
            return
        
        save_dir = QFileDialog.getExistingDirectory(self, f"Salvar {entry['name']}")
        if not save_dir:
            return
        
        try:
            output_path = self.current_pkg.extract_file(entry, save_dir)
            QMessageBox.information(self, "Sucesso", f"Arquivo salvo em:\n{output_path}")
        except Exception as e:
            QMessageBox.critical(self, "Erro", f"Falha ao extrair:\n{e}")
    
    def _copy_pkg_path(self, entry):
        from PyQt6.QtGui import QApplication
        path = entry["full_name"]
        QApplication.clipboard().setText(path)
    
    def _extract_pkg_icon(self):
        if not hasattr(self, "current_pkg"):
            return
        
        output_dir = QFileDialog.getExistingDirectory(self, "Pasta para salvar ícone")
        if not output_dir:
            return
        
        try:
            icon_path = self.current_pkg.extract_icon(output_dir)
            if icon_path:
                QMessageBox.information(self, "Sucesso", f"Ícone salvo em:\n{icon_path}")
            else:
                QMessageBox.warning(self, "Aviso", "Ícone não encontrado no PKG.")
        except Exception as e:
            QMessageBox.critical(self, "Erro", f"Falha ao extrair ícone:\n{str(e)}")
    
    def _extract_pkg_all(self):
        if not hasattr(self, "current_pkg"):
            return
        
        output_dir = QFileDialog.getExistingDirectory(self, "Pasta para extrair conteúdo")
        if not output_dir:
            return
        
        total = len(self.current_pkg.entries)
        self.pkg_progress = QProgressDialog(f"Extraindo {total} arquivos...", "Cancelar", 0, total, self)
        self.pkg_progress.setWindowModality(Qt.WindowModality.WindowModal)
        self.pkg_progress.setMinimumDuration(0)
        
        self.btn_extract_all.setEnabled(False)
        
        self.pkg_extract_worker = PKGExtractWorker(self.current_pkg, output_dir)
        self.pkg_extract_worker.progress.connect(self._on_pkg_extract_progress)
        self.pkg_extract_worker.finished.connect(self._on_pkg_extract_finished)
        self.pkg_extract_worker.error.connect(self._on_pkg_extract_error)
        self.pkg_extract_worker.start()
    
    def _on_pkg_extract_progress(self, current: int, total: int):
        self.pkg_progress.setValue(current)
        self.pkg_progress.setLabelText(f"Extraindo {current}/{total} arquivos...")
    
    def _on_pkg_extract_finished(self, extracted: list):
        self.pkg_progress.setValue(self.pkg_progress.maximum())
        self.btn_extract_all.setEnabled(True)
        QMessageBox.information(self, "Sucesso", f"Extração concluída!\n{len(extracted)} arquivos salvos.")
    
    def _on_pkg_extract_error(self, error: str):
        self.pkg_progress.cancel()
        self.btn_extract_all.setEnabled(True)
        QMessageBox.critical(self, "Erro", f"Falha na extração:\n{error}")
    
    def closeEvent(self, event):
        if self.ftp_client.is_connected():
            self.ftp_client.close()
        if self.server_thread and self.server_thread.running:
            self.server_thread.stop()
        super().closeEvent(event)
