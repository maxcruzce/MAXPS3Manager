import os
import re

def get_ps3_metadata(folder_path):
    ps3_game_dir = os.path.join(folder_path, "PS3_GAME")
    if not os.path.isdir(ps3_game_dir):
        return None

    meta = {
        "title": os.path.basename(folder_path),
        "id": "Desconhecido",
        "icon": os.path.join(ps3_game_dir, "ICON0.PNG")
    }

    sfo_path = os.path.join(ps3_game_dir, "PARAM.SFO")
    if os.path.exists(sfo_path):
        try:
            with open(sfo_path, "rb") as f:
                data = f.read()
                # Procura o ID (ex: BLES00123)
                match = re.search(rb'[A-Z]{4}\d{5}', data)
                if match:
                    meta["id"] = match.group().decode()
                
                # Tenta pegar o nome real do jogo dentro do SFO (Opcional)
                # Aqui simplificamos, mas o título da pasta já ajuda.
        except Exception:
            pass

    if not os.path.exists(meta["icon"]):
        meta["icon"] = None
        
    return meta