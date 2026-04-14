import pycdlib
import io
import os
import re

def _find_icon0_in_psp_game(iso: pycdlib.PyCdlib):
    """
    Procura por ICON0.* dentro de /PSP_GAME, independente de versão ou case.
    Retorna bytes ou None.
    """
    try:
        children = []
        # Lista entradas da pasta PSP_GAME (root do diretório de jogo de PSP)
        iso.list_children(iso_path="/PSP_GAME", func=children.append)
        # children recebe objetos com .file_identifier()
        for rec in children:
            name = rec.file_identifier().decode(errors="ignore")
            upper = name.upper()
            if "ICON0" in upper and upper.endswith(".PNG;1") or upper.endswith(".PNG;2"):
                buf = io.BytesIO()
                iso.get_file_from_iso_fp(buf, iso_path="/PSP_GAME/" + name)
                data = buf.getvalue()
                if data:
                    return data
    except Exception:
        return None
    return None

def get_psp_metadata(iso_path):
    """Extrai Serial, Título e Ícone de uma ISO de PSP."""
    iso = pycdlib.PyCdlib()
    metadata = {
        'id': '---',
        'title': os.path.basename(iso_path),
        'icon_data': None
    }
    
    try:
        iso.open(iso_path)
        
        # 1. Tentar ler o PARAM.SFO para pegar o Título e ID real
        try:
            sfo_file = io.BytesIO()
            iso.get_file_from_iso_fp(sfo_file, iso_path='/PSP_GAME/PARAM.SFO;1')
            sfo_data = sfo_file.getvalue()
            
            # Busca bruta pelo Serial (Ex: ULUS-12345)
            serial_match = re.search(b'[A-Z]{4}-\d{5}', sfo_data)
            if serial_match:
                metadata['id'] = serial_match.group().decode()
        except Exception:
            pass

        # 2. Extrair o ICON0.PNG (tentativa direta)
        try:
            icon_file = io.BytesIO()
            iso.get_file_from_iso_fp(icon_file, iso_path='/PSP_GAME/ICON0.PNG;1')
            data = icon_file.getvalue()
            if data:
                metadata['icon_data'] = data
        except Exception:
            pass

        # 3. Se ainda não achou, faz uma busca genérica por ICON0.* em /PSP_GAME
        if not metadata['icon_data']:
            data = _find_icon0_in_psp_game(iso)
            if data:
                metadata['icon_data'] = data

        iso.close()
    except Exception as e:
        print(f"Erro ao ler ISO de PSP {iso_path}: {e}")
        
    return metadata