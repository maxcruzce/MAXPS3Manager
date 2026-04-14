import sqlite3
import os
import sys

def _project_root():
    # .../database/db_manager.py -> .../(project root)
    return os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

class DBManager:
    def __init__(self):
        project_root = _project_root()
        db_dir = os.path.join(project_root, "database")
        os.makedirs(db_dir, exist_ok=True)
        locais_possiveis = [os.path.join(db_dir, "library.db")]

        self.conn = None
        self.cursor = None

        for path in locais_possiveis:
            try:
                folder = os.path.dirname(path)
                if folder and not os.path.exists(folder):
                    os.makedirs(folder, exist_ok=True)
                
                self.conn = sqlite3.connect(path, check_same_thread=False)
                self.cursor = self.conn.cursor()
                self.create_tables()
                self.update_schema() # Verifica se faltam colunas
                print(f"[DB] Conectado em: {path}")
                break 
            except Exception as e:
                print(f"[DB] Falha ao tentar: {path} -> {e}")
                continue

        if not self.cursor:
            sys.exit(1)

    def create_tables(self):
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS games (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT,
                platform TEXT,
                format TEXT,
                size TEXT,
                path TEXT UNIQUE,
                root_path TEXT,
                game_id TEXT,
                icon_path TEXT,
                content TEXT,
                nointro_system TEXT,
                nointro_rom_name TEXT,
                nointro_crc TEXT,
                nointro_source TEXT
            )
        """)
        self.conn.commit()

    def update_schema(self):
        """Adiciona a coluna content se ela não existir no banco antigo."""
        try:
            self.cursor.execute("ALTER TABLE games ADD COLUMN content TEXT")
            self.conn.commit()
            print("[DB] Coluna 'content' adicionada.")
        except sqlite3.OperationalError:
            # Se der erro, é porque a coluna já existe
            pass

        # No-Intro fields (migração incremental)
        for col, typ in [
            ("nointro_system", "TEXT"),
            ("nointro_rom_name", "TEXT"),
            ("nointro_crc", "TEXT"),
            ("nointro_source", "TEXT"),
        ]:
            try:
                self.cursor.execute(f"ALTER TABLE games ADD COLUMN {col} {typ}")
                self.conn.commit()
            except sqlite3.OperationalError:
                pass

    def add_game(self, data):
        try:
            self.cursor.execute("""
                INSERT OR REPLACE INTO games 
                (title, platform, format, size, path, root_path, game_id, icon_path, content, nointro_system, nointro_rom_name, nointro_crc, nointro_source)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, data)
            self.conn.commit()
        except Exception as e:
            print(f"[DB] Erro ao inserir no banco: {e}")

    def delete_game_by_path(self, path):
        """Remove um jogo pelo caminho (path)."""
        self.cursor.execute("DELETE FROM games WHERE path = ?", (path,))
        self.conn.commit()

    def get_all_games(self):
        """Retorna todos os jogos (inclui campos No-Intro)."""
        self.cursor.execute(
            "SELECT title, game_id, format, size, path, icon_path, platform, content, nointro_system, nointro_rom_name, nointro_crc, nointro_source FROM games"
        )
        return self.cursor.fetchall()

    def clear_all(self):
        self.cursor.execute("DELETE FROM games")
        self.conn.commit()