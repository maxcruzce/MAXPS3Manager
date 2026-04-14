import os
import psutil
from typing import List, Dict, Optional
from pathlib import Path


PS3_FOLDERS = [
    "GAMES", "GAMEZ", "PS3ISO", "PS2ISO", "PSXISO", 
    "packages", "exdata", "backups", "hdd0", "usb"
]


class DeviceManager:
    def __init__(self):
        self.devices = []
        self._refresh_devices()
    
    def _refresh_devices(self):
        self.devices = []
        
        for partition in psutil.disk_partitions():
            if partition.fstype in ["fat32", "ntfs", "exfat", "vfat"]:
                try:
                    usage = psutil.disk_usage(partition.mountpoint)
                    
                    device_info = {
                        "label": self._get_volume_label(partition.device),
                        "mount_point": partition.mountpoint,
                        "fs_type": partition.fstype,
                        "total": usage.total,
                        "used": usage.used,
                        "free": usage.free,
                        "drive_letter": partition.device
                    }
                    
                    device_info["ps3_folders"] = self._find_ps3_folders(partition.mountpoint)
                    
                    self.devices.append(device_info)
                except:
                    pass
    
    def _get_volume_label(self, device: str) -> str:
        try:
            if os.name == "nt":
                import win32api
                try:
                    label = win32api.GetVolumeInformation(os.path.dirname(device))[0]
                    return label or "USB"
                except:
                    pass
        except:
            pass
        
        return "USB"
    
    def _find_ps3_folders(self, mountpoint: str) -> List[str]:
        found = []
        
        for folder in PS3_FOLDERS:
            path = os.path.join(mountpoint, folder)
            if os.path.exists(path):
                found.append(folder)
        
        return found
    
    def get_devices(self) -> List[Dict]:
        return self.devices
    
    def get_device_by_drive(self, drive: str) -> Optional[Dict]:
        for device in self.devices:
            if device["drive_letter"] == drive:
                return device
        return None
    
    def get_free_space(self, path: str) -> int:
        try:
            return psutil.disk_usage(path).free
        except:
            return 0
    
    def is_fat32_warning(self, device: Dict) -> bool:
        return device.get("fs_type", "").lower() == "fat32"
    
    def format_device_info(self, device: Dict) -> str:
        from core.metadata import format_size
        
        info = f"{device['label']} ({device['mount_point']})\n"
        info += f"Sistema: {device['fs_type']}\n"
        info += f"Espaço: {format_size(device['free'])} livre de {format_size(device['total'])}\n"
        
        if device.get("ps3_folders"):
            info += f"Pastas PS3: {', '.join(device['ps3_folders'])}"
        
        return info


def get_removable_drives() -> List[Dict]:
    manager = DeviceManager()
    return [d for d in manager.devices if d["fs_type"] in ["fat32", "ntfs", "exfat"]]


def format_size(size_bytes: int) -> str:
    for unit in ["B", "KB", "MB", "GB", "TB"]:
        if size_bytes < 1024.0:
            return f"{size_bytes:.2f} {unit}"
        size_bytes /= 1024.0
    return f"{size_bytes:.2f} PB"