import os
import re
import hashlib
import shutil

def get_app_data_dir():
    """Diretório base do app (ex: AppData/GameManagerPro)."""
    appdata = os.environ.get("APPDATA", os.path.expanduser("~"))
    path = os.path.join(appdata, "GameManagerPro")
    os.makedirs(path, exist_ok=True)
    return path

def get_cache_dir():
    """
    Diretório para ícones em cache.
    Agora fica dentro da pasta do projeto, em 'cache/' ao lado de 'main.py',
    para facilitar visualizar/backup junto com o projeto.
    """
    try:
        # raiz do projeto = pasta acima de 'core'
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    except Exception:
        # fallback: cwd atual
        base = os.getcwd()
    path = os.path.join(base, "cache")
    os.makedirs(path, exist_ok=True)
    return path

def safe_icon_basename(game_id, fallback_path):
    """Nome seguro para arquivo de ícone no cache (sem extensão)."""
    if game_id and game_id != "---":
        # Remove caracteres inválidos em nome de arquivo Windows
        safe = re.sub(r'[<>:"/\\|?*]', "_", str(game_id)).strip()
        if safe:
            return safe
    return hashlib.md5(fallback_path.encode("utf-8", errors="replace")).hexdigest()[:16]

def get_size_format(b):
    if not b or b <= 0: return "0.00 B"
    for unit in ["", "K", "M", "G", "T"]:
        if b < 1024: return f"{b:.2f} {unit}B"
        b /= 1024
    return f"{b:.2f} PB"

def get_path_size(path):
    if os.path.isfile(path): return os.path.getsize(path)
    total = 0
    try:
        for root, dirs, files in os.walk(path):
            for f in files:
                fp = os.path.join(root, f)
                if not os.path.islink(fp): total += os.path.getsize(fp)
    except: return 0
    return total

def get_clean_pkg_name(filename):
    name = filename.upper()
    name = re.sub(r'(\.PKG)?\.666\d{2}$', '', name)
    name = re.sub(r'(\.PKG)?\.\d{3}$', '', name)
    name = re.sub(r'[\._-]PART\d+(\.PKG)?$', '', name)
    name = re.sub(r'\.PKG$', '', name)
    return name.strip()

def get_pkgview_path():
    """
    Retorna o caminho completo do pkgview.exe, se existir.
    Convenção: tools/pkgview.exe relativo à raiz do projeto (mesmo nível de main.py),
    ou qualquer pkgview.exe encontrado no PATH.
    """
    # 1) Caminho relativo padrão dentro do projeto
    try:
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        candidate = os.path.join(base, "tools", "pkgview.exe")
        if os.path.isfile(candidate):
            return candidate
    except Exception:
        pass

    # 2) Em último caso, procurar no PATH
    exe = shutil.which("pkgview.exe")
    if exe and os.path.isfile(exe):
        return exe
    return None

def get_psn_get_pkg_info_path():
    """
    Retorna o caminho do script PSN_get_pkg_info.py (windsurfer1122), se existir.
    Convenção: tools/PSN_get_pkg_info.py na raiz do projeto.
    """
    try:
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        candidate = os.path.join(base, "tools", "PSN_get_pkg_info.py")
        if os.path.isfile(candidate):
            return candidate
    except Exception:
        pass
    return None