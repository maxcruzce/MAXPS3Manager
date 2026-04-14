import os
import xml.etree.ElementTree as ET


def iter_nointro_dat_entries(dat_path):
    """
    Parser simples para DATs No-Intro (Logiqx XML).
    Yield dicts: {system, rom_name, size, crc, md5, sha1}
    """
    system = os.path.splitext(os.path.basename(dat_path))[0]
    try:
        # iterparse para não estourar RAM em DAT grande
        ctx = ET.iterparse(dat_path, events=("start", "end"))
        _, root = next(ctx)
        for ev, el in ctx:
            if ev == "end" and el.tag.lower().endswith("header"):
                name_el = el.find("name")
                if name_el is not None and name_el.text:
                    system = name_el.text.strip()
            if ev == "end" and el.tag.lower().endswith("rom"):
                attrs = el.attrib or {}
                yield {
                    "system": system,
                    "rom_name": attrs.get("name") or "",
                    "size": attrs.get("size") or "",
                    "crc": (attrs.get("crc") or "").upper(),
                    "md5": (attrs.get("md5") or "").lower(),
                    "sha1": (attrs.get("sha1") or "").lower(),
                }
                el.clear()
        root.clear()
    except Exception:
        return

