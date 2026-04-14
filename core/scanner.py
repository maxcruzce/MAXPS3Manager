import os
import re
from core.iso_parser import identify_iso, get_iso_serial, get_psp_ps3_icon, get_ps3_title_id
from core.pkg_parser import get_pkg_metadata
from core.ps3_parser import get_ps3_metadata
from core.utils import get_size_format, get_path_size, get_clean_pkg_name, get_cache_dir, safe_icon_basename
from core.archive_parser import get_archive_details, get_archive_game_metadata, archive_looks_like_game
from core.psp_parser import get_psp_metadata as get_psp_metadata_iso

# Mapeamento para filtro por plataforma no diálogo
PLATFORM_ALIAS = {
    "PlayStation 3": ["PlayStation 3", "PS3"],
    "PlayStation 4": ["PlayStation 4", "PS4"],
    "PlayStation 2": ["PlayStation 2", "PS2"],
    "PlayStation 1": ["PlayStation 1", "PS1"],
}

def _platform_matches_filter(platform_detected, platform_filter):
    """Verifica se a plataforma detectada corresponde ao filtro selecionado."""
    if not platform_filter or platform_filter == "Todos":
        return True
    # Compactados podem vir como "Arc (PlayStation 3)"
    check = platform_detected
    if check.startswith("Arc ("):
        check = check[5:-1].strip()
    aliases = PLATFORM_ALIAS.get(platform_filter, [platform_filter])
    return check in aliases or check == platform_filter

DEFAULT_IGNORE_DIRS = {
    # Emuladores/caches (comuns e inúteis para importação)
    "SAVES", "SAVE", "CACHE", "CACHES", "TEMP", "TMP", "__PYTHONCACHE__",
    "NODE_MODULES", ".GIT", ".SVN",
}

def _should_ignore_dir(dir_name, full_path, ignore_dirs):
    dn = (dir_name or "").strip().upper()
    if not dn:
        return False
    if dn in ignore_dirs:
        return True
    # Ignora pastas ocultas comuns
    if dn.startswith("."):
        return True
    # Alguns caminhos são enormes e não são jogos (ex.: memstick do PPSSPP)
    p = full_path.replace("\\", "/").upper()
    if "/PPSSPP/MEMSTICK/" in p:
        return True
    return False

def scan_folder_iter(
    root_path,
    platform_target="Todos",
    find_folders=True,
    find_pkgs=True,
    find_isos=True,
    ignore_dirs=None,
    ignore_zero_size=True,
    require_game_in_archive=True,
    status_cb=None,
    should_stop=None,
):
    """
    Scanner em streaming: yield dicts de jogos conforme encontra.
    - status_cb(msg: str): chamado com status/arquivo atual
    - should_stop(): retorna True para cancelar
    """
    consolidado_pkg = {}
    cache_dir = get_cache_dir()
    ext_suportadas = ('.iso', '.cso', '.chd', '.n64', '.z64', '.v64', '.nes', '.sfc', '.smc', '.wbfs', '.nsp', '.xci')
    ext_ignorar = ('.png', '.jpg', '.jpeg', '.txt', '.xls', '.xlsx', '.ini', '.db')
    ignore_dirs = set(d.upper() for d in (ignore_dirs or DEFAULT_IGNORE_DIRS))

    for root, dirs, files in os.walk(root_path):
        if should_stop and should_stop():
            return
        # Prune de pastas para acelerar
        try:
            dirs[:] = [d for d in dirs if not _should_ignore_dir(d, os.path.join(root, d), ignore_dirs)]
        except Exception:
            pass

        # --- 1. PASTAS JB (PS3) ---
        if find_folders and "PS3_GAME" in [d.upper() for d in dirs]:
            if status_cb:
                status_cb(f"Analisando JB PS3: {root}")
            meta = get_ps3_metadata(root)
            icon_jb = os.path.abspath(os.path.join(root, "PS3_GAME", "ICON0.PNG"))
            
            if meta and _platform_matches_filter("PlayStation 3", platform_target):
                raw = get_path_size(root)
                meta.update({
                    'path': root, 'format': "FOLDER", 'raw_size': raw,
                    'size': get_size_format(raw), 'platform': "PlayStation 3",
                    'id': meta.get('id', '---'),
                    'icon_path': icon_jb if os.path.exists(icon_jb) else None,
                    'content': ""
                })
                yield meta
            dirs[:] = []
            continue

        for file in files:
            if file.lower().endswith(ext_ignorar): continue
            
            full_path = os.path.join(root, file)
            file_lower = file.lower()
            if should_stop and should_stop():
                return
            if status_cb:
                status_cb(f"Lendo: {full_path}")
            try:
                size = os.path.getsize(full_path)
            except (FileNotFoundError, OSError):
                # Em discos/atalhos/junções, o caminho pode "sumir" durante o walk
                continue
            if ignore_zero_size and size == 0:
                continue

            # --- 2. COMPACTADOS ---
            if file_lower.endswith(('.zip', '.7z', '.rar')):
                try:
                    plat, nomes, hash_crc = get_archive_details(full_path)
                except Exception as e:
                    plat, nomes, hash_crc = "Archive", f"Erro ao ler compactado: {type(e).__name__}", "ERR:ARCHIVE_EXCEPTION"

                # Se o compactado não contém nada que pareça jogo, ignora para não perder tempo
                if require_game_in_archive:
                    listing = [x for x in (nomes or "").splitlines() if x.strip()]
                    if not archive_looks_like_game(listing):
                        continue

                # Se não bate com filtro do usuário, ignora
                if not _platform_matches_filter(plat, platform_target):
                    continue

                # Tenta extrair metadados internos (nunca deve quebrar o scan)
                arc_plat, arc_id, arc_icon = plat, "---", None
                try:
                    arc_plat, arc_id, arc_icon = get_archive_game_metadata(full_path)
                except Exception:
                    pass

                game_id = arc_id if arc_id and arc_id != "---" else hash_crc
                icon_path = None
                if arc_icon:
                    base = safe_icon_basename(game_id, full_path)
                    p = os.path.abspath(os.path.join(cache_dir, f"{base}.png"))
                    try:
                        with open(p, "wb") as f:
                            f.write(arc_icon)
                        icon_path = p
                    except Exception:
                        icon_path = None

                is_err = str(hash_crc).startswith("ERR:") or str(plat).startswith(("ZIP (", "7Z (", "RAR ("))
                yield {
                    'title': file,
                    'content': nomes,
                    'id': game_id,
                    'platform': arc_plat if arc_plat else plat,
                    'format': f"{file_lower.split('.')[-1].upper()} [{'ERR' if is_err else 'ARC'}]",
                    'raw_size': size,
                    'size': get_size_format(size),
                    'path': full_path,
                    'icon_path': icon_path
                }

            # --- 3. FORMATOS DIRETOS (ISO/CSO/ROM) ---
            elif find_isos and file_lower.endswith(ext_suportadas):
                plat = identify_iso(full_path)
                if file_lower.endswith(('.n64', '.z64', '.v64')): plat = "Nintendo 64"

                if not _platform_matches_filter(plat, platform_target):
                    continue

                game = {
                    'title': file, 'id': '---', 'platform': plat,
                    'format': file_lower.split('.')[-1].upper(),
                    'raw_size': size, 'size': get_size_format(size),
                    'path': full_path, 'icon_path': None, 'content': ""
                }
                if plat == "PSP":
                    # ID: sempre tentar get_iso_serial (busca binária); para .iso tentar também pycdlib
                    game["id"] = get_iso_serial(full_path)
                    icon_data = None
                    if file_lower.endswith(".iso"):
                        try:
                            psp_meta = get_psp_metadata_iso(full_path)
                            if psp_meta.get("id") and psp_meta["id"] != "---":
                                game["id"] = psp_meta["id"]
                            if psp_meta.get("title"):
                                game["title"] = psp_meta["title"]
                            icon_data = psp_meta.get("icon_data")
                        except Exception:
                            pass
                    if not icon_data:
                        icon_data = get_psp_ps3_icon(full_path)
                    if icon_data and len(icon_data) >= 100:
                        base = safe_icon_basename(game["id"], full_path)
                        p = os.path.abspath(os.path.join(cache_dir, f"{base}.png"))
                        try:
                            with open(p, "wb") as f:
                                f.write(icon_data)
                            game["icon_path"] = p
                        except Exception:
                            pass
                elif plat == "PlayStation 3":
                    # PS3 usa TitleID (BLES/BLUS/BCES/NPUB etc.)
                    game["id"] = get_ps3_title_id(full_path)
                    if game["id"] == "---":
                        game["id"] = get_iso_serial(full_path)
                    icon_data = get_psp_ps3_icon(full_path)
                    if icon_data:
                        base = safe_icon_basename(game["id"], full_path)
                        p = os.path.abspath(os.path.join(cache_dir, f"{base}.png"))
                        try:
                            with open(p, "wb") as f:
                                f.write(icon_data)
                            game["icon_path"] = p
                        except Exception:
                            pass
                elif plat in ["PlayStation 2", "PlayStation 1"]:
                    game["id"] = get_iso_serial(full_path)

                yield game

            # --- 4. PKGs ---
            elif find_pkgs and re.search(r'\.(pkg|666\d{2}|\d{3})$|part\d+\.pkg$', file_lower):
                nome_limpo = get_clean_pkg_name(file)
                chave = os.path.join(root, nome_limpo)
                if _platform_matches_filter("PlayStation 3", platform_target):
                    if status_cb:
                        status_cb(f"Analisando PKG: {full_path}")
                    if chave not in consolidado_pkg:
                        m = get_pkg_metadata(full_path, cache_dir)
                        consolidado_pkg[chave] = {
                            'title': m['title'] if m else nome_limpo,
                            'id': m['id'] if m else "---",
                            'platform': "PlayStation 3", 'format': "PKG",
                            'raw_size': 0, 'path': full_path,
                            'icon_path': m['icon'] if m else None, 'count': 0,
                            'content': ""
                        }
                    consolidado_pkg[chave]['raw_size'] += size
                    consolidado_pkg[chave]['count'] += 1

    # Emite PKGs consolidados no final
    for c in consolidado_pkg:
        if should_stop and should_stop():
            return
        item = consolidado_pkg[c]
        item['size'] = get_size_format(item['raw_size'])
        if item['count'] > 1: item['format'] = f"PKG ({item['count']} partes)"
        item.pop('count')
        yield item

def scan_folder_recursively(root_path, platform_target="Todos", find_folders=True, find_pkgs=True, find_isos=True):
    """Compat: retorna lista completa (modo antigo)."""
    return list(scan_folder_iter(
        root_path,
        platform_target=platform_target,
        find_folders=find_folders,
        find_pkgs=find_pkgs,
        find_isos=find_isos,
    ))