import os
import re

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
IEND = b"IEND"

def _try_extract_png_from_buffer(buf, start, max_png_bytes=1_000_000):
    """
    Mesma abordagem usada no parser de PKG: anda pelos chunks do PNG até o IEND real.
    Retorna png_bytes ou None.
    """
    try:
        if start < 0 or start + 8 > len(buf):
            return None
        if buf[start:start+8] != PNG_SIGNATURE:
            return None
        off = start + 8
        while True:
            if off + 8 > len(buf):
                return None
            ln = int.from_bytes(buf[off:off+4], "big", signed=False)
            typ = buf[off+4:off+8]
            end = off + 12 + ln
            if ln < 0 or end > len(buf):
                return None
            if (end - start) > max_png_bytes:
                return None
            if typ == IEND:
                png = buf[start:end]
                if 200 <= len(png) <= max_png_bytes:
                    return png
                return None
            off = end
    except Exception:
        return None

def identify_iso(iso_path):
    """Identifica a plataforma baseada na extensão ou cabeçalho binário."""
    try:
        ext = os.path.splitext(iso_path)[1].lower()
        
        # Mapeamento por extensão
        retro_map = {
            '.n64': "Nintendo 64", '.z64': "Nintendo 64", '.v64': "Nintendo 64",
            '.nes': "Nintendo (NES)",
            '.sfc': "Super Nintendo", '.smc': "Super Nintendo",
            '.gb': "Game Boy", '.gbc': "Game Boy Color", '.gba': "Game Boy Advance",
            '.cso': "PSP",
            '.wbfs': "Wii"
        }
        if ext in retro_map:
            return retro_map[ext]
        
        if os.path.exists(iso_path) and os.path.isfile(iso_path):
            with open(iso_path, 'rb') as f:
                header = f.read(2 * 1024 * 1024).upper() # 2MB para garantir
                
                if b'PS3_GAME' in header or b'PS3_DISC' in header: return "PlayStation 3"
                if b'BOOT2 =' in header: return "PlayStation 2"
                if b'BOOT =' in header: return "PlayStation 1"
                if b'PSP_GAME' in header: return "PSP"
                if b'WII' in header or b'RVL' in header: return "Wii"
    except Exception as e:
        print(f"[ISO] Erro ao identificar {iso_path}: {e}")
    return "Outros"

def get_iso_serial(iso_path):
    """Extrai Serial via busca binária (PS1/PS2/PSP)."""
    try:
        with open(iso_path, 'rb') as f:
            chunk = f.read(5 * 1024 * 1024).upper() # 5MB para segurança
            match = re.search(b'([A-Z]{3,4})[-_](\d{3}\.\d{2}|\d{5})', chunk)
            if match:
                prefix = match.group(1).decode()
                num = match.group(2).decode().replace('.', '').replace('_', '').replace('-', '')
                return f"{prefix}-{num}"
    except: pass
    return "---"

def get_ps3_title_id(path):
    """Extrai TitleID de PS3 (ex: BLES12345) via busca binária."""
    try:
        with open(path, "rb") as f:
            chunk = f.read(20 * 1024 * 1024).upper()
        match = re.search(rb"[A-Z]{4}\d{5}", chunk)
        if match:
            return match.group().decode()
    except Exception:
        pass
    return "---"

def get_psp_ps3_icon(iso_path):
    """Busca o ícone ICON0.PNG dentro da ISO fazendo uma varredura mais profunda."""
    try:
        if iso_path.lower().endswith('.cso'):
            return None # CSO exige descompressão, busca binária não funciona.

        # Para ISOs de PSP, aproveitar o parser estruturado (pycdlib) primeiro.
        try:
            plat_hint = identify_iso(iso_path)
        except Exception:
            plat_hint = "Outros"
        if plat_hint == "PSP":
            try:
                from core.psp_parser import get_psp_metadata
                meta = get_psp_metadata(iso_path)
                if meta and meta.get("icon_data"):
                    return meta["icon_data"]
            except Exception:
                # Se falhar, continua com a varredura binária antiga
                pass

        # Fallback genérico: varredura streaming pelo PNG inteiro, semelhante ao usado em PKG.
        with open(iso_path, 'rb') as f:
            buf = b""
            scanned = 0
            chunk_size = 8 * 1024 * 1024
            max_scan_bytes = 1 * 1024 * 1024 * 1024  # até 1GB
            while scanned < max_scan_bytes:
                data = f.read(chunk_size)
                if not data:
                    break
                scanned += len(data)
                buf += data
                # Mantém um buffer com janela deslizante
                if len(buf) > 32 * 1024 * 1024:
                    buf = buf[-32 * 1024 * 1024:]

                search_from = 0
                while True:
                    start_png = buf.find(PNG_SIGNATURE, search_from)
                    if start_png == -1:
                        break
                    icon_data = _try_extract_png_from_buffer(buf, start_png, max_png_bytes=1_000_000)
                    if icon_data:
                        return icon_data
                    # Avança um pouco para evitar loop infinito caso assinatura parcial
                    search_from = start_png + 8
    except Exception as e:
        print(f"[ISO] Erro ao buscar ícone: {e}")
    return None