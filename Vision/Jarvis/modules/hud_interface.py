"""
╔══════════════════════════════════════════════════════════════╗
║          J.A.R.V.I.S - Futuristic HUD Interface              ║
║      Tkinter se bana hua sci-fi style desktop panel          ║
╚══════════════════════════════════════════════════════════════╝
"""

import tkinter as tk
from tkinter import ttk
import threading
import time
import datetime
import math
import random
import psutil
from typing import Optional


class JarvisHUD:
    """Tony Stark style Futuristic HUD - Desktop Interface"""

    # Color Scheme (Iron Man / Jarvis Blue)
    COLORS = {
        "bg": "#000000",
        "panel_bg": "#050a14",
        "primary": "#00d4ff",       # Cyan blue
        "secondary": "#0080ff",     # Deep blue
        "accent": "#ff6600",        # Orange accent
        "warning": "#ff3300",       # Red warning
        "success": "#00ff88",       # Green success
        "text": "#b0d8ff",          # Light blue text
        "dim": "#1a3a5c",           # Dim blue
        "grid": "#0a1a2e",          # Grid color
    }

    def __init__(self, on_speak_callback=None, on_listen_callback=None):
        self.on_speak = on_speak_callback
        self.on_listen = on_listen_callback
        
        self.root = tk.Tk()
        self._setup_window()
        self._create_ui()
        
        # State
        self.is_listening = False
        self.is_speaking = False
        self.animation_running = True
        
        # Start animations
        self._start_animations()

    def _setup_window(self):
        """Window setup karo"""
        self.root.title("J.A.R.V.I.S - Just A Rather Very Intelligent System")
        self.root.configure(bg=self.COLORS["bg"])
        
        # Full screen
        screen_w = self.root.winfo_screenwidth()
        screen_h = self.root.winfo_screenheight()
        
        # Window size (large but not full screen)
        win_w = min(1200, screen_w - 100)
        win_h = min(750, screen_h - 100)
        
        x = (screen_w - win_w) // 2
        y = (screen_h - win_h) // 2
        
        self.root.geometry(f"{win_w}x{win_h}+{x}+{y}")
        self.root.resizable(True, True)
        self.root.minsize(900, 600)
        
        # Try to make borderless (optional)
        try:
            self.root.overrideredirect(False)
        except:
            pass

    def _create_ui(self):
        """Main UI banao"""
        # Main container
        self.main_frame = tk.Frame(self.root, bg=self.COLORS["bg"])
        self.main_frame.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # ── TOP BAR ──
        self._create_top_bar()
        
        # ── MIDDLE SECTION ──
        middle = tk.Frame(self.main_frame, bg=self.COLORS["bg"])
        middle.pack(fill=tk.BOTH, expand=True, pady=(5, 0))
        
        # Left panel (system stats)
        left_panel = tk.Frame(middle, bg=self.COLORS["panel_bg"], 
                               relief="flat", bd=1,
                               highlightbackground=self.COLORS["dim"],
                               highlightthickness=1)
        left_panel.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 5), pady=0)
        left_panel.config(width=220)
        left_panel.pack_propagate(False)
        self._create_left_panel(left_panel)
        
        # Center (main visualization)
        center = tk.Frame(middle, bg=self.COLORS["bg"])
        center.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5)
        self._create_center(center)
        
        # Right panel (conversation log)
        right_panel = tk.Frame(middle, bg=self.COLORS["panel_bg"],
                                highlightbackground=self.COLORS["dim"],
                                highlightthickness=1)
        right_panel.pack(side=tk.RIGHT, fill=tk.Y, padx=(5, 0))
        right_panel.config(width=280)
        right_panel.pack_propagate(False)
        self._create_right_panel(right_panel)
        
        # ── BOTTOM STATUS BAR ──
        self._create_bottom_bar()

    def _create_top_bar(self):
        """Top header bar"""
        top = tk.Frame(self.main_frame, bg=self.COLORS["panel_bg"],
                       highlightbackground=self.COLORS["primary"],
                       highlightthickness=1, height=60)
        top.pack(fill=tk.X, pady=(0, 5))
        top.pack_propagate(False)
        
        # Left - Logo
        logo_frame = tk.Frame(top, bg=self.COLORS["panel_bg"])
        logo_frame.pack(side=tk.LEFT, padx=15, pady=10)
        
        tk.Label(logo_frame, text="◈ J.A.R.V.I.S", 
                 font=("Consolas", 20, "bold"),
                 bg=self.COLORS["panel_bg"],
                 fg=self.COLORS["primary"]).pack(side=tk.LEFT)
        
        tk.Label(logo_frame, text="  Just A Rather Very Intelligent System",
                 font=("Consolas", 9),
                 bg=self.COLORS["panel_bg"],
                 fg=self.COLORS["dim"]).pack(side=tk.LEFT, pady=(8, 0))
        
        # Right - Clock
        self.clock_label = tk.Label(top, text="",
                                     font=("Consolas", 24, "bold"),
                                     bg=self.COLORS["panel_bg"],
                                     fg=self.COLORS["primary"])
        self.clock_label.pack(side=tk.RIGHT, padx=20)
        
        self.date_label = tk.Label(top, text="",
                                    font=("Consolas", 10),
                                    bg=self.COLORS["panel_bg"],
                                    fg=self.COLORS["text"])
        self.date_label.pack(side=tk.RIGHT, padx=10, pady=(15, 0))
        
        # Status indicator
        self.status_dot = tk.Label(top, text="●",
                                    font=("Arial", 14),
                                    bg=self.COLORS["panel_bg"],
                                    fg=self.COLORS["success"])
        self.status_dot.pack(side=tk.RIGHT, padx=5)

    def _create_left_panel(self, parent):
        """Left system stats panel"""
        # Title
        tk.Label(parent, text="◧ SYSTEM STATUS",
                 font=("Consolas", 10, "bold"),
                 bg=self.COLORS["panel_bg"],
                 fg=self.COLORS["primary"],
                 pady=10).pack(fill=tk.X, padx=10)
        
        # Separator
        tk.Frame(parent, bg=self.COLORS["dim"], height=1).pack(fill=tk.X, padx=5)
        
        # CPU
        cpu_frame = tk.Frame(parent, bg=self.COLORS["panel_bg"])
        cpu_frame.pack(fill=tk.X, padx=10, pady=(10, 5))
        
        tk.Label(cpu_frame, text="CPU Usage",
                 font=("Consolas", 9),
                 bg=self.COLORS["panel_bg"],
                 fg=self.COLORS["text"]).pack(anchor="w")
        
        self.cpu_bar = ttk.Progressbar(cpu_frame, orient="horizontal",
                                        length=180, mode="determinate")
        self.cpu_bar.pack(fill=tk.X, pady=2)
        
        self.cpu_label = tk.Label(cpu_frame, text="0%",
                                   font=("Consolas", 11, "bold"),
                                   bg=self.COLORS["panel_bg"],
                                   fg=self.COLORS["primary"])
        self.cpu_label.pack(anchor="w")
        
        # RAM
        ram_frame = tk.Frame(parent, bg=self.COLORS["panel_bg"])
        ram_frame.pack(fill=tk.X, padx=10, pady=5)
        
        tk.Label(ram_frame, text="RAM Usage",
                 font=("Consolas", 9),
                 bg=self.COLORS["panel_bg"],
                 fg=self.COLORS["text"]).pack(anchor="w")
        
        self.ram_bar = ttk.Progressbar(ram_frame, orient="horizontal",
                                        length=180, mode="determinate")
        self.ram_bar.pack(fill=tk.X, pady=2)
        
        self.ram_label = tk.Label(ram_frame, text="0%",
                                   font=("Consolas", 11, "bold"),
                                   bg=self.COLORS["panel_bg"],
                                   fg=self.COLORS["secondary"])
        self.ram_label.pack(anchor="w")
        
        # Battery
        bat_frame = tk.Frame(parent, bg=self.COLORS["panel_bg"])
        bat_frame.pack(fill=tk.X, padx=10, pady=5)
        
        tk.Label(bat_frame, text="Battery",
                 font=("Consolas", 9),
                 bg=self.COLORS["panel_bg"],
                 fg=self.COLORS["text"]).pack(anchor="w")
        
        self.bat_bar = ttk.Progressbar(bat_frame, orient="horizontal",
                                        length=180, mode="determinate")
        self.bat_bar.pack(fill=tk.X, pady=2)
        
        self.bat_label = tk.Label(bat_frame, text="N/A",
                                   font=("Consolas", 11, "bold"),
                                   bg=self.COLORS["panel_bg"],
                                   fg=self.COLORS["success"])
        self.bat_label.pack(anchor="w")
        
        # Separator
        tk.Frame(parent, bg=self.COLORS["dim"], height=1).pack(fill=tk.X, padx=5, pady=10)
        
        # Network
        tk.Label(parent, text="◧ NETWORK",
                 font=("Consolas", 10, "bold"),
                 bg=self.COLORS["panel_bg"],
                 fg=self.COLORS["primary"],
                 pady=5).pack(fill=tk.X, padx=10)
        
        self.net_label = tk.Label(parent, text="Checking...",
                                   font=("Consolas", 9),
                                   bg=self.COLORS["panel_bg"],
                                   fg=self.COLORS["text"],
                                   justify="left")
        self.net_label.pack(fill=tk.X, padx=15)
        
        # Separator
        tk.Frame(parent, bg=self.COLORS["dim"], height=1).pack(fill=tk.X, padx=5, pady=10)
        
        # Controls
        tk.Label(parent, text="◧ CONTROLS",
                 font=("Consolas", 10, "bold"),
                 bg=self.COLORS["panel_bg"],
                 fg=self.COLORS["primary"],
                 pady=5).pack(fill=tk.X, padx=10)
        
        # Listen button
        self.listen_btn = tk.Button(parent, text="🎤 LISTEN",
                                     font=("Consolas", 11, "bold"),
                                     bg=self.COLORS["dim"],
                                     fg=self.COLORS["primary"],
                                     relief="flat",
                                     cursor="hand2",
                                     command=self._on_listen_click)
        self.listen_btn.pack(fill=tk.X, padx=10, pady=3)
        
        # Type input
        tk.Label(parent, text="Type Command:",
                 font=("Consolas", 8),
                 bg=self.COLORS["panel_bg"],
                 fg=self.COLORS["dim"]).pack(anchor="w", padx=10, pady=(10, 2))
        
        self.text_input = tk.Entry(parent,
                                    font=("Consolas", 10),
                                    bg=self.COLORS["grid"],
                                    fg=self.COLORS["primary"],
                                    insertbackground=self.COLORS["primary"],
                                    relief="flat",
                                    bd=5)
        self.text_input.pack(fill=tk.X, padx=10, pady=2)
        self.text_input.bind("<Return>", self._on_text_submit)

    def _create_center(self, parent):
        """Center visualization area"""
        # Jarvis visualization canvas
        self.canvas = tk.Canvas(parent,
                                 bg=self.COLORS["bg"],
                                 highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        
        # Status text area
        status_frame = tk.Frame(parent, bg=self.COLORS["panel_bg"],
                                 highlightbackground=self.COLORS["dim"],
                                 highlightthickness=1)
        status_frame.pack(fill=tk.X, pady=(5, 0))
        
        self.status_label = tk.Label(status_frame,
                                      text="⬡ J.A.R.V.I.S. ONLINE — Waiting for command...",
                                      font=("Consolas", 11),
                                      bg=self.COLORS["panel_bg"],
                                      fg=self.COLORS["primary"],
                                      pady=8, padx=10)
        self.status_label.pack()

    def _create_right_panel(self, parent):
        """Right conversation log panel"""
        # Title
        tk.Label(parent, text="◨ DIALOGUE LOG",
                 font=("Consolas", 10, "bold"),
                 bg=self.COLORS["panel_bg"],
                 fg=self.COLORS["primary"],
                 pady=10).pack(fill=tk.X, padx=10)
        
        tk.Frame(parent, bg=self.COLORS["dim"], height=1).pack(fill=tk.X, padx=5)
        
        # Text area
        self.log_text = tk.Text(parent,
                                 font=("Consolas", 9),
                                 bg=self.COLORS["grid"],
                                 fg=self.COLORS["text"],
                                 relief="flat",
                                 wrap=tk.WORD,
                                 state=tk.DISABLED,
                                 padx=8, pady=8)
        self.log_text.pack(fill=tk.BOTH, expand=True, padx=5, pady=5)
        
        # Tags for coloring
        self.log_text.tag_config("user", foreground="#ffaa00", font=("Consolas", 9, "bold"))
        self.log_text.tag_config("jarvis", foreground=self.COLORS["primary"])
        self.log_text.tag_config("timestamp", foreground=self.COLORS["dim"])
        self.log_text.tag_config("system", foreground=self.COLORS["success"])
        
        # Clear button
        tk.Button(parent, text="Clear Log",
                  font=("Consolas", 9),
                  bg=self.COLORS["dim"],
                  fg=self.COLORS["text"],
                  relief="flat",
                  command=self._clear_log).pack(pady=5)

    def _create_bottom_bar(self):
        """Bottom status bar"""
        bottom = tk.Frame(self.main_frame, bg=self.COLORS["panel_bg"],
                          highlightbackground=self.COLORS["dim"],
                          highlightthickness=1, height=30)
        bottom.pack(fill=tk.X, pady=(5, 0))
        bottom.pack_propagate(False)
        
        self.bottom_status = tk.Label(bottom,
                                       text="● JARVIS v2.0 | SYSTEM ONLINE | All modules active",
                                       font=("Consolas", 8),
                                       bg=self.COLORS["panel_bg"],
                                       fg=self.COLORS["dim"])
        self.bottom_status.pack(side=tk.LEFT, padx=10, pady=5)
        
        tk.Label(bottom, text="PulseOfAIHQ",
                 font=("Consolas", 8),
                 bg=self.COLORS["panel_bg"],
                 fg=self.COLORS["dim"]).pack(side=tk.RIGHT, padx=10, pady=5)

    # ══════════════════════════════════════════
    #  ANIMATIONS
    # ══════════════════════════════════════════

    def _start_animations(self):
        """Saari animations shuru karo"""
        self._update_clock()
        self._update_system_stats()
        self._draw_radar()

    def _update_clock(self):
        """Clock update karo"""
        if not self.animation_running:
            return
        
        now = datetime.datetime.now()
        self.clock_label.config(text=now.strftime("%H:%M:%S"))
        self.date_label.config(text=now.strftime("%a, %d %b %Y"))
        
        self.root.after(1000, self._update_clock)

    def _update_system_stats(self):
        """System stats update karo"""
        if not self.animation_running:
            return
        
        try:
            # CPU
            cpu = psutil.cpu_percent(interval=None)
            self.cpu_bar['value'] = cpu
            self.cpu_label.config(text=f"{cpu:.1f}%")
            
            if cpu > 80:
                self.cpu_label.config(fg=self.COLORS["warning"])
            elif cpu > 60:
                self.cpu_label.config(fg=self.COLORS["accent"])
            else:
                self.cpu_label.config(fg=self.COLORS["primary"])
            
            # RAM
            ram = psutil.virtual_memory()
            self.ram_bar['value'] = ram.percent
            self.ram_label.config(text=f"{ram.percent:.1f}%")
            
            # Battery
            battery = psutil.sensors_battery()
            if battery:
                self.bat_bar['value'] = battery.percent
                plug = "⚡" if battery.power_plugged else "🔋"
                self.bat_label.config(text=f"{plug} {round(battery.percent)}%")
                
                if battery.percent < 20 and not battery.power_plugged:
                    self.bat_label.config(fg=self.COLORS["warning"])
                else:
                    self.bat_label.config(fg=self.COLORS["success"])
            
            # Network
            net = psutil.net_io_counters()
            sent = round(net.bytes_sent / (1024**2), 1)
            recv = round(net.bytes_recv / (1024**2), 1)
            self.net_label.config(text=f"↑ {sent} MB sent\n↓ {recv} MB recv")
        
        except Exception:
            pass
        
        self.root.after(2000, self._update_system_stats)

    def _draw_radar(self):
        """Animated radar circle draw karo"""
        if not self.animation_running:
            return
        
        self.canvas.delete("all")
        
        w = self.canvas.winfo_width()
        h = self.canvas.winfo_height()
        
        if w < 10 or h < 10:
            self.root.after(500, self._draw_radar)
            return
        
        cx, cy = w // 2, h // 2
        max_r = min(cx, cy) - 20
        
        # Draw grid circles
        for i in range(1, 5):
            r = max_r * i // 4
            color = self.COLORS["dim"] if i < 4 else self.COLORS["secondary"]
            width = 1 if i < 4 else 2
            self.canvas.create_oval(cx-r, cy-r, cx+r, cy+r,
                                    outline=color, width=width)
        
        # Draw grid lines
        for angle in range(0, 360, 30):
            rad = math.radians(angle)
            x1 = cx + max_r * math.cos(rad)
            y1 = cy + max_r * math.sin(rad)
            self.canvas.create_line(cx, cy, x1, y1,
                                    fill=self.COLORS["dim"], width=1)
        
        # Rotating radar sweep
        t = time.time()
        sweep_angle = (t * 60) % 360  # 60 degrees per second
        
        # Sweep arc (30 degree arc)
        for i in range(30, 0, -5):
            angle = sweep_angle - i
            rad = math.radians(angle)
            alpha = i / 30.0
            
            # Gradient-like color
            brightness = int(alpha * 200)
            color = f"#{brightness:02x}{min(brightness + 30, 255):02x}{50:02x}"
            
            x = cx + max_r * math.cos(rad)
            y = cy + max_r * math.sin(rad)
            
            self.canvas.create_line(cx, cy, x, y, fill=color, width=2)
        
        # Main sweep line
        rad = math.radians(sweep_angle)
        x = cx + max_r * math.cos(rad)
        y = cy + max_r * math.sin(rad)
        self.canvas.create_line(cx, cy, x, y,
                                fill=self.COLORS["primary"], width=2)
        
        # Random blips (fake radar contacts)
        random.seed(int(t * 0.5))
        for _ in range(5):
            angle = random.uniform(0, 360)
            dist = random.uniform(0.2, 0.9) * max_r
            bx = cx + dist * math.cos(math.radians(angle))
            by = cy + dist * math.sin(math.radians(angle))
            
            # Fade based on how far from sweep angle
            diff = abs((angle - sweep_angle) % 360)
            if diff > 180:
                diff = 360 - diff
            
            if diff < 60:
                alpha = 1 - diff / 60
                size = 3 * alpha + 1
                self.canvas.create_oval(bx-size, by-size, bx+size, by+size,
                                        fill=self.COLORS["primary"],
                                        outline="")
        
        # Center dot
        self.canvas.create_oval(cx-5, cy-5, cx+5, cy+5,
                                fill=self.COLORS["primary"], outline="")
        
        # Status ring (listening / speaking indicator)
        if self.is_listening:
            ring_color = self.COLORS["success"]
            ring_text = "◉ LISTENING"
        elif self.is_speaking:
            ring_color = self.COLORS["accent"]
            ring_text = "◈ SPEAKING"
        else:
            ring_color = self.COLORS["dim"]
            ring_text = "◌ STANDBY"
        
        self.canvas.create_oval(cx-max_r-5, cy-max_r-5,
                                cx+max_r+5, cy+max_r+5,
                                outline=ring_color, width=2)
        
        self.canvas.create_text(cx, h-15, text=ring_text,
                                font=("Consolas", 10, "bold"),
                                fill=ring_color)
        
        # J.A.R.V.I.S text at center
        self.canvas.create_text(cx, cy,
                                text="J.A.R.V.I.S",
                                font=("Consolas", 14, "bold"),
                                fill=self.COLORS["primary"])
        
        self.root.after(50, self._draw_radar)  # 20 FPS

    # ══════════════════════════════════════════
    #  PUBLIC METHODS
    # ══════════════════════════════════════════

    def log_user(self, text: str):
        """User ki baat log karo"""
        self._add_log(f"[{datetime.datetime.now().strftime('%H:%M:%S')}] YOU: {text}", "user")
        self.status_label.config(text=f"👤 Processing: {text[:60]}...")

    def log_jarvis(self, text: str):
        """Jarvis ka jawab log karo"""
        self._add_log(f"JARVIS: {text}", "jarvis")
        self.status_label.config(text=f"🤖 {text[:80]}...")

    def log_system(self, text: str):
        """System message log karo"""
        self._add_log(f"[SYS] {text}", "system")

    def set_listening(self, listening: bool):
        """Listening state set karo"""
        self.is_listening = listening
        if listening:
            self.status_label.config(text="👂 LISTENING... Speak now!")
            self.listen_btn.config(fg=self.COLORS["success"])
        else:
            self.listen_btn.config(fg=self.COLORS["primary"])

    def set_speaking(self, speaking: bool):
        """Speaking state set karo"""
        self.is_speaking = speaking

    def set_status(self, text: str):
        """Status text set karo"""
        self.status_label.config(text=text)

    def _add_log(self, text: str, tag: str = ""):
        """Log mein text add karo"""
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, text + "\n\n", tag)
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)

    def _clear_log(self):
        """Log clear karo"""
        self.log_text.config(state=tk.NORMAL)
        self.log_text.delete(1.0, tk.END)
        self.log_text.config(state=tk.DISABLED)

    def _on_listen_click(self):
        """Listen button click"""
        if self.on_listen:
            threading.Thread(target=self.on_listen, daemon=True).start()

    def _on_text_submit(self, event):
        """Text input submit"""
        text = self.text_input.get().strip()
        if text and self.on_speak:
            self.text_input.delete(0, tk.END)
            threading.Thread(target=lambda: self.on_speak(text), daemon=True).start()

    def run(self):
        """UI start karo"""
        self.root.mainloop()
        self.animation_running = False

    def close(self):
        """UI band karo"""
        self.animation_running = False
        try:
            self.root.quit()
            self.root.destroy()
        except:
            pass

