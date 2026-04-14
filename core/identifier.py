import requests
import xml.etree.ElementTree as ET

def fetch_game_title_from_id(game_id):
    """Busca o nome oficial do jogo nos servidores da Sony usando o ID."""
    if not game_id or game_id in ["Desconhecido", "---"]:
        return None

    # URL de metadados da PlayStation Network
    url = f"https://a0.ww.np.dl.playstation.net/tpl/np/{game_id}/{game_id}-ver.xml"
    
    try:
        # Timeout curto de 2 segundos para não travar o scanner
        response = requests.get(url, timeout=2)
        if response.status_code == 200:
            root = ET.fromstring(response.content)
            title_element = root.find(".//title")
            if title_element is not None:
                # Remove quebras de linha e espaços extras
                return title_element.text.replace('\n', ' ').strip()
    except:
        pass

    return None