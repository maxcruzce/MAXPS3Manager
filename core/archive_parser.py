import zipfile
import re
import zlib
import tempfile
import os
from core.iso_parser import identify_iso

# Suporte opcional para 7z e RAR
try: import py7zr
except ImportError: py7zr = None
try: import rarfile
except ImportError: rarfile = None

def _identify_platform_from_listing(paths):
    """
    Identifica plataforma analisando a estrutura de pastas/arquivos dentro do compactado.
    Isso funciona melhor do que identificar por extensão quando o conteúdo é 'jogo em pasta'
    (ex.: PS3 JB folder dentro de ZIP/7z/RAR).
    """
    if not paths:
        return "Archive"

    # Normaliza para facilitar comparações
    norm = [p.replace("\\", "/").upper() for p in paths if p]
    joined = "\n".join(norm)

    # PS3 (JB folder): presença de PS3_GAME e/ou PARAM.SFO nessa árvore
    if "PS3_GAME/" in joined or "/PS3_GAME/" in joined or "PS3_GAME/PARAM.SFO" in joined:
        return "PlayStation 3"

    # PSP: estrutura típica
    if "PSP_GAME/" in joined or "/PSP_GAME/" in joined or "PSP_GAME/PARAM.SFO" in joined:
        return "PSP"

    # PS2/PS1: presença de SYSTEM.CNF costuma indicar disco de PS1/PS2 extraído
    if "SYSTEM.CNF" in joined:
        return "PlayStation 2"

    # Fallback: tenta reconhecer por extensões internas (iso/cso/rom etc.)
    for p in norm:
        plat = identify_iso(p.lower())
        if plat != "Outros":
            return plat

    return "Archive"

def archive_looks_like_game(paths):
    """Retorna True se o listing parece conter jogo (estrutura ou extensões conhecidas)."""
    if not paths:
        return False
    norm = [p.replace("\\", "/").upper() for p in paths if p]
    joined = "\n".join(norm)

    # Estruturas de jogo em pasta
    if "PS3_GAME/" in joined or "PSP_GAME/" in joined:
        return True
    if "SYSTEM.CNF" in joined:
        return True

    # Extensões comuns de jogos/roms dentro do compactado
    exts = (".ISO", ".CSO", ".CHD", ".PKG", ".N64", ".Z64", ".V64", ".NES", ".SFC", ".SMC", ".WBFS", ".NSP", ".XCI")
    for p in norm:
        if any(p.endswith(e) for e in exts):
            return True
    return False

def _extract_id_from_param_sfo(sfo_bytes):
    if not sfo_bytes:
        return "---"
    m = re.search(rb"[A-Z]{4}\d{5}", sfo_bytes.upper())
    if m:
        return m.group().decode()
    m = re.search(rb"[A-Z]{4}-\d{5}", sfo_bytes.upper())
    if m:
        return m.group().decode()
    return "---"

def _read_file_from_archive(file_path, internal_path_upper):
    """
    Lê um arquivo específico dentro de ZIP/7Z/RAR e retorna bytes, ou None.
    internal_path_upper deve ser algo como 'PS3_GAME/PARAM.SFO' (maiúsculo).
    """
    path_lower = file_path.lower()
    if path_lower.endswith(".zip"):
        with zipfile.ZipFile(file_path, "r") as z:
            for name in z.namelist():
                if name.replace("\\", "/").upper().endswith(internal_path_upper):
                    with z.open(name, "r") as fp:
                        return fp.read()
        return None

    if path_lower.endswith(".7z"):
        if not py7zr:
            return None
        with py7zr.SevenZipFile(file_path, mode="r") as z:
            target = None
            for fi in z.list():
                n = getattr(fi, "filename", None) or ""
                n_norm = n.replace("\\", "/").lstrip("./")
                if n_norm and n_norm.upper().endswith(internal_path_upper):
                    target = n
                    break
            if not target:
                return None
            # py7zr < 1.0 tinha z.read(); py7zr >= 1.0 removeu read/readall.
            if hasattr(z, "read"):
                data_map = z.read([target])
                obj = data_map.get(target)
                if obj is None:
                    obj = next(iter(data_map.values()), None)
                if obj is None:
                    return None
                return obj.read() if hasattr(obj, "read") else obj

            # Fallback: extrai para pasta temporária e lê do disco
            with tempfile.TemporaryDirectory() as td:
                try:
                    z.extract(targets=[target], path=td)
                except Exception:
                    return None
                extracted = os.path.normpath(os.path.join(td, target.replace("\\", os.sep).replace("/", os.sep)))
                if not os.path.isfile(extracted):
                    # tenta achar por basename (caso o py7zr normalize caminhos)
                    base = os.path.basename(target)
                    for root, _dirs, files in os.walk(td):
                        if base in files:
                            extracted = os.path.join(root, base)
                            break
                if os.path.isfile(extracted):
                    with open(extracted, "rb") as f:
                        return f.read()
                return None

    if path_lower.endswith(".rar"):
        if not rarfile:
            return None
        with rarfile.RarFile(file_path) as z:
            for info in z.infolist():
                n = info.filename
                if n and n.replace("\\", "/").upper().endswith(internal_path_upper):
                    with z.open(info) as fp:
                        return fp.read()
        return None

    return None

def get_archive_game_metadata(file_path):
    """
    Retorna (platform, id, icon_bytes) tentando ler metadados de jogos dentro do compactado.
    """
    # Detecta plataforma por estrutura (nunca deve quebrar o scan)
    try:
        plat, _content, _hash = get_archive_details(file_path)
    except Exception:
        plat = "Archive"
    icon_bytes = None
    game_id = "---"

    if plat == "PlayStation 3":
        sfo = _read_file_from_archive(file_path, "PS3_GAME/PARAM.SFO")
        if sfo:
            game_id = _extract_id_from_param_sfo(sfo)
        icon_bytes = _read_file_from_archive(file_path, "PS3_GAME/ICON0.PNG")
    elif plat == "PSP":
        sfo = _read_file_from_archive(file_path, "PSP_GAME/PARAM.SFO")
        if sfo:
            game_id = _extract_id_from_param_sfo(sfo)
        icon_bytes = _read_file_from_archive(file_path, "PSP_GAME/ICON0.PNG")

    return plat, game_id, icon_bytes

def pick_rom_member_from_listing(listing):
    """
    Escolhe um arquivo ROM interno baseado em extensão.
    Retorna o caminho interno (string) ou None.
    """
    if not listing:
        return None
    rom_exts = (".N64", ".Z64", ".V64", ".NES", ".SFC", ".SMC", ".GB", ".GBC", ".GBA")
    for p in listing:
        up = p.replace("\\", "/").upper()
        if up.endswith(rom_exts):
            return p
    return None

def try_get_member_crc_fast(archive_path, member_path):
    """
    Tenta obter CRC do membro usando metadados do compactador:
    - ZIP: ZipInfo.CRC
    - 7Z: file_info.crc (quando disponível)
    - RAR: info.CRC
    Retorna string hex CRC32 (8 chars) ou None.
    """
    if not member_path:
        return None
    ap = archive_path.lower()
    target_upper = member_path.replace("\\", "/").upper()

    if ap.endswith(".zip"):
        with zipfile.ZipFile(archive_path, "r") as z:
            for info in z.infolist():
                n = info.filename.replace("\\", "/").upper()
                if n == target_upper or n.endswith("/" + target_upper) or n.endswith(target_upper):
                    return f"{info.CRC & 0xFFFFFFFF:08X}"
        return None

    if ap.endswith(".7z"):
        if not py7zr:
            return None
        with py7zr.SevenZipFile(archive_path, mode="r") as z:
            for fi in z.list():
                n = (getattr(fi, "filename", None) or "").replace("\\", "/").lstrip("./").upper()
                if n == target_upper or n.endswith("/" + target_upper) or n.endswith(target_upper):
                    crc = getattr(fi, "crc", None)
                    if crc:
                        return f"{int(crc) & 0xFFFFFFFF:08X}"
        return None

    if ap.endswith(".rar"):
        if not rarfile:
            return None
        with rarfile.RarFile(archive_path) as z:
            for info in z.infolist():
                n = (info.filename or "").replace("\\", "/").upper()
                if n == target_upper or n.endswith("/" + target_upper) or n.endswith(target_upper):
                    h = info.CRC
                    if isinstance(h, str) and len(h) == 8:
                        return h.upper()
                    if isinstance(h, int):
                        return f"{h & 0xFFFFFFFF:08X}"
        return None

    return None

def crc32_member_from_archive(archive_path, member_path):
    """Fallback: lê o arquivo interno e calcula CRC32."""
    if not member_path:
        return None
    data = _read_file_from_archive(archive_path, member_path.replace("\\", "/").upper())
    if not data:
        return None
    crc = zlib.crc32(data) & 0xFFFFFFFF
    return f"{crc:08X}"

def get_archive_details(file_path):
    path_lower = file_path.lower()
    arquivos, hashes = [], []
    plataforma = "Archive"
    if path_lower.endswith(".zip"):
        try:
            with zipfile.ZipFile(file_path, "r") as z:
                for info in z.infolist():
                    arquivos.append(info.filename)
                    hashes.append(hex(info.CRC).upper()[2:].zfill(8))
        except zipfile.BadZipFile:
            # Erro, mas continua na plataforma "Archive" e deixa o tipo marcar o problema
            return "Archive", "ZIP (corrompido)", "ERR:ZIP_CORROMPIDO"
        except Exception as e:
            return "Archive", f"ZIP (erro: {type(e).__name__})", f"ERR:ZIP_{type(e).__name__}"

    elif path_lower.endswith(".7z"):
        if not py7zr:
            return "Archive", "7Z (sem suporte: instale py7zr)", "ERR:7Z_SEM_SUPORTE"
        try:
            with py7zr.SevenZipFile(file_path, mode="r") as z:
                for file_info in z.list():
                    arquivos.append(file_info.filename)
                    crc = getattr(file_info, "crc", None)
                    if crc:
                        hashes.append(hex(crc).upper()[2:].zfill(8))
        except Exception as e:
            # Muito comum: arquivo com senha/criptografado ou formato 7z inválido.
            return "Archive", f"7Z (erro: {type(e).__name__})", f"ERR:7Z_{type(e).__name__}"

    elif path_lower.endswith(".rar"):
        if not rarfile:
            return "Archive", "RAR (sem suporte: instale rarfile + unrar)", "ERR:RAR_SEM_SUPORTE"
        try:
            with rarfile.RarFile(file_path) as z:
                for info in z.infolist():
                    arquivos.append(info.filename)
                    h = info.CRC
                    hashes.append(h.upper() if isinstance(h, str) else hex(h).upper()[2:].zfill(8))
        except Exception as e:
            return "Archive", f"RAR (erro: {type(e).__name__})", f"ERR:RAR_{type(e).__name__}"

    plataforma = _identify_platform_from_listing(arquivos)

    return plataforma, "\n".join(arquivos), (hashes[0] if hashes else "---")