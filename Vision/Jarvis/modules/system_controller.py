"""

╔══════════════════════════════════════════════════════════════╗
║          J.A.R.V.I.S - System Controller                     ║
║      PC ko control karne ke saare features                   ║
╚══════════════════════════════════════════════════════════════╝
"""

import os
import sys
import subprocess
import webbrowser
import datetime
import time
import psutil
import platform
import shutil
import ctypes
from typing import Optional


class SystemController:
    """PC System ko control karne wala module"""

    def __init__(self):
        self.os_name = platform.system()
        self.apps_map = {
            # Browsers
            "chrome": r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            "firefox": r"C:\Program Files\Mozilla Firefox\firefox.exe",
            "edge": r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            # Office
            "notepad": "notepad.exe",
            "calculator": "calc.exe",
            "paint": "mspaint.exe",
            "word": r"C:\Program Files\Microsoft Office\root\Office16\WINWORD.EXE",
            "excel": r"C:\Program Files\Microsoft Office\root\Office16\EXCEL.EXE",
            "powerpoint": r"C:\Program Files\Microsoft Office\root\Office16\POWERPNT.EXE",
            # System
            "task manager": "taskmgr.exe",
            "file explorer": "explorer.exe",
            "control panel": "control.exe",
            "settings": "ms-settings:",
            # Media
            "vlc": r"C:\Program Files\VideoLAN\VLC\vlc.exe",
            "spotify": os.path.join(
                os.environ.get("APPDATA", ""), "Spotify", "Spotify.exe"
            ),
            # Development
            "vs code": os.path.join(
                os.environ.get("LOCALAPPDATA", ""),
                "Programs",
                "Microsoft VS Code",
                "Code.exe",
            ),
            "cmd": "cmd.exe",
            "powershell": "powershell.exe",
        }

    # ═══════════════════════════════════════
    #  APP CONTROL
    # ═══════════════════════════════════════

    def open_application(self, app_name: str) -> str:
        """Application open karo"""
        app_name_lower = app_name.lower().strip()
        
        # Direct mapping check karo
        for key, path in self.apps_map.items():
            if key in app_name_lower or app_name_lower in key:
                try:
                    if path.startswith("ms-"):
                        subprocess.Popen(f"start {path}", shell=True)
                    elif os.path.exists(path):
                        subprocess.Popen([path])
                    else:
                        subprocess.Popen(path, shell=True)
                    return f"Opening {key}, Sir."
                except Exception as e:
                    return f"Could not open {key}: {str(e)}"
        
        # Windows search se try karo
        try:
            subprocess.Popen(f"start {app_name}", shell=True)
            return f"Attempting to open {app_name}, Sir."
        except:
            return f"Sorry Sir, I couldn't find {app_name}."

    def close_application(self, app_name: str) -> str:
        """Application band karo"""
        app_name_lower = app_name.lower()
        
        process_map = {
            "chrome": "chrome.exe",
            "firefox": "firefox.exe",
            "notepad": "notepad.exe",
            "spotify": "Spotify.exe",
            "vlc": "vlc.exe",
            "vs code": "Code.exe",
            "edge": "msedge.exe",
            "word": "WINWORD.EXE",
            "excel": "EXCEL.EXE",
        }
        
        for key, process in process_map.items():
            if key in app_name_lower:
                try:
                    subprocess.run(["taskkill", "/f", "/im", process], 
                                   capture_output=True)
                    return f"Closed {key}, Sir."
                except:
                    return f"Could not close {key}."
        
        return f"Application {app_name} not found running."

    # ═══════════════════════════════════════
    #  WEB BROWSING
    # ═══════════════════════════════════════

    def open_website(self, url: str) -> str:
        """Website open karo"""
        if not url.startswith(("http://", "https://")):
            url = "https://" + url
        webbrowser.open(url)
        return f"Opening {url} in your browser, Sir."

    def search_google(self, query: str) -> str:
        """Google par search karo"""
        url = f"https://www.google.com/search?q={query.replace(' ', '+')}"
        webbrowser.open(url)
        return f"Searching Google for '{query}', Sir."

    def search_youtube(self, query: str) -> str:
        """YouTube par search karo"""
        url = f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}"
        webbrowser.open(url)
        return f"Searching YouTube for '{query}', Sir."

    def play_youtube(self, query: str) -> str:
        """YouTube par directly play karo"""
        url = f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}"
        webbrowser.open(url)
        return f"Playing '{query}' on YouTube, Sir."

    # ═══════════════════════════════════════
    #  SYSTEM INFO
    # ═══════════════════════════════════════

    def get_system_info(self) -> str:
        """System ki jaankari do"""
        try:
            cpu_percent = psutil.cpu_percent(interval=1)
            ram = psutil.virtual_memory()
            disk = psutil.disk_usage('/')
            battery = psutil.sensors_battery()
            
            info = f"CPU usage is {cpu_percent} percent. "
            info += f"RAM usage is {ram.percent} percent with {round(ram.available / (1024**3), 1)} GB available. "
            info += f"Disk usage is {disk.percent} percent. "
            
            if battery:
                info += f"Battery is at {round(battery.percent)} percent"
                if battery.power_plugged:
                    info += ", currently charging."
                else:
                    info += ", not plugged in."
            
            return info
        except Exception as e:
            return f"Could not retrieve system info: {str(e)}"

    def get_battery_status(self) -> str:
        """Battery status batao"""
        try:
            battery = psutil.sensors_battery()
            if battery:
                percent = round(battery.percent)
                plugged = "charging" if battery.power_plugged else "not plugged in"
                
                if not battery.power_plugged and percent < 20:
                    return f"Warning Sir! Battery is critically low at {percent} percent. Please plug in charger immediately."
                
                return f"Battery is at {percent} percent, currently {plugged}, Sir."
            return "Battery information not available."
        except:
            return "Could not check battery status."

    def get_cpu_usage(self) -> str:
        """CPU usage batao"""
        cpu = psutil.cpu_percent(interval=1)
        return f"CPU is running at {cpu} percent utilization, Sir."

    def get_ram_usage(self) -> str:
        """RAM usage batao"""
        ram = psutil.virtual_memory()
        total = round(ram.total / (1024**3), 1)
        available = round(ram.available / (1024**3), 1)
        return f"Total RAM is {total} GB, with {available} GB available. {ram.percent} percent in use, Sir."

    def get_running_processes(self) -> str:
        """Chal rahe processes batao"""
        try:
            processes = []
            for proc in psutil.process_iter(['name', 'cpu_percent']):
                try:
                    if proc.info['cpu_percent'] > 5:
                        processes.append(proc.info['name'])
                except:
                    pass
            
            if processes:
                return f"High CPU processes: {', '.join(processes[:5])}, Sir."
            return "All processes running normally, Sir."
        except:
            return "Could not retrieve process list."

    # ═══════════════════════════════════════
    #  POWER CONTROL
    # ═══════════════════════════════════════

    def shutdown(self, delay: int = 30) -> str:
        """PC shutdown karo"""
        os.system(f"shutdown /s /t {delay}")
        return f"System will shutdown in {delay} seconds, Sir. Say 'cancel shutdown' to abort."

    def restart(self, delay: int = 30) -> str:
        """PC restart karo"""
        os.system(f"shutdown /r /t {delay}")
        return f"System will restart in {delay} seconds, Sir."

    def cancel_shutdown(self) -> str:
        """Shutdown cancel karo"""
        os.system("shutdown /a")
        return "Shutdown cancelled, Sir."

    def sleep(self) -> str:
        """PC sleep mode mein bhejo"""
        os.system("rundll32.exe powrprof.dll,SetSuspendState 0,1,0")
        return "Putting system to sleep, Sir."

    def lock_screen(self) -> str:
        """Screen lock karo"""
        ctypes.windll.user32.LockWorkStation()
        return "Screen locked, Sir."

    # ═══════════════════════════════════════
    #  FILE OPERATIONS
    # ═══════════════════════════════════════

    def create_folder(self, path: str) -> str:
        """Folder banao"""
        try:
            os.makedirs(path, exist_ok=True)
            return f"Folder created at {path}, Sir."
        except Exception as e:
            return f"Could not create folder: {str(e)}"

    def open_file_location(self, path: str) -> str:
        """File location open karo"""
        try:
            if os.path.exists(path):
                subprocess.Popen(f'explorer /select,"{path}"')
                return f"Opened file location, Sir."
            else:
                subprocess.Popen(f'explorer "{path}"')
                return f"Opened location, Sir."
        except:
            return "Could not open file location."

    def take_screenshot(self) -> str:
        """Screenshot lo"""
        try:
            import pyautogui
            timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
            save_path = os.path.join(os.path.expanduser("~"), "Pictures", f"jarvis_screenshot_{timestamp}.png")
            screenshot = pyautogui.screenshot()
            screenshot.save(save_path)
            return f"Screenshot saved to Pictures folder, Sir."
        except Exception as e:
            return f"Screenshot failed: {str(e)}"

    # ═══════════════════════════════════════
    #  VOLUME CONTROL
    # ═══════════════════════════════════════

    def set_volume(self, level: int) -> str:
        """Volume set karo (0-100)"""
        try:
            from ctypes import cast, POINTER
            from comtypes import CLSCTX_ALL
            from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
            
            devices = AudioUtilities.GetSpeakers()
            interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            volume = cast(interface, POINTER(IAudioEndpointVolume))
            
            # 0-100 to 0.0-1.0 convert karo
            vol_float = level / 100.0
            volume.SetMasterVolumeLevelScalar(vol_float, None)
            return f"Volume set to {level} percent, Sir."
        except Exception as e:
            # Fallback
            try:
                subprocess.run(["nircmd.exe", "setsysvolume", str(int(level * 655.35))], 
                               capture_output=True)
                return f"Volume adjusted to {level} percent, Sir."
            except:
                return f"Could not set volume. Please adjust manually."

    def mute_volume(self) -> str:
        """Volume mute karo"""
        try:
            import pyautogui
            pyautogui.press('volumemute')
            return "System muted, Sir."
        except:
            return "Could not mute volume."
    
    def volume_up(self) -> str:
        """Volume badhao"""
        try:
            import pyautogui
            for _ in range(5):
                pyautogui.press('volumeup')
            return "Volume increased, Sir."
        except:
            return "Could not increase volume."
    
    def volume_down(self) -> str:
        """Volume kam karo"""
        try:
            import pyautogui
            for _ in range(5):
                pyautogui.press('volumedown')
            return "Volume decreased, Sir."
        except:
            return "Could not decrease volume."

    # ═══════════════════════════════════════
    #  CLIPBOARD
    # ═══════════════════════════════════════

    def copy_to_clipboard(self, text: str) -> str:
        """Clipboard mein copy karo"""
        try:
            import subprocess
            subprocess.run(['clip'], input=text.encode('utf-8'), capture_output=True)
            return "Copied to clipboard, Sir."
        except:
            return "Could not access clipboard."

    def get_clipboard_content(self) -> str:
        """Clipboard ka content lo"""
        try:
            import subprocess
            result = subprocess.run(['powershell', '-command', 'Get-Clipboard'],
                                    capture_output=True, text=True)
            content = result.stdout.strip()
            if content:
                return f"Clipboard contains: {content[:200]}"
            return "Clipboard is empty, Sir."
        except:
            return "Could not read clipboard."

