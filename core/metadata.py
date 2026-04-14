import struct
import os
from typing import Dict, Optional


def read_param_sfo(sfo_path: str) -> Dict:
    sfo_data = {}
    
    if not os.path.exists(sfo_path):
        return sfo_data
    
    try:
        with open(sfo_path, "rb") as f:
            magic = f.read(4)
            if magic != b"\x00PSF":
                return sfo_data
            
            f.seek(0x08)
            entries = struct.unpack("<I", f.read(4))[0]
            f.seek(0x14)
            
            for _ in range(entries):
                key_offset = struct.unpack("<I", f.read(4))[0]
                data_offset = struct.unpack("<I", f.read(4))[0]
                data_len = struct.unpack("<I", f.read(4))[0]
                max_len = struct.unpack("<I", f.read(4))[0]
                f.read(4)
                
                f.seek(0x14 + entries * 0x10 + key_offset)
                key = f.read(64).split(b"\x00")[0].decode("latin-1")
                
                f.seek(0x14 + entries * 0x10 + data_offset)
                value = f.read(data_len).split(b"\x00")[0].decode("latin-1", errors="ignore")
                
                sfo_data[key] = value
                
    except Exception as e:
        print(f"Erro ao ler SFO: {e}")
    
    return sfo_data


def read_system_cnf(cnf_path: str) -> Dict:
    cnf_data = {}
    
    if not os.path.exists(cnf_path):
        return cnf_data
    
    try:
        with open(cnf_path, "r", encoding="latin-1", errors="ignore") as f:
            for line in f:
                line = line.strip()
                if "=" in line:
                    key, value = line.split("=", 1)
                    cnf_data[key.strip()] = value.strip()
                    
        if "BOOT2" in cnf_data:
            boot_path = cnf_data["BOOT2"]
            if "cdfs" in boot_path:
                cnf_data["disc_type"] = "PS2 DVD"
            elif "host" in boot_path:
                cnf_data["disc_type"] = "PS2 CD"
                
    except Exception as e:
        print(f"Erro ao ler CNF: {e}")
    
    return cnf_data


def read_pkg_header(pkg_path: str) -> Dict:
    info = {
        "title": "",
        "title_id": "",
        "version": "",
        "content_id": ""
    }
    
    if not os.path.exists(pkg_path):
        return info
    
    try:
        with open(pkg_path, "rb") as f:
            f.seek(0x30)
            content_id = f.read(0x30).rstrip(b"\x00").decode("latin-1", errors="ignore")
            info["content_id"] = content_id
            
            if "pkg" in content_id.lower():
                info["title_id"] = content_id.split("-")[-1] if "-" in content_id else content_id
            
            f.seek(0x80)
            title_length = struct.unpack("<I", f.read(4))[0]
            
            if title_length > 0 and title_length < 256:
                f.seek(0x90)
                info["title"] = f.read(title_length * 2).decode("utf-16-le", errors="ignore").rstrip("\x00")
                
            f.seek(0x70)
            info["version"] = f.read(10).rstrip(b"\x00").decode("latin-1", errors="ignore")
            
    except Exception as e:
        print(f"Erro ao ler PKG: {e}")
    
    return info


def identify_iso(iso_path: str) -> Dict:
    info = {
        "title": os.path.splitext(os.path.basename(iso_path))[0],
        "game_id": "",
        "region": "",
        "disc_type": "PS3"
    }
    
    try:
        with open(iso_path, "rb") as f:
            f.seek(0x800)
            data = f.read(64)
            
            if b"PS3_VOLUME" in data:
                info["disc_type"] = "PS3"
            elif b"PLAYSTATION" in data[:32]:
                info["disc_type"] = "PS1"
            elif b"CD001" in data[0x00:0x800:0x10]:
                info["disc_type"] = "PS2"
                
    except:
        pass
    
    return info


def identify_archive(archive_path: str) -> Dict:
    ext = os.path.splitext(archive_path)[1].lower()
    
    info = {
        "title": os.path.splitext(os.path.basename(archive_path))[0],
        "contained_game": "",
        "archive_type": ext[1:]
    }
    
    if ext == ".zip":
        try:
            import zipfile
            with zipfile.ZipFile(archive_path, "r") as zf:
                for name in zf.namelist():
                    if "PS3_GAME" in name or name.endswith(".iso"):
                        info["contained_game"] = name
                        break
        except:
            pass
    
    return info


def format_size(size_bytes: int) -> str:
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if size_bytes < 1024.0:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.2f} PB"