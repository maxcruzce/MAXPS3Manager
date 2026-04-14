import zlib


def crc32_file(path, chunk_size=1024 * 1024, should_stop=None):
    """
    Calcula CRC32 (No-Intro usa CRC32). Retorna string hex em maiúsculo (8 chars).
    """
    crc = 0
    with open(path, "rb") as f:
        while True:
            if should_stop and should_stop():
                return None
            data = f.read(chunk_size)
            if not data:
                break
            crc = zlib.crc32(data, crc)
    return f"{crc & 0xFFFFFFFF:08X}"

