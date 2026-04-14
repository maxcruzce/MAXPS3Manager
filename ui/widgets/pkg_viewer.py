import os
import struct
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QTreeWidget, 
                             QTreeWidgetItem, QPushButton, QLabel, QMenu, 
                             QFileDialog, QMessageBox, QHeaderView, QProgressDialog)
from PyQt6.QtCore import Qt
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend

PKG_AES_KEY = bytes.fromhex("2E7B71D7C9C2A14EA308BD26BDDE859E")


class PKGReader:
    """Motor de leitura e descriptografia do PKG baseado na lógica do PkgView."""
    def __init__(self, path):
        self.path = path
        self.is_encrypted = False
        self.data_offset_header = 0
        self.entries = []
        self.parse()

    def decrypt_chunk(self, offset, data):
        """Descriptografa um bloco específico usando AES-CTR."""
        iv_int = offset // 16
        new_iv = iv_int.to_bytes(16, 'big')
        cipher = Cipher(algorithms.AES(PKG_AES_KEY), modes.CTR(new_iv), backend=default_backend())
        pad_len = offset % 16
        pad = b'\x00' * pad_len
        return cipher.decryptor().update(pad + data)[pad_len:]

    def parse(self):
        """Lê os metadados do PKG e lista todos os arquivos contidos."""
        with open(self.path, "rb") as f:
            magic = f.read(4)
            if magic != b"\x7fPKG":
                raise ValueError("O arquivo selecionado não é um PKG válido de PS3.")
            
            f.seek(0x14)
            entry_count = struct.unpack(">I", f.read(4))[0]
            f.seek(0x18)
            self.data_offset_header = struct.unpack(">I", f.read(4))[0]
            f.seek(0x20)
            table_offset = struct.unpack(">I", f.read(4))[0]
            f.seek(0x28)
            table_size = struct.unpack(">I", f.read(4))[0]

            if entry_count == 0 or table_size == 0:
                return

            f.seek(table_offset)
            table_data = f.read(table_size)

            if b"PARAM.SFO" in table_data or b"ICON0.PNG" in table_data:
                self.is_encrypted = False
                working_table = table_data
            else:
                self.is_encrypted = True
                working_table = self.decrypt_chunk(table_offset, table_data)

            for i in range(entry_count):
                start = i * 32
                if start + 32 > len(working_table): break
                n_off, n_sz, d_off, d_sz, flags, pad = struct.unpack(">IIQQII", working_table[start:start+32])
                
                rel_n_off = n_off - table_offset if n_off >= table_offset else n_off
                
                if rel_n_off >= 0 and rel_n_off + n_sz <= len(working_table):
                    name_bytes = working_table[rel_n_off : rel_n_off + n_sz]
                    name = name_bytes.decode("utf-8", errors="ignore").strip("\x00")
                    
                    abs_d_off = d_off
                    if abs_d_off < self.data_offset_header:
                        abs_d_off += self.data_offset_header
                        
                    self.entries.append({
                        "name": name,
                        "offset": abs_d_off,
                        "size": d_sz
                    })

    def extract_file(self, entry, output_dir):
        """Extrai um arquivo específico do PKG para o PC."""
        output_path = os.path.join(output_dir, entry["name"].replace("/", os.sep))
        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        with open(self.path, "rb") as f:
            chunk_size = 4 * 1024 * 1024
            remaining = entry["size"]
            current_offset = entry["offset"]
            
            with open(output_path, "wb") as out:
                while remaining > 0:
                    read_size = min(chunk_size, remaining)
                    data = f.read(read_size)
                    
                    if self.is_encrypted:
                        data = self.decrypt_chunk(current_offset, data)
                        
                    out.write(data)
                    remaining -= read_size
                    current_offset += read_size
        
        return output_path


class PKGViewerWindow(QDialog):
    def __init__(self, pkg_path, parent=None):
        super().__init__(parent)
        self.pkg_path = pkg_path
        self.reader = None
        self.setWindowTitle(f"PKG Viewer - {os.path.basename(pkg_path)}")
        self.resize(800, 500)
        
        self.setup_ui()
        self.load_pkg()

    def setup_ui(self):
        self.setStyleSheet("""
            QDialog { background-color: #1e1e1e; color: #cccccc; }
            QLabel { color: #cccccc; }
            QPushButton { background-color: #333; color: white; padding: 8px; border-radius: 4px; border: 1px solid #444; }
            QPushButton:hover { background-color: #444; }
            QTreeWidget { background-color: #1e1e1e; color: #cccccc; border: 1px solid #333; }
            QHeaderView::section { background-color: #2d2d2d; color: white; padding: 4px; border: 1px solid #333; }
            QTreeWidget::item:selected { background-color: #007acc; }
        """)
        
        layout = QVBoxLayout(self)
        
        self.lbl_info = QLabel("Carregando estrutura...")
        self.lbl_info.setStyleSheet("font-weight: bold; color: #00aaff;")
        layout.addWidget(self.lbl_info)
        
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Nome do Arquivo", "Tamanho", "Offset (Pos)"])
        self.tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.show_context_menu)
        layout.addWidget(self.tree)
        
        hbox = QHBoxLayout()
        btn_extract_all = QPushButton("📥 Extrair Todo o Conteúdo")
        btn_extract_all.clicked.connect(self.extract_all)
        btn_close = QPushButton("Fechar")
        btn_close.clicked.connect(self.close)
        
        hbox.addWidget(btn_extract_all)
        hbox.addStretch()
        hbox.addWidget(btn_close)
        layout.addLayout(hbox)

    def format_size(self, size_in_bytes):
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size_in_bytes < 1024.0:
                return f"{size_in_bytes:.2f} {unit}"
            size_in_bytes /= 1024.0
        return f"{size_in_bytes:.2f} TB"

    def load_pkg(self):
        try:
            self.reader = PKGReader(self.pkg_path)
            enc_status = "Criptografado (Retail)" if self.reader.is_encrypted else "Aberto (Debug)"
            self.lbl_info.setText(f"Tipo: {enc_status} | Total de Arquivos: {len(self.reader.entries)}")
            
            for entry in self.reader.entries:
                item = QTreeWidgetItem(self.tree)
                item.setText(0, entry["name"])
                item.setText(1, self.format_size(entry["size"]))
                item.setText(2, hex(entry["offset"]))
                item.setData(0, Qt.ItemDataRole.UserRole, entry)
                
        except Exception as e:
            QMessageBox.critical(self, "Erro", f"Falha ao ler o arquivo PKG:\n{str(e)}")
            self.close()

    def show_context_menu(self, position):
        item = self.tree.itemAt(position)
        if not item: return
        
        menu = QMenu()
        menu.setStyleSheet("QMenu { background-color: #252526; color: white; border: 1px solid #444; }")
        
        action_extract = menu.addAction("📦 Extrair este arquivo...")
        action = menu.exec(self.tree.viewport().mapToGlobal(position))
        
        if action == action_extract:
            self.extract_selected(item)

    def extract_selected(self, item):
        entry = item.data(0, Qt.ItemDataRole.UserRole)
        save_dir = QFileDialog.getExistingDirectory(self, f"Selecione onde salvar {entry['name']}")
        
        if save_dir:
            try:
                self.reader.extract_file(entry, save_dir)
                QMessageBox.information(self, "Sucesso", f"Arquivo salvo em:\n{save_dir}")
            except Exception as e:
                QMessageBox.critical(self, "Erro", f"Falha na extração:\n{str(e)}")

    def extract_all(self):
        save_dir = QFileDialog.getExistingDirectory(self, "Selecione a pasta para extrair o PKG completo")
        if save_dir:
            progress = QProgressDialog("Extraindo arquivos...", "Cancelar", 0, len(self.reader.entries), self)
            progress.setWindowModality(Qt.WindowModality.WindowModal)
            
            try:
                for i, entry in enumerate(self.reader.entries):
                    progress.setValue(i)
                    if progress.wasCanceled():
                        break
                    self.reader.extract_file(entry, save_dir)
                progress.setValue(len(self.reader.entries))
                QMessageBox.information(self, "Sucesso", "Extração completa finalizada!")
            except Exception as e:
                QMessageBox.critical(self, "Erro", f"Falha durante a extração:\n{str(e)}")