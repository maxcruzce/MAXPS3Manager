import sqlite3
import json
import os
from pathlib import Path
from typing import Optional, List, Dict


class Database:
    def __init__(self, db_dir: str = None):
        if db_dir is None:
            db_dir = os.path.join(os.path.expanduser("~"), ".ps3manager")
        
        Path(db_dir).mkdir(parents=True, exist_ok=True)
        
        self.config_db = os.path.join(db_dir, "config.db")
        self.library_db = os.path.join(db_dir, "library.db")
        
        self._init_config_db()
        self._init_library_db()
    
    def _init_config_db(self):
        conn = sqlite3.connect(self.config_db)
        cursor = conn.cursor()
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        """)
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS devices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                label TEXT,
                mount_point TEXT,
                fs_type TEXT,
                capacity INTEGER,
                free_space INTEGER,
                last_connected TEXT
            )
        """)
        
        conn.commit()
        conn.close()
    
    def _init_library_db(self):
        conn = sqlite3.connect(self.library_db)
        cursor = conn.cursor()
        
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS games (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                platform TEXT,
                game_type TEXT,
                path TEXT NOT NULL,
                size INTEGER,
                file_count INTEGER,
                param_sfo TEXT,
                icon_path TEXT,
                version TEXT,
                game_id TEXT,
                crc32 TEXT,
                md5 TEXT,
                content_id TEXT,
                favorite INTEGER DEFAULT 0,
                date_added TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_games_platform ON games(platform)
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_games_type ON games(game_type)
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_games_title ON games(title)
        """)
        
        cursor.execute("""
            CREATE INDEX IF NOT EXISTS idx_games_crc32 ON games(crc32)
        """)
        
        conn.commit()
        conn.close()
    
    def get_setting(self, key: str, default: str = None) -> Optional[str]:
        conn = sqlite3.connect(self.config_db)
        cursor = conn.cursor()
        cursor.execute("SELECT value FROM settings WHERE key = ?", (key,))
        result = cursor.fetchone()
        conn.close()
        return result[0] if result else default
    
    def set_setting(self, key: str, value: str):
        conn = sqlite3.connect(self.config_db)
        cursor = conn.cursor()
        cursor.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))
        conn.commit()
        conn.close()
    
    def add_game(self, game: Dict) -> int:
        conn = sqlite3.connect(self.library_db)
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO games (title, platform, game_type, path, size, param_sfo, icon_path, version, game_id, crc32, md5, content_id)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            game.get("title"),
            game.get("platform"),
            game.get("format") or game.get("game_type") or game.get("type"),
            game.get("path"),
            game.get("size"),
            json.dumps(game.get("sfo_data", {})),
            game.get("icon_path"),
            game.get("version"),
            game.get("id") or game.get("game_id"),
            game.get("crc32"),
            game.get("md5"),
            game.get("content_id")
        ))
        
        game_id = cursor.lastrowid
        conn.commit()
        conn.close()
        return game_id
    
    def get_all_games(self) -> List[Dict]:
        conn = sqlite3.connect(self.library_db)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM games ORDER BY title")
        rows = cursor.fetchall()
        conn.close()
        
        games = []
        for row in rows:
            game = dict(row)
            if game.get("param_sfo"):
                game["sfo_data"] = json.loads(game["param_sfo"])
            games.append(game)
        
        return games
    
    def get_games_by_platform(self, platform: str) -> List[Dict]:
        conn = sqlite3.connect(self.library_db)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM games WHERE platform = ? ORDER BY title", (platform,))
        rows = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in rows]
    
    def get_games_by_type(self, game_type: str) -> List[Dict]:
        conn = sqlite3.connect(self.library_db)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM games WHERE game_type = ? ORDER BY title", (game_type,))
        rows = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in rows]
    
    def search_games(self, query: str) -> List[Dict]:
        conn = sqlite3.connect(self.library_db)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM games WHERE title LIKE ? ORDER BY title", (f"%{query}%",))
        rows = cursor.fetchall()
        conn.close()
        
        return [dict(row) for row in rows]
    
    def get_game_by_crc(self, crc32: str) -> Optional[Dict]:
        conn = sqlite3.connect(self.library_db)
        conn.row_factory = sqlite3.Row
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM games WHERE crc32 = ?", (crc32,))
        row = cursor.fetchone()
        conn.close()
        
        return dict(row) if row else None
    
    def update_game(self, game_id: int, updates: Dict):
        conn = sqlite3.connect(self.library_db)
        cursor = conn.cursor()
        
        fields = []
        values = []
        for key, value in updates.items():
            fields.append(f"{key} = ?")
            values.append(value)
        
        values.append(game_id)
        
        cursor.execute(f"UPDATE games SET {', '.join(fields)} WHERE id = ?", values)
        conn.commit()
        conn.close()
    
    def delete_game(self, game_id: int):
        conn = sqlite3.connect(self.library_db)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM games WHERE id = ?", (game_id,))
        conn.commit()
        conn.close()
    
    def delete_all_games(self):
        conn = sqlite3.connect(self.library_db)
        cursor = conn.cursor()
        cursor.execute("DELETE FROM games")
        conn.commit()
        conn.close()
    
    def toggle_favorite(self, game_id: int):
        conn = sqlite3.connect(self.library_db)
        cursor = conn.cursor()
        cursor.execute("UPDATE games SET favorite = NOT favorite WHERE id = ?", (game_id,))
        conn.commit()
        conn.close()
    
    def game_exists(self, path: str) -> bool:
        conn = sqlite3.connect(self.library_db)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM games WHERE path = ?", (path,))
        count = cursor.fetchone()[0]
        conn.close()
        return count > 0
    
    def get_games_count(self) -> int:
        conn = sqlite3.connect(self.library_db)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM games")
        count = cursor.fetchone()[0]
        conn.close()
        return count
    
    def get_platforms_stats(self) -> Dict[str, int]:
        conn = sqlite3.connect(self.library_db)
        cursor = conn.cursor()
        
        cursor.execute("SELECT platform, COUNT(*) FROM games GROUP BY platform")
        rows = cursor.fetchall()
        conn.close()
        
        stats = {}
        for platform, count in rows:
            stats[platform or "Unknown"] = count
        
        return stats