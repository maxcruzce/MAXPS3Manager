import os
import xml.etree.ElementTree as ET


def iter_nointro_xml_export_entries(xml_path):
    """
    Parser para o XML "DB Export" (como o exemplo do usuário).
    Yield: {system, game_name, region, extension, crc32, source_file}
    """
    system = os.path.splitext(os.path.basename(xml_path))[0]
    current_game_name = None
    current_region = None
    try:
        ctx = ET.iterparse(xml_path, events=("start", "end"))
        _, root = next(ctx)
        for ev, el in ctx:
            tag = el.tag.lower()
            if ev == "start" and tag.endswith("game"):
                current_game_name = el.attrib.get("name")
                current_region = None
            if ev == "end" and tag.endswith("archive"):
                # pega a região do <archive ... region="..."> (se existir)
                if el.attrib.get("region"):
                    current_region = el.attrib.get("region")
            if ev == "end" and tag.endswith("file"):
                crc = el.attrib.get("crc32") or el.attrib.get("crc") or ""
                crc = crc.strip().upper()
                if crc:
                    yield {
                        "system": system,
                        "game_name": current_game_name or "",
                        "region": current_region or "",
                        "extension": (el.attrib.get("extension") or "").lower(),
                        "crc32": crc,
                        "source_file": xml_path,
                    }
                el.clear()
        root.clear()
    except Exception:
        return

