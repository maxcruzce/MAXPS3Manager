import socket
import os
from typing import Optional


class FTPClient:
    def __init__(self):
        self.sock = None
        self.connected = False
        self.current_dir = "/"
    
    def connect(self, host: str, port: int = 21, user: str = "root", password: str = "ps3") -> bool:
        try:
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.sock.connect((host, port))
            
            response = self._read_response()
            if not response.startswith("220"):
                return False
            
            self._send_command(f"USER {user}")
            response = self._read_response()
            
            if response.startswith("331"):
                self._send_command(f"PASS {password}")
                response = self._read_response()
                
                if response.startswith("230"):
                    self.connected = True
                    self._send_command("TYPE I")
                    self._read_response()
                    return True
            
            return False
        except Exception as e:
            print(f"FTP connect error: {e}")
            return False
    
    def _send_command(self, cmd: str):
        if self.sock:
            self.sock.sendall(f"{cmd}\r\n".encode())
    
    def _read_response(self) -> str:
        if self.sock:
            return self.sock.recv(4096).decode("utf-8", errors="ignore")
        return ""
    
    def cd(self, path: str) -> bool:
        self._send_command(f"CWD {path}")
        response = self._read_response()
        
        if response.startswith("250"):
            self.current_dir = path
            return True
        return False
    
    def mkdir(self, path: str) -> bool:
        self._send_command(f"MKD {path}")
        response = self._read_response()
        return response.startswith("257")
    
    def put(self, local_path: str, remote_path: str) -> bool:
        try:
            file_size = os.path.getsize(local_path)
            filename = os.path.basename(remote_path)
            dir_path = os.path.dirname(remote_path)
            
            if dir_path:
                self.cd(dir_path)
            
            self._send_command(f"PASV")
            pasv_response = self._read_response()
            
            host, port = self._parse_pasv(pasv_response)
            
            data_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            data_sock.connect((host, port))
            
            self._send_command(f"STOR {filename}")
            
            with open(local_path, "rb") as f:
                while chunk := f.read(8192):
                    data_sock.sendall(chunk)
            
            data_sock.close()
            
            response = self._read_response()
            return response.startswith("226")
            
        except Exception as e:
            print(f"FTP put error: {e}")
            return False
    
    def get(self, remote_path: str, local_path: str) -> bool:
        try:
            self._send_command(f"PASV")
            pasv_response = self._read_response()
            
            host, port = self._parse_pasv(pasv_response)
            
            data_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            data_sock.connect((host, port))
            
            self._send_command(f"RETR {remote_path}")
            
            with open(local_path, "wb") as f:
                while True:
                    data = data_sock.recv(8192)
                    if not data:
                        break
                    f.write(data)
            
            data_sock.close()
            
            response = self._read_response()
            return response.startswith("226")
            
        except Exception as e:
            print(f"FTP get error: {e}")
            return False
    
    def _parse_pasv(self, response: str) -> tuple:
        start = response.find("(")
        end = response.find(")")
        if start > 0 and end > start:
            numbers = response[start+1:end].split(",")
            h1, p1, h2, p2 = map(int, numbers)
            return (f"{h1}.{h2}.{h2}.{p1}", (p1 << 8) | p2)
        return ("127.0.0.1", 0)
    
    def list_files(self, path: str = ".") -> list:
        files = []
        
        try:
            self._send_command(f"PASV")
            pasv_response = self._read_response()
            
            host, port = self._parse_pasv(pasv_response)
            
            data_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            data_sock.connect((host, port))
            
            self._send_command(f"LIST {path}")
            
            while True:
                data = data_sock.recv(4096)
                if not data:
                    break
                lines = data.decode("utf-8", errors="ignore").strip().split("\n")
                for line in lines:
                    if line:
                        parts = line.split()
                        if len(parts) >= 9:
                            files.append({
                                "name": " ".join(parts[8:]),
                                "size": parts[4],
                                "date": " ".join(parts[5:8])
                            })
            
            data_sock.close()
            self._read_response()
            
        except Exception as e:
            print(f"FTP list error: {e}")
        
        return files
    
    def delete(self, path: str) -> bool:
        self._send_command(f"DELE {path}")
        response = self._read_response()
        return response.startswith("250")
    
    def rmdir(self, path: str) -> bool:
        self._send_command(f"RMD {path}")
        response = self._read_response()
        return response.startswith("250")
    
    def close(self):
        if self.sock:
            try:
                self._send_command("QUIT")
            except:
                pass
            self.sock.close()
            self.sock = None
        self.connected = False
    
    def is_connected(self) -> bool:
        return self.connected