import os
import re
import struct
import sys
import subprocess
import shutil
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.backends import default_backend

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
IEND = b"IEND"

PKG_AES_KEY = bytes.fromhex("2E7B71D7C9C2A14EA308BD26BDDE859E")

def decrypt_pkg_chunk(offset, data):
    """
    O 'Pulo do Gato' do PkgView: Calcula o bloco exato do AES-CTR baseado no offset absoluto.
    Permite ler o meio do arquivo sem precisar descriptografar tudo desde o início.
    """
    iv_int = offset // 16
    new_iv = iv_int.to_bytes(16, 'big')
    cipher = Cipher(algorithms.AES(PKG_AES_KEY), modes.CTR(new_iv), backend=default_backend())
    decryptor = cipher.decryptor()
    
    pad_len = offset % 16
    pad = b'\x00' * pad_len
    return decryptor.update(pad + data)[pad_len:]


def extract_pkg_icon_pkgview_style(pkg_path, game_id, cache_dir):
    """
    Extrai ícone cirurgicamente (100% Nativo Python).
    Agora lida corretamente com PKGs Retail (Criptografados) e Debug (Abertos).
    """
    try:
        with open(pkg_path, "rb") as f:
            magic = f.read(4)
            if magic != b"\x7fPKG":
                print(f"[PkgView] Magic invalido: {magic}")
                return None
            
            f.seek(0x14)
            entry_count = struct.unpack(">I", f.read(4))[0]
            f.seek(0x18)
            data_offset_header = struct.unpack(">I", f.read(4))[0]
            f.seek(0x20)
            table_offset = struct.unpack(">I", f.read(4))[0]
            f.seek(0x28)
            table_size = struct.unpack(">I", f.read(4))[0]
            
            print(f"[PkgView] TableOffset: {table_offset}, Size: {table_size}, Entries: {entry_count}")
            
            if entry_count == 0 or table_size == 0:
                return None
            
            f.seek(table_offset)
            table_data = f.read(table_size)
            
            working_table = None
            is_encrypted = False
            
            if b"ICON0.PNG" in table_data:
                working_table = table_data
            else:
                table_data_dec = decrypt_pkg_chunk(table_offset, table_data)
                if b"ICON0.PNG" in table_data_dec:
                    working_table = table_data_dec
                    is_encrypted = True
            
            if not working_table:
                print(f"[PkgView] ICON0.PNG nao listado nos metadados deste PKG.")
                return None
                
            print(f"[PkgView] Tabela Criptografada? {'Sim (Retail)' if is_encrypted else 'Nao (Debug)'}")
            
            icon_off = None
            icon_sz = None
            
            for i in range(entry_count):
                start = i * 32
                if start + 32 > len(working_table): 
                    break
                
                n_off, n_sz, d_off, d_sz, flags, pad = struct.unpack(">IIQQII", working_table[start:start+32])
                
                rel_n_off = n_off - table_offset if n_off >= table_offset else n_off
                
                if rel_n_off >= 0 and rel_n_off + n_sz <= len(working_table):
                    name_bytes = working_table[rel_n_off : rel_n_off + n_sz]
                    name = name_bytes.decode("utf-8", errors="ignore").strip("\x00")
                    
                    if name.upper() == "ICON0.PNG":
                        icon_off = d_off
                        icon_sz = d_sz
                        
                        if icon_off < data_offset_header:
                            icon_off += data_offset_header
                            
                        print(f"[PkgView] ICON0.PNG Encontrado! Offset Absoluto: {icon_off}, Size: {icon_sz}")
                        break
            
            if icon_off is None or icon_sz is None:
                print(f"[PkgView] Falha ao extrair ponteiros do ICON0.PNG.")
                return None
            
            f.seek(icon_off)
            icon_data = f.read(icon_sz)
            
            if is_encrypted:
                icon_data = decrypt_pkg_chunk(icon_off, icon_data)
            
            icon_path = os.path.join(cache_dir, f"{game_id}.png")
            os.makedirs(cache_dir, exist_ok=True)
            
            with open(icon_path, "wb") as out:
                out.write(icon_data)
                
            print(f"[PkgView] SUCESSO! Icone extraido em milissegundos: {icon_path}")
            return icon_path
            
    except Exception as e:
        print(f"[PkgView] Erro Critico: {e}")
        return None

def _try_extract_png_from_buffer(buf, start, max_png_bytes=2 * 1024 * 1024):
    """
    Tenta extrair um PNG completo a partir de `start` (onde deve estar a assinatura).
    Retorna (png_bytes, end_offset) ou (None, None) se incompleto/inválido.
    """
    try:
        if start < 0 or start + 8 > len(buf):
            return None, None
        if buf[start : start + 8] != PNG_SIGNATURE:
            return None, None

        off = start + 8
        # PNG = assinatura + sequência de chunks: len(4) type(4) data(len) crc(4)
        while True:
            if off + 8 > len(buf):
                return None, None
            ln = int.from_bytes(buf[off : off + 4], "big", signed=False)
            typ = buf[off + 4 : off + 8]
            if ln > max_png_bytes:
                return None, None
            end = off + 12 + ln
            if end > len(buf):
                return None, None
            if (end - start) > max_png_bytes:
                return None, None
            if typ == IEND:
                png = buf[start:end]
                if len(png) >= 512:
                    return png, end
                return None, None
            off = end
    except Exception:
        return None, None

def _parse_png_ihdr_dimensions(png_bytes):
    """
    Retorna (w, h) se conseguir ler IHDR; senão None.
    PNG: assinatura(8) + length(4) + type(4) + IHDR data começa logo após.
    """
    try:
        if not png_bytes or len(png_bytes) < 24:
            return None
        if png_bytes[:8] != PNG_SIGNATURE:
            return None
        # Procura pelo chunk IHDR
        # Estrutura: len(4) type(4) data(len) crc(4)
        off = 8
        while off + 12 <= len(png_bytes):
            ln = int.from_bytes(png_bytes[off:off+4], "big", signed=False)
            typ = png_bytes[off+4:off+8]
            if typ == b"IHDR" and off + 8 + ln <= len(png_bytes) and ln >= 8:
                data = png_bytes[off+8:off+8+ln]
                w = int.from_bytes(data[0:4], "big", signed=False)
                h = int.from_bytes(data[4:8], "big", signed=False)
                return (w, h)
            off = off + 12 + ln
    except Exception:
        return None
    return None

def _score_png_as_icon(png_bytes):
    """
    Heurística simples para escolher o melhor PNG candidato a ICON0.
    """
    if not png_bytes:
        return -1
    size = len(png_bytes)
    if size < 512 or size > 2 * 1024 * 1024:
        return -1
    score = 0
    dims = _parse_png_ihdr_dimensions(png_bytes)
    if dims:
        w, h = dims
        # Ícones PS3: frequentemente 320x176 (ICON0) e às vezes 512x512
        if (w, h) == (320, 176):
            score += 100
        if (w, h) == (512, 512):
            score += 60
        if 128 <= w <= 1024 and 128 <= h <= 1024:
            score += 10
    # Preferir PNGs "de ícone" (tamanho típico 5KB–600KB)
    if 5_000 <= size <= 600 * 1024:
        score += 20
    # Penaliza arquivos enormes
    if size > 900 * 1024:
        score -= 10
    return score

def _extract_pngs_streaming(file_path, max_scan_bytes=300 * 1024 * 1024, max_png_bytes=2 * 1024 * 1024):
    """
    Varre o arquivo em streaming e extrai múltiplos PNGs candidatos sem carregar tudo em memória.
    Retorna lista de bytes (limitada).
    """
    pngs = []
    try:
        with open(file_path, "rb") as f:
            buf = b""
            scanned = 0
            chunk_size = 4 * 1024 * 1024
            while scanned < max_scan_bytes:
                data = f.read(chunk_size)
                if not data:
                    break
                scanned += len(data)
                buf += data
                # Mantém buffer com limite (para procurar assinatura e finalizar PNG)
                if len(buf) > (max_png_bytes + 8 * 1024 * 1024):
                    buf = buf[-(max_png_bytes + 8 * 1024 * 1024):]

                search_from = 0
                while True:
                    start = buf.find(PNG_SIGNATURE, search_from)
                    if start == -1:
                        break
                    candidate, end_off = _try_extract_png_from_buffer(buf, start, max_png_bytes=max_png_bytes)
                    if candidate:
                        pngs.append(candidate)
                        if len(pngs) >= 15:
                            return pngs
                        search_from = max(end_off, start + 8)
                        continue
                    # precisa de mais dados (ou era falso positivo); avança um pouco pra evitar loop
                    search_from = start + 8
    except Exception:
        return pngs
    return pngs

def _extract_first_png_from_file(file_path, max_size=600 * 1024):
    """Fallback: procura primeira assinatura PNG no arquivo e extrai até IEND."""
    try:
        with open(file_path, "rb") as f:
            chunk = f.read(50 * 1024 * 1024)
        start = chunk.find(PNG_SIGNATURE)
        if start == -1:
            return None
        img_data, _end_off = _try_extract_png_from_buffer(chunk, start, max_png_bytes=max_size)
        if img_data and 1024 <= len(img_data) <= max_size:
            return img_data
    except Exception:
        pass
    return None

def _extract_icon0_by_name(pkg_path, max_scan_bytes=400 * 1024 * 1024):
    """
    Fallback específico: procura pela string 'ICON0.PNG' no PKG e tenta
    extrair um PNG completo logo após essa região.
    Útil para PKGs em que o ícone está em arquivos nomeados, mas os metadados
    não apontam diretamente para o blob PNG.
    """
    try:
        with open(pkg_path, "rb") as f:
            buf = b""
            scanned = 0
            chunk_size = 8 * 1024 * 1024
            name_bytes = b"ICON0.PNG"
            while scanned < max_scan_bytes:
                data = f.read(chunk_size)
                if not data:
                    break
                scanned += len(data)
                buf += data
                if len(buf) > 64 * 1024 * 1024:
                    buf = buf[-64 * 1024 * 1024:]

                search_from = 0
                while True:
                    pos = buf.find(name_bytes, search_from)
                    if pos == -1:
                        break
                    # A partir do nome, procura por assinatura PNG um pouco adiante
                    window_start = max(0, pos - 4096)
                    for look_start in range(pos, min(pos + 512 * 1024, len(buf)), 64):
                        s = buf.find(PNG_SIGNATURE, look_start)
                        if s == -1:
                            break
                        png, _end = _try_extract_png_from_buffer(
                            buf, s, max_png_bytes=2 * 1024 * 1024
                        )
                        if png and 1024 <= len(png) <= 2 * 1024 * 1024:
                            return png
                    search_from = pos + len(name_bytes)
    except Exception:
        return None
    return None

def _extract_icon_with_psn_get_pkg_info(pkg_path, out_png_path, cache_dir, game_id):
    """
    Fallback para PKGs criptografados: usa PSN_get_pkg_info.py (se existir em tools/)
    para extrair apenas ICON0.PNG e salvar no cache.
    Retorna True se conseguiu.
    """
    try:
        from core.utils import get_psn_get_pkg_info_path
        tool = get_psn_get_pkg_info_path()
        if not tool or not os.path.isfile(tool):
            return False

        tmp_dir = os.path.join(cache_dir, f"_psn_get_{game_id}")
        os.makedirs(tmp_dir, exist_ok=True)

        # Extrair apenas ICON0.PNG (case-insensitive, em qualquer subdir)
        # OBS: PSN_get_pkg_info.py precisa de dependências (pycryptodomex etc.)
        cmd = [
            sys.executable,
            tool,
            "--content",
            tmp_dir,
            "--pathpattern",
            r"ICON0\.PNG$",
            "--overwrite",
            "--quiet",
            "3",
            "--debug",
            "0",
            "--",
            pkg_path,
        ]
        print(f"[PKG] Executando PSN_get_pkg_info fallback: {' '.join(cmd)}")
        p = subprocess.run(cmd, capture_output=True, text=True)
        if p.returncode != 0:
            print(f"[PKG] PSN_get_pkg_info falhou (code={p.returncode}).")
            if p.stdout:
                print("[PKG] stdout:", p.stdout[-2000:])
            if p.stderr:
                print("[PKG] stderr:", p.stderr[-2000:])
            return False

        # Procurar ICON0.PNG extraído
        icon_candidate = None
        for root2, _dirs2, files2 in os.walk(tmp_dir):
            for fn in files2:
                if fn.upper() == "ICON0.PNG":
                    icon_candidate = os.path.join(root2, fn)
                    break
            if icon_candidate:
                break
        if not icon_candidate or not os.path.isfile(icon_candidate):
            print("[PKG] PSN_get_pkg_info rodou, mas ICON0.PNG não foi encontrado no output.")
            return False

        os.makedirs(os.path.dirname(out_png_path), exist_ok=True)
        shutil.copyfile(icon_candidate, out_png_path)
        print(f"[PKG] ICON0.PNG extraído via PSN_get_pkg_info e salvo em: {out_png_path}")
        return True
    except Exception as e:
        print(f"[PKG] Erro no fallback PSN_get_pkg_info: {e}")
        return False

def _iter_pkg_metadata_png_candidates(f, metadata_ptr, metadata_count, file_size, endian):
    """
    Itera entradas de metadados e retorna PNGs encontrados.
    endian: ">" (big) ou "<" (little)
    """
    candidates = []
    try:
        if not metadata_ptr or metadata_ptr < 0 or metadata_ptr >= file_size:
            return candidates
        if metadata_count <= 0 or metadata_count > 200_000:
            return candidates
        f.seek(metadata_ptr)
        for _ in range(metadata_count):
            raw = f.read(16)
            if len(raw) < 16:
                break
            m_type, m_size, m_offset, _unk = struct.unpack(f"{endian}IIII", raw)

            if m_size <= 0 or m_size > 2 * 1024 * 1024:
                continue
            if m_offset <= 0 or m_offset >= file_size:
                continue
            if m_offset + m_size > file_size:
                continue

            pos = f.tell()
            try:
                f.seek(m_offset)
                blob = f.read(m_size)
            finally:
                f.seek(pos)

            # Alguns PKGs colocam PNG dentro do blob com padding; tenta achar assinatura.
            start = blob.find(PNG_SIGNATURE)
            if start == -1:
                continue
            png, _end = _try_extract_png_from_buffer(blob, start, max_png_bytes=min(len(blob) - start, 2 * 1024 * 1024))
            if png:
                candidates.append(png)
                if len(candidates) >= 25:
                    break
    except Exception:
        return candidates
    return candidates

def get_pkg_metadata(pkg_path, cache_dir=None):
    """
    Extrai ID e ícone diretamente do cabeçalho binário do PKG (PS3/PS4).
    Usa tabela de metadados e, se não achar ícone, fallback por varredura PNG.
    """
    if cache_dir is None:
        from core.utils import get_cache_dir
        cache_dir = get_cache_dir()
    os.makedirs(cache_dir, exist_ok=True)

    try:
        print(f"[PKG] === Iniciando análise de PKG ===")
        print(f"[PKG] Arquivo: {pkg_path}")
        with open(pkg_path, "rb") as f:
            if f.read(4) != b"\x7fPKG":
                print("[PKG] Assinatura inválida (não é \\x7fPKG). Abortando.")
                return None
            file_size = os.path.getsize(pkg_path)
            print(f"[PKG] Tamanho: {file_size} bytes")

            f.seek(0x30)
            content_id = f.read(48).decode("utf-8", errors="ignore").strip("\x00")
            game_id = "Desconhecido"
            if "-" in content_id:
                part = content_id.split("-")[1]
                game_id = re.sub(r"[^\w\-]", "", part.split("_")[0]) or "Desconhecido"
            print(f"[PKG] ContentID bruto: {content_id!r} -> game_id inicial: {game_id}")
            if not game_id or game_id == "Desconhecido":
                # Fallback: procurar TitleID no binário (muito comum em PKG de PS3)
                try:
                    f.seek(0)
                    chunk = f.read(10 * 1024 * 1024).upper()
                    m = re.search(rb"[A-Z]{4}\d{5}", chunk)
                    if m:
                        game_id = m.group().decode()
                        print(f"[PKG] TitleID encontrado no binário: {game_id}")
                except Exception:
                    pass

            icon_path = os.path.abspath(os.path.join(cache_dir, f"{game_id}.png"))
            if os.path.exists(icon_path):
                print(f"[PKG] Ícone já existe no cache: {icon_path}")
                return {"title": os.path.basename(pkg_path), "id": game_id, "icon": icon_path, "format": "PKG"}

            icon_data = None
            # Tenta ler ponteiro/contagem de metadados em big e little endian (há variações).
            f.seek(0x0C)
            hdr8 = f.read(8)
            ptr_be, cnt_be = struct.unpack(">II", hdr8)
            ptr_le, cnt_le = struct.unpack("<II", hdr8)
            print(f"[PKG] Header meta (BE): ptr={ptr_be}, count={cnt_be}")
            print(f"[PKG] Header meta (LE): ptr={ptr_le}, count={cnt_le}")

            combos = []
            if 0 < ptr_be < file_size and 0 < cnt_be <= 200_000:
                combos.append((ptr_be, cnt_be, ">"))
            if 0 < ptr_le < file_size and 0 < cnt_le <= 200_000:
                combos.append((ptr_le, cnt_le, "<"))
            print(f"[PKG] Combinações de metadados válidas: {combos}")

            candidates = []
            for mptr, mcnt, endian in combos:
                print(f"[PKG] Lendo metadados em ptr={mptr}, count={mcnt}, endian={endian}")
                found = _iter_pkg_metadata_png_candidates(f, mptr, mcnt, file_size, endian)
                print(f"[PKG]   PNGs candidatos via metadados: {len(found)}")
                candidates.extend(found)
                if candidates:
                    break

            if candidates:
                icon_data = max(candidates, key=_score_png_as_icon)
                print(f"[PKG] Escolheu PNG via metadados (tamanho={len(icon_data)} bytes)")

            if not icon_data:
                print("[PKG] Nenhum PNG via metadados; tentando procurar por nome ICON0.PNG...")
                icon_data = _extract_icon0_by_name(pkg_path)
                if icon_data:
                    print(f"[PKG] Ícone encontrado por nome (tamanho={len(icon_data)} bytes)")
            if not icon_data:
                print("[PKG] Nenhum ícone por nome; tentando primeiro PNG no arquivo...")
                icon_data = _extract_first_png_from_file(pkg_path)
                if icon_data:
                    print(f"[PKG] Primeiro PNG bruto encontrado (tamanho={len(icon_data)} bytes)")
            if not icon_data:
                print("[PKG] Nenhum PNG simples; varredura streaming por múltiplos PNGs...")
                candidates = _extract_pngs_streaming(pkg_path)
                print(f"[PKG] PNGs candidatos via streaming: {len(candidates)}")
                if candidates:
                    icon_data = max(candidates, key=_score_png_as_icon)
                    print(f"[PKG] Escolheu PNG via streaming (tamanho={len(icon_data)} bytes)")

            if not icon_data:
                print("[PKG] Nenhum PNG em claro encontrado; PKG pode estar criptografado.")
                print("[PKG] Tentando método PkgView (AES-CTR)...")
                icon_path_pkgview = extract_pkg_icon_pkgview_style(pkg_path, game_id, cache_dir)
                if icon_path_pkgview and os.path.exists(icon_path_pkgview):
                    print(f"[PKG] Ícone extraído via PkgView: {icon_path_pkgview}")
                    icon_data = True
                else:
                    print("[PKG] Tentando fallback por extração (PSN_get_pkg_info.py em tools/)...")
                    if _extract_icon_with_psn_get_pkg_info(pkg_path, icon_path, cache_dir, game_id):
                        icon_data = True  # marcador
            if icon_data and icon_data is not True:
                try:
                    with open(icon_path, "wb") as img_file:
                        img_file.write(icon_data)
                    print(f"[PKG] Ícone salvo no cache: {icon_path}")
                except Exception as e:
                    print(f"[PKG] Falha ao gravar ícone no cache: {e}")
            elif icon_data is True:
                # Já foi salvo pelo fallback externo
                pass
            else:
                print("[PKG] Nenhum ícone encontrado em nenhuma etapa.")
            return {
                "title": os.path.basename(pkg_path),
                "id": game_id,
                "icon": icon_path if os.path.exists(icon_path) else None,
                "format": "PKG",
            }
    except Exception as e:
        print(f"[PKG] Erro em {pkg_path}: {e}")
        return None