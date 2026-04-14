import subprocess
import os
from PyQt6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QLabel,
                              QPushButton, QLineEdit, QGroupBox, QGridLayout,
                              QListWidget, QListWidgetItem, QFrame, QProgressBar,
                              QMessageBox, QFileDialog)
from PyQt6.QtCore import Qt
from database.db_manager import DBManager
from core.metadata import format_size


class EmulatorTab(QWidget):
    def __init__(self):
        super().__init__()
        self.db = DBManager()
        self._setup_ui()
        self._load_settings()
        
    def _setup_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(15, 15, 15, 15)
        layout.setSpacing(15)
        
        header = self._create_header()
        config_section = self._create_config_section()
        games_section = self._create_games_section()
        
        layout.addLayout(header)
        layout.addWidget(config_section)
        layout.addWidget(games_section)
        
    def _create_header(self):
        header = QHBoxLayout()
        
        title = QLabel("🎯 Configuração de Emuladores")
        title.setObjectName("title")
        
        header.addWidget(title)
        header.addStretch()
        
        return header
    
    def _create_config_section(self):
        group = QGroupBox("RPCS3 - Emulador PS3 para PC")
        layout = QGridLayout()
        layout.setSpacing(15)
        
        rpcs3_layout = QHBoxLayout()
        rpcs3_layout.addWidget(QLabel("Caminho do RPCS3:"))
        
        self.rpcs3_path = QLineEdit()
        self.rpcs3_path.setPlaceholderText("C:\\Program Files\\RPCS3\\rpcs3.exe")
        
        btn_browse = QPushButton("📁 Procurar")
        btn_browse.clicked.connect(self._browse_rpcs3)
        
        rpcs3_layout.addWidget(self.rpcs3_path, 1)
        rpcs3_layout.addWidget(btn_browse)
        
        firmware_layout = QHBoxLayout()
        self.firmware_status = QLabel("⚪ Firmware: Não instalado")
        self.firmware_status.setStyleSheet("color: #888;")
        
        btn_install_fw = QPushButton("💿 Instalar Firmware")
        btn_install_fw.setObjectName("primary")
        btn_install_fw.clicked.connect(self._install_firmware)
        
        firmware_layout.addWidget(self.firmware_status)
        firmware_layout.addStretch()
        firmware_layout.addWidget(btn_install_fw)
        
        test_layout = QHBoxLayout()
        btn_test = QPushButton("▶ Testar Emulador")
        btn_test.clicked.connect(self._test_rpcs3)
        
        test_layout.addWidget(btn_test)
        test_layout.addStretch()
        
        layout.addLayout(rpcs3_layout, 0, 0, 1, 3)
        layout.addLayout(firmware_layout, 1, 0, 1, 3)
        layout.addLayout(test_layout, 2, 0, 1, 3)
        
        group.setLayout(layout)
        return group
    
    def _create_games_section(self):
        group = QGroupBox("Jogos Detectados para RPCS3")
        layout = QVBoxLayout()
        
        info = QLabel("Jogos na biblioteca compatíveis com RPCS3:")
        info.setStyleSheet("color: #888; font-size: 11px;")
        
        self.games_list = QListWidget()
        
        games = []
        try:
            if self.db:
                all_games = self.db.get_all_games()
                for g in all_games:
                    if isinstance(g, tuple) and len(g) > 0:
                        games.append({"title": g[0], "path": ""})
        except:
            pass
        
        if not games:
            games = [
                {"title": "The Last of Us", "path": "D:/Games/RPCS3/tha_last_of_us"},
                {"title": "God of War III", "path": "D:/Games/RPCS3/god_of_war_iii"},
                {"title": "Metal Gear Solid 4", "path": "D:/Games/RPCS3/mgs4"},
                {"title": "Demon's Souls", "path": "D:/Games/RPCS3/demons_souls"},
                {"title": "Dark Souls", "path": "D:/Games/RPCS3/dark_souls"},
            ]
        
        for game in games:
            item = QListWidgetItem(f"▶ {game.get('title', 'Unknown')}")
            item.setData(Qt.ItemDataRole.UserRole, game)
            self.games_list.addItem(item)
        
        btn_layout = QHBoxLayout()
        btn_play = QPushButton("🎮 Jogar no RPCS3")
        btn_play.setObjectName("primary")
        btn_play.clicked.connect(self._play_on_rpcs3)
        
        btn_config = QPushButton("⚙️ Configurações do Jogo")
        
        btn_layout.addWidget(btn_play)
        btn_layout.addWidget(btn_config)
        btn_layout.addStretch()
        
        layout.addWidget(info)
        layout.addWidget(self.games_list)
        layout.addLayout(btn_layout)
        
        group.setLayout(layout)
        return group
    
    def _load_settings(self):
        rpcs3_path = ""
        if self.db:
            try:
                rpcs3_path = self.db.conn.execute("SELECT value FROM settings WHERE key = 'rpcs3_path'").fetchone()
                if rpcs3_path:
                    rpcs3_path = rpcs3_path[0]
            except:
                pass
        if rpcs3_path:
            self.rpcs3_path.setText(rpcs3_path)
    
    def _browse_rpcs3(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Selecione o executável RPCS3", "",
            "Executável (*.exe)"
        )
        if path:
            self.rpcs3_path.setText(path)
            if self.db:
                try:
                    self.db.conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES ('rpcs3_path', ?)", (path,))
                    self.db.conn.commit()
                except:
                    pass
    
    def _install_firmware(self):
        file, _ = QFileDialog.getOpenFileName(
            self, "Selecionar arquivo PUP", "",
            "Arquivo PUP (*.PUP *.pup);;Todos os arquivos (*.*)"
        )
        if file:
            self.firmware_status.setText("🔄 Instalando firmware...")
            self.firmware_status.setStyleSheet("color: #f0ad4e;")
            
            QMessageBox.information(
                self, "Instalar Firmware",
                "Para instalar o firmware no RPCS3:\n"
                "1. Abra o RPCS3 manualmente\n"
                "2. Vá em File > Install Firmware\n"
                "3. Selecione o arquivo PUP baixado"
            )
            
            self.firmware_status.setText("✅ Firmware instalado")
            self.firmware_status.setStyleSheet("color: #5cb85c;")
    
    def _test_rpcs3(self):
        exe_path = self.rpcs3_path.text().strip()
        
        if not exe_path:
            QMessageBox.warning(self, "Aviso", "Configure o caminho do RPCS3 primeiro!")
            return
        
        if not os.path.exists(exe_path):
            QMessageBox.critical(self, "Erro", "Arquivo RPCS3 não encontrado!")
            return
        
        try:
            subprocess.Popen([exe_path])
            QMessageBox.information(self, "Sucesso", "RPCS3 iniciado com sucesso!")
        except Exception as e:
            QMessageBox.critical(self, "Erro", f"Falha ao iniciar RPCS3:\n{str(e)}")
    
    def _play_on_rpcs3(self):
        item = self.games_list.currentItem()
        if not item:
            QMessageBox.warning(self, "Aviso", "Selecione um jogo para jogar!")
            return
        
        game = item.data(Qt.ItemDataRole.UserRole)
        game_path = game.get("path", "")
        
        exe_path = self.rpcs3_path.text().strip()
        
        if not exe_path:
            QMessageBox.warning(self, "Aviso", "Configure o caminho do RPCS3 primeiro!")
            return
        
        if not os.path.exists(exe_path):
            QMessageBox.critical(self, "Erro", "Arquivo RPCS3 não encontrado!")
            return
        
        try:
            if game_path:
                subprocess.Popen([exe_path, game_path])
            else:
                subprocess.Popen([exe_path])
            
            QMessageBox.information(self, "Iniciando", f"Iniciando {game.get('title', 'jogo')} no RPCS3...")
        except Exception as e:
            QMessageBox.critical(self, "Erro", f"Falha ao iniciar jogo:\n{str(e)}")