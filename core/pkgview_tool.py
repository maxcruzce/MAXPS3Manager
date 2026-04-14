import os
import struct
import logging
import sys
import hashlib
from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QHBoxLayout, QTreeWidget, 
                             QTreeWidgetItem, QPushButton, QLabel, QMenu, 
                             QFileDialog, QMessageBox, QHeaderView, QApplication,
                             QProgressDialog)
from PyQt6.QtCore import Qt, QThread, pyqtSignal
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend

logging.basicConfig(level=logging.DEBUG, format='[PKGVIEW] %(message)s')
logger = logging.getLogger(__name__)

PS3_AES_KEY = bytes.fromhex("2E7B71D7C9C2A14EA308BD26BDDE859E")
PSP_AES_KEY = bytes.fromhex("07F2C6828290B52C338170E6B2C33D82")


class PKGLoadWorker(QThread):
    progress = pyqtSignal(str)
    finished = pyqtSignal(object)
    error = pyqtSignal(str)
    
    def __init__(self, pkg_path: str):
        super().__init__()
        self.pkg_path = pkg_path
    
    def run(self):
        try:
            self.progress.emit("Analisando cabeçalho...")
            pkg = PKGFile(self.pkg_path)
            self.finished.emit(pkg)
        except Exception as e:
            self.error.emit(str(e))


class PKGExtractWorker(QThread):
    progress = pyqtSignal(int, int)
    finished = pyqtSignal(list)
    error = pyqtSignal(str)
    
    def __init__(self, pkg_file, output_dir: str):
        super().__init__()
        self.pkg_file = pkg_file
        self.output_dir = output_dir
        self.extracted = []
    
    def run(self):
        try:
            total = len(self.pkg_file.entries)
            for i, entry in enumerate(self.pkg_file.entries):
                self.progress.emit(i + 1, total)
                out_path = self.pkg_file.extract_file(entry, self.output_dir)
                self.extracted.append(out_path)
            self.finished.emit(self.extracted)
        except Exception as e:
            self.error.emit(str(e))


class PKGFile:
    def __init__(self, path: str):
        self.path = path
        self.header = {}
        self.entries = []
        self._load()

    def _init_key(self):
        h = self.header
        if h["type"] == 1:
            key = bytearray(64)
            for i in range(8):
                key[i] = h["qa_digest"][i]
                key[i + 8] = h["qa_digest"][i]
                key[i + 16] = h["qa_digest"][i + 8]
                key[i + 24] = h["qa_digest"][i + 8]
            self.header["key"] = key
        else:
            self.header["key"] = bytearray(h["pkg_key"])

    def _increment_key(self, key):
        for pos in range(len(key) - 1, -1, -1):
            if key[pos] == 0xFF:
                key[pos] = 0
            else:
                key[pos] += 1
                return True
        return False

    def _decrypt_data(self, data: bytes, absolute_offset: int, enc_type: int = None) -> bytes:
        if not data: return b""
        
        if enc_type is None:
            enc_type = self.header.get("type", 1)
            
        if enc_type == 0x90000000:
            enc_type = 0x80000002
        elif self.header.get("type") != 1 and enc_type == 0xFFFFFFFF:
            enc_type = 0x80000001
        else:
            enc_type = self.header.get("type", 1)

        block_num = absolute_offset // 16
        pad_len = absolute_offset % 16
        
        if enc_type in (0x80000001, 0x80000002, 0xFFFFFFFF, 0x80000003):
            aes_key = PS3_AES_KEY if enc_type != 0x80000002 else PSP_AES_KEY
            initial_iv_int = int.from_bytes(self.header["pkg_key"], 'big')
            current_iv_int = initial_iv_int + block_num
            current_iv = current_iv_int.to_bytes(16, 'big')
            
            cipher = Cipher(algorithms.AES(aes_key), modes.CTR(current_iv), backend=default_backend())
            pad = b'\x00' * pad_len
            return cipher.decryptor().update(pad + data)[pad_len:]
            
        else:
            key = bytearray(self.header["key"])
            
            if block_num > 0:
                key_int = int.from_bytes(key, 'big')
                key_int += block_num
                key = bytearray(key_int.to_bytes(64, 'big'))
                
            total_len = pad_len + len(data)
            num_blocks = (total_len + 15) // 16
            
            keystream = bytearray()
            for _ in range(num_blocks):
                keystream += hashlib.sha1(bytes(key)).digest()[:16]
                for pos in range(63, -1, -1):
                    if key[pos] == 0xFF:
                        key[pos] = 0
                    else:
                        key[pos] += 1
                        break
                        
            keystream = keystream[pad_len:pad_len+len(data)]
            
            d_int = int.from_bytes(data, sys.byteorder)
            k_int = int.from_bytes(keystream, sys.byteorder)
            return (d_int ^ k_int).to_bytes(len(data), sys.byteorder)

    def _load(self):
        with open(self.path, "rb") as f:
            magic = f.read(4)
            if magic != b"\x7fPKG":
                raise ValueError("Arquivo não é um PKG válido de PS3")

            self.header = {
                "type": struct.unpack(">I", f.read(4))[0],
                "hdr_size": struct.unpack(">I", f.read(4))[0],
                "unk1": struct.unpack(">I", f.read(4))[0],
                "sec2_offset": struct.unpack(">I", f.read(4))[0],
                "num_files": struct.unpack(">I", f.read(4))[0],
                "filesize": struct.unpack(">Q", f.read(8))[0],
                "data_offset": struct.unpack(">Q", f.read(8))[0],
                "size_data": struct.unpack(">Q", f.read(8))[0],
                "name": f.read(48).decode("latin-1", errors="ignore").rstrip("\x00"),
                "qa_digest": f.read(16),
                "pkg_key": f.read(16),
            }
            
            logger.info(f"[_LOAD] Type: {hex(self.header['type'])}, num_files: {self.header['num_files']}")
            logger.info(f"[_LOAD] sec2_offset: {hex(self.header['sec2_offset'])}, unk1: {self.header['unk1']}")
            
            self._init_key()
            sec2 = self.header["sec2_offset"]
            
            f.seek(sec2)
            meta_size = 32 * self.header["unk1"]
            buf = f.read(meta_size)
            
            first_uint = struct.unpack(">I", buf[0:4])[0]
            real_sec2 = sec2
            
            logger.info(f"[_LOAD] unk1={self.header['unk1']}, first_uint={hex(first_uint)}")
            
            if first_uint != 1 and first_uint != self.header["unk1"]:
                logger.info(f"[_LOAD] Metadados criptografados. Descriptografando {meta_size} bytes...")
                buf = self._decrypt_data(buf, sec2, self.header["type"])
                first_uint = struct.unpack(">I", buf[0:4])[0]
                logger.info(f"[_LOAD] Apos decrypt, first_uint = {hex(first_uint)}")
            
            if first_uint == 1 or first_uint == self.header["unk1"]:
                logger.info(f"[_LOAD] Processando {self.header['unk1']} metadados...")
                
                for i in range(self.header["unk1"]):
                    m_type, m_size, m_data = struct.unpack(">IIQ", buf[i*16:i*16+16])
                    logger.info(f"[META] Tipo: {hex(m_type)} | Size: {m_size} | Valor: {hex(m_data)}")
                    
                    if m_type == 0x0D:
                        real_sec2 = m_data
                        logger.info(f"[_LOAD] *** TABELA REAL em: {hex(real_sec2)} ***")
                    elif m_type in (0x03, 0x04, 0x07, 0x08):
                        logger.info(f"[_LOAD] Possible table offset: {hex(m_type)} = {hex(m_data)}")
            
            is_enc = self._is_table_encrypted(buf) if real_sec2 == sec2 else True
            self.is_encrypted = is_enc
            logger.info(f"[_LOAD] Criptografado: {is_enc}")
            
            f.seek(real_sec2)
            buf = f.read(32)
            
            if is_enc:
                buf = self._decrypt_data(buf, real_sec2, self.header["type"])
            
            table_size = struct.unpack(">Q", buf[8:16])[0]
            logger.info(f"[_LOAD] Table size: {table_size}")
            
            f.seek(real_sec2)
            read_size = (table_size + 15) // 16 * 16
            buf = f.read(read_size)
            
            if is_enc:
                buf_dec = self._decrypt_data(buf, real_sec2, self.header["type"])
            else:
                buf_dec = buf
            
            if self.header["type"] == 0x80000002 and is_enc:
                buf2_dec = self._decrypt_data(buf, real_sec2, 0x80000001)
            else:
                buf2_dec = buf_dec
                
            offset = self.header["num_files"] * 32
            
            for i in range(self.header["num_files"]):
                if i * 32 + 32 > len(buf_dec):
                    break
                    
                name_off, name_sz, data_off, data_sz, flags, pad = struct.unpack(">IIQQII", buf_dec[i*32:i*32+32])
                
                if name_sz == 0 or name_sz > 512:
                    continue
                if data_sz == 0 or data_sz > 0x100000000:
                    continue
                
                abs_name_off = offset + name_off
                if abs_name_off + name_sz > len(buf_dec):
                    continue
                
                name_bytes = buf_dec[abs_name_off:abs_name_off + name_sz]
                full_name = name_bytes.decode("utf-8", errors="ignore").rstrip("\x00").replace("/", "\\")
                
                folder = ""
                fname = full_name
                last_slash = full_name.rfind("\\")
                if last_slash > 0:
                    folder = full_name[:last_slash]
                    fname = full_name[last_slash + 1:]
                
                abs_data_off = self.header["data_offset"] + data_off
                
                self.entries.append({
                    "full_name": full_name,
                    "folder": folder,
                    "name": fname,
                    "offset": abs_data_off,
                    "size": data_sz
                })
                
                offset += name_sz
                while offset % 16 != 0:
                    offset += 1

        logger.info(f"[_LOAD] PKG carregado com {len(self.entries)} arquivos.")

    def _is_table_encrypted(self, data: bytes) -> bool:
        test_patterns = [b"PARAM.SFO", b"ICON0.PNG", b"TROPDIR", b"USRDIR"]
        for pattern in test_patterns:
            if pattern in data:
                return False
        return True

    def extract_file(self, entry, output_dir: str):
        clean_name = entry["name"].replace("\x01", "").replace("\x00", "")
        clean_folder = entry["folder"].replace("\x01", "").replace("\x00", "")
        
        output_path = os.path.join(output_dir, clean_folder, clean_name)
        os.makedirs(os.path.dirname(output_path), exist_ok=True)

        with open(self.path, "rb") as f:
            f.seek(entry["offset"])
            chunk_size = 4 * 1024 * 1024
            remaining = entry["size"]
            current_offset = entry["offset"]
            
            with open(output_path, "wb") as out:
                while remaining > 0:
                    read_size = min(chunk_size, remaining)
                    data = f.read(read_size)
                    
                    if self.is_encrypted:
                        data = self._decrypt_data(data, current_offset)
                    
                    out.write(data)
                    remaining -= read_size
                    current_offset += read_size
                    
        return output_path

    def get_info(self):
        return {
            "name": self.header.get("name", ""),
            "type": self.header.get("type", 0),
            "files": self.header.get("num_files", 0),
            "size": self.header.get("filesize", 0),
            "data_offset": self.header.get("data_offset", 0),
        }


class PKGViewerWindow(QDialog):
    def __init__(self, pkg_path, parent=None):
        super().__init__(parent)
        self.pkg_path = pkg_path
        self.pkg_file = None
        self.load_worker = None
        self.extract_worker = None
        
        self.setWindowTitle(f"PKG Viewer - {os.path.basename(pkg_path)}")
        self.resize(850, 550)
        self.setup_ui()
        self.load_pkg()

    def setup_ui(self):
        layout = QVBoxLayout(self)
        
        self.lbl_info = QLabel("Aguardando inicialização...")
        self.lbl_info.setStyleSheet("font-weight: bold; color: #00aaff;")
        layout.addWidget(self.lbl_info)
        
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Estrutura / Nome", "Tamanho", "Offset"])
        self.tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.show_context_menu)
        
        self.tree.setStyleSheet("""
            QTreeWidget { background-color: #1e1e1e; color: #cccccc; border: 1px solid #333; }
            QHeaderView::section { background-color: #2d2d2d; color: white; padding: 4px; border: 1px solid #333; }
            QTreeWidget::item:selected { background-color: #007acc; }
        """)
        layout.addWidget(self.tree)
        
        hbox = QHBoxLayout()
        btn_extract_all = QPushButton("📥 Extrair Todo o PKG")
        btn_extract_all.clicked.connect(self.extract_all)
        btn_close = QPushButton("Fechar")
        btn_close.clicked.connect(self.close)
        
        hbox.addWidget(btn_extract_all)
        hbox.addStretch()
        hbox.addWidget(btn_close)
        layout.addLayout(hbox)

    def format_size(self, size_in_bytes):
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size_in_bytes < 1024.0: return f"{size_in_bytes:.2f} {unit}"
            size_in_bytes /= 1024.0
        return f"{size_in_bytes:.2f} TB"

    def load_pkg(self):
        self.lbl_info.setText("🔄 Carregando metadados do PKG...")
        self.tree.setEnabled(False)
        
        self.load_worker = PKGLoadWorker(self.pkg_path)
        self.load_worker.progress.connect(lambda msg: self.lbl_info.setText(f"🔄 {msg}"))
        self.load_worker.finished.connect(self._on_load_finished)
        self.load_worker.error.connect(self._on_load_error)
        self.load_worker.start()

    def _on_load_finished(self, pkg):
        self.pkg_file = pkg
        self.tree.setEnabled(True)
        
        self.lbl_info.setText(f"✓ Leitura Concluída | Arquivos: {len(self.pkg_file.entries)}")
        
        folder_items = {}
        for entry in self.pkg_file.entries:
            parent_item = self.tree
            
            if entry["folder"]:
                paths = entry["folder"].split("\\")
                current_path = ""
                for p in paths:
                    current_path = os.path.join(current_path, p) if current_path else p
                    if current_path not in folder_items:
                        folder_node = QTreeWidgetItem([p, "", ""])
                        folder_node.setForeground(0, Qt.GlobalColor.yellow)
                        if isinstance(parent_item, QTreeWidget):
                            parent_item.addTopLevelItem(folder_node)
                        else:
                            parent_item.addChild(folder_node)
                        folder_items[current_path] = folder_node
                    parent_item = folder_items[current_path]
            
            file_item = QTreeWidgetItem([entry["name"], self.format_size(entry["size"]), hex(entry["offset"])])
            file_item.setData(0, Qt.ItemDataRole.UserRole, entry)
            
            if isinstance(parent_item, QTreeWidget):
                parent_item.addTopLevelItem(file_item)
            else:
                parent_item.addChild(file_item)
                
        self.tree.expandAll()

    def _on_load_error(self, error: str):
        self.tree.setEnabled(True)
        QMessageBox.critical(self, "Erro de Leitura", f"Falha: {error}")
        self.close()

    def show_context_menu(self, position):
        item = self.tree.itemAt(position)
        if not item or not item.data(0, Qt.ItemDataRole.UserRole): return
            
        menu = QMenu()
        menu.setStyleSheet("QMenu { background-color: #252526; color: white; border: 1px solid #444; }")
        action = menu.addAction("📦 Extrair este arquivo...")
        
        if menu.exec(self.tree.viewport().mapToGlobal(position)) == action:
            self.extract_selected(item)

    def extract_selected(self, item):
        entry = item.data(0, Qt.ItemDataRole.UserRole)
        save_dir = QFileDialog.getExistingDirectory(self, f"Salvar {entry['name']}")
        
        if save_dir:
            try:
                out_path = self.pkg_file.extract_file(entry, save_dir)
                QMessageBox.information(self, "Sucesso", f"Salvo em:\n{out_path}")
            except Exception as e:
                QMessageBox.critical(self, "Erro", str(e))

    def extract_all(self):
        if not self.pkg_file: return
            
        save_dir = QFileDialog.getExistingDirectory(self, "Selecionar Pasta de Extração")
        if not save_dir: return
        
        total = len(self.pkg_file.entries)
        self.progress = QProgressDialog(f"Extraindo {total} arquivos...", "Cancelar", 0, total, self)
        self.progress.setWindowModality(Qt.WindowModality.WindowModal)
        self.progress.setMinimumDuration(0)
        self.progress.setValue(0)
        
        self.extract_worker = PKGExtractWorker(self.pkg_file, save_dir)
        self.extract_worker.progress.connect(self._on_extract_progress)
        self.extract_worker.finished.connect(self._on_extract_finished)
        self.extract_worker.error.connect(self._on_extract_error)
        self.extract_worker.start()

    def _on_extract_progress(self, current: int, total: int):
        self.progress.setValue(current)
        self.progress.setLabelText(f"Extraindo {current}/{total} arquivos...")

    def _on_extract_finished(self, extracted: list):
        self.progress.setValue(self.progress.maximum())
        QMessageBox.information(self, "Sucesso", f"PKG extraído!\n{len(extracted)} arquivos salvos.")

    def _on_extract_error(self, error: str):
        self.progress.cancel()
        QMessageBox.critical(self, "Erro", f"Falha na extração:\n{error}")

    def closeEvent(self, event):
        if self.load_worker and self.load_worker.isRunning(): self.load_worker.terminate()
        if self.extract_worker and self.extract_worker.isRunning(): self.extract_worker.terminate()
        super().closeEvent(event)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    TEST_PKG = "E:/Arquivos/Games/PS3/PS2 Classics/Need for Speed Underground 2 - by Easy [PS2 Classics] [SLUS21065].pkg" 
    if os.path.exists(TEST_PKG):
        viewer = PKGViewerWindow(TEST_PKG)
        viewer.exec()
