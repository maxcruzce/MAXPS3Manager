import os


def get_nointro_db_dir(project_root):
    return os.path.join(project_root, "nointro_dbs")


def list_nointro_files(project_root):
    """
    Lista arquivos colocados em `nointro_dbs/`.
    Por enquanto apenas descobre arquivos; a verificação de matches será conectada depois.
    """
    folder = get_nointro_db_dir(project_root)
    if not os.path.isdir(folder):
        return []
    out = []
    for name in os.listdir(folder):
        p = os.path.join(folder, name)
        if os.path.isfile(p):
            out.append(p)
    return out


def get_redump_db_dir(project_root):
    return os.path.join(project_root, "redump_dbs")


def list_redump_files(project_root):
    folder = get_redump_db_dir(project_root)
    if not os.path.isdir(folder):
        return []
    out = []
    for name in os.listdir(folder):
        p = os.path.join(folder, name)
        if os.path.isfile(p):
            out.append(p)
    return out

