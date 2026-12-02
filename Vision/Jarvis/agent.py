"""
agent.py
Real-Time Gemini Live Engine with Stark Industries Cyberpunk Arc Reactor HUD GUI
Voice + Interactive Mic + Synced Speech Transcripts + Tool/UI Generator + Autonomous Ad Skipper (Episode 15)
Built by Swayam Dhawale, Founder of Pulse of AI.
Upgraded with Tony Stark Mark-LXXXV Holographic Neural HUD.
"""

import asyncio
import datetime
import os
import sys
import math
import struct
import threading
import tkinter as tk
from tkinter import scrolledtext, ttk
import pyaudio
import winsound
import keyboard
import psutil
from dotenv import load_dotenv
from google import genai
from google.genai import errors, types
import websockets
from rich.console import Console

# Hardware & Telemetry
from hardware_control import (
    get_brightness,
    get_volume,
    set_brightness,
    set_volume,
    get_battery_status,
    get_system_vitals,
    get_system_temperatures,
    restore_master_volume,
)

# Software, Media Telemetry & Navigation Tools
from software_control import (
    open_website,
    open_application,
    close_application,
    purge_background_tasks,
    control_media,
    get_current_media_info,
    is_media_actively_playing,
    navigate_shorts,
    skip_video,
    seek_video,
    toggle_video_view,
)

# Local Zero-Latency Vision & Autonomous Grounding Tools
from screen_vision import (
    analyze_screen,
    find_ui_element,
    skip_youtube_ad,
)

# Dynamic Code & GUI Generation Tool
from code_generator import (
    generate_and_run_code,
    open_generated_tool,
)

load_dotenv()

console = Console()
api_key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
client = genai.Client(api_key=api_key) if api_key else None

FORMAT = pyaudio.paInt16
CHANNELS = 1
RATE_IN = 16000
RATE_OUT = 24000
CHUNK = 512

p = pyaudio.PyAudio()

model_is_speaking = False
media_is_playing_state = False
hud_instance = None


# ═══════════════════════════════════════════════════════════════════
#  TONY STARK MARK-LXXXV HOLOGRAPHIC CYBERPUNK HUD INTERFACE
# ═══════════════════════════════════════════════════════════════════

class JarvisHUD:
    """Ultra-Modern Tony Stark / Arc Reactor Neural Command HUD"""

    COLORS = {
        "bg": "#060913",
        "panel_bg": "#0B1222",
        "panel_alt": "#0E182F",
        "card_bg": "#121E38",
        "cyan_neon": "#00F0FF",
        "cyan_dim": "#007A99",
        "cyan_glow": "#1CE8FF",
        "blue_core": "#0055FF",
        "stark_orange": "#FF7A00",
        "success_neon": "#00FF88",
        "warning_neon": "#FFB800",
        "danger_neon": "#FF2A55",
        "text_main": "#E8F1FC",
        "text_dim": "#7B93B2",
        "grid_line": "#132342",
    }

    def __init__(self, send_callback):
        self.send_callback = send_callback
        self.mic_active = False
        self.audio_level = 0.0
        self.angle_ring_1 = 0.0
        self.angle_ring_2 = 0.0
        self.pulse_phase = 0.0
        self.anim_running = True

        self.root = tk.Tk()
        self.root.title("◈ J.A.R.V.I.S. MARK-LXXXV NEURAL CORE | STARK INDUSTRIES")
        self.root.geometry("1060x720")
        self.root.minsize(980, 640)
        self.root.configure(bg=self.COLORS["bg"])

        try:
            self.root.attributes("-topmost", True)
            self.root.attributes("-alpha", 0.94)
        except Exception:
            pass

        self._build_layout()
        self._start_animation_loops()

    def _build_layout(self):
        # ── 1. TOP HEADER BAR ──
        top_bar = tk.Frame(self.root, bg=self.COLORS["panel_bg"], height=56, bd=0)
        top_bar.pack(fill=tk.X, side=tk.TOP, padx=10, pady=(10, 6))
        top_bar.pack_propagate(False)

        # Border line under top bar
        border_top = tk.Frame(top_bar, bg=self.COLORS["cyan_neon"], height=1)
        border_top.pack(side=tk.BOTTOM, fill=tk.X)

        # Header Left: Brand Logo & Identity
        brand_frame = tk.Frame(top_bar, bg=self.COLORS["panel_bg"])
        brand_frame.pack(side=tk.LEFT, padx=14, pady=6)

        tk.Label(
            brand_frame,
            text="◈ J.A.R.V.I.S.",
            font=("Consolas", 16, "bold"),
            fg=self.COLORS["cyan_neon"],
            bg=self.COLORS["panel_bg"],
        ).pack(side=tk.LEFT)

        tk.Label(
            brand_frame,
            text="MARK-LXXXV  •  NEURAL MULTIMODAL CORE  •  STARK INDUSTRIES",
            font=("Consolas", 8, "bold"),
            fg=self.COLORS["cyan_dim"],
            bg=self.COLORS["panel_bg"],
        ).pack(side=tk.LEFT, padx=(10, 0), pady=(3, 0))

        # Header Right: Status + Digital Clock
        status_right = tk.Frame(top_bar, bg=self.COLORS["panel_bg"])
        status_right.pack(side=tk.RIGHT, padx=14, pady=6)

        self.status_pill = tk.Label(
            status_right,
            text="● NEURAL BRIDGE ACTIVE",
            font=("Consolas", 9, "bold"),
            fg=self.COLORS["success_neon"],
            bg=self.COLORS["card_bg"],
            padx=10,
            pady=3,
            relief=tk.FLAT,
        )
        self.status_pill.pack(side=tk.LEFT, padx=(0, 15))

        self.clock_label = tk.Label(
            status_right,
            text="00:00:00",
            font=("Consolas", 14, "bold"),
            fg=self.COLORS["text_main"],
            bg=self.COLORS["panel_bg"],
        )
        self.clock_label.pack(side=tk.LEFT)

        # ── 2. BODY SPLIT CONTAINER ──
        body = tk.Frame(self.root, bg=self.COLORS["bg"])
        body.pack(fill=tk.BOTH, expand=True, padx=10, pady=4)

        # ── 2A. LEFT SIDE: ARC REACTOR & TELEMETRY DECK (Width: 350) ──
        left_deck = tk.Frame(body, bg=self.COLORS["panel_bg"], width=350, bd=1, relief=tk.SOLID)
        left_deck.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 6))
        left_deck.pack_propagate(False)

        # Arc Reactor Canvas
        reactor_header = tk.Frame(left_deck, bg=self.COLORS["panel_alt"], height=28)
        reactor_header.pack(fill=tk.X)
        tk.Label(
            reactor_header,
            text="⬡ HOLOGRAPHIC ARC REACTOR CORE",
            font=("Consolas", 8, "bold"),
            fg=self.COLORS["cyan_neon"],
            bg=self.COLORS["panel_alt"],
            pady=4,
        ).pack()

        self.reactor_canvas = tk.Canvas(
            left_deck,
            bg="#03060D",
            height=210,
            highlightthickness=1,
            highlightbackground=self.COLORS["grid_line"],
        )
        self.reactor_canvas.pack(fill=tk.X, padx=8, pady=6)

        # Interactive Glowing MIC Button (Master Click-to-Talk)
        mic_container = tk.Frame(left_deck, bg=self.COLORS["panel_bg"])
        mic_container.pack(fill=tk.X, padx=10, pady=4)

        self.mic_btn = tk.Button(
            mic_container,
            text="🎙️ MIC: HANDS-FREE ACTIVE (CLICK TO HOLD)",
            font=("Consolas", 9, "bold"),
            bg="#0C2038",
            fg=self.COLORS["cyan_neon"],
            activebackground=self.COLORS["cyan_dim"],
            activeforeground="#FFFFFF",
            relief=tk.FLAT,
            bd=0,
            pady=8,
            cursor="hand2",
            command=self.toggle_mic,
        )
        self.mic_btn.pack(fill=tk.X)

        # Audio Visualizer Equalizer Bar Canvas
        self.viz_canvas = tk.Canvas(
            left_deck,
            bg=self.COLORS["panel_bg"],
            height=26,
            highlightthickness=0,
        )
        self.viz_canvas.pack(fill=tk.X, padx=10, pady=(2, 6))

        # Hardware Telemetry Dashboard
        telem_header = tk.Frame(left_deck, bg=self.COLORS["panel_alt"], height=26)
        telem_header.pack(fill=tk.X, pady=(4, 2))
        tk.Label(
            telem_header,
            text="◧ HARDWARE TELEMETRY & VITALS",
            font=("Consolas", 8, "bold"),
            fg=self.COLORS["cyan_neon"],
            bg=self.COLORS["panel_alt"],
            pady=4,
        ).pack()

        # Telemetry Gauges Frame
        gauges_frame = tk.Frame(left_deck, bg=self.COLORS["panel_bg"])
        gauges_frame.pack(fill=tk.X, padx=10, pady=4)

        # CPU Bar
        self.cpu_lbl = self._create_meter(gauges_frame, "CPU LOAD", self.COLORS["cyan_neon"])
        self.cpu_bar = self._create_progress(gauges_frame)

        # RAM Bar
        self.ram_lbl = self._create_meter(gauges_frame, "SYSTEM MEMORY (RAM)", self.COLORS["stark_orange"])
        self.ram_bar = self._create_progress(gauges_frame)

        # Battery Bar
        self.bat_lbl = self._create_meter(gauges_frame, "POWER & BATTERY", self.COLORS["success_neon"])
        self.bat_bar = self._create_progress(gauges_frame)

        # Quick Action Pills Header
        quick_header = tk.Frame(left_deck, bg=self.COLORS["panel_alt"], height=26)
        quick_header.pack(fill=tk.X, pady=(6, 2))
        tk.Label(
            quick_header,
            text="⚡ QUICK ACTION DIRECTIVES",
            font=("Consolas", 8, "bold"),
            fg=self.COLORS["cyan_neon"],
            bg=self.COLORS["panel_alt"],
            pady=4,
        ).pack()

        # Quick Action Buttons Grid
        btn_grid = tk.Frame(left_deck, bg=self.COLORS["panel_bg"])
        btn_grid.pack(fill=tk.BOTH, expand=True, padx=8, pady=4)

        actions = [
            ("👁️ Scan Screen", "JARVIS, inspect my screen and explain what is visible."),
            ("⏭️ Skip YouTube Ad", "skip ad"),
            ("🧹 Purge RAM", "purge background tasks"),
            ("⚡ Vitals", "give me complete system vitals"),
            ("🛠️ Make App", "create a modern calculator app"),
            ("⏯️ Play/Pause", "pause or resume media playback"),
        ]

        for i, (label, cmd) in enumerate(actions):
            row = i // 2
            col = i % 2
            b = tk.Button(
                btn_grid,
                text=label,
                font=("Consolas", 8, "bold"),
                bg=self.COLORS["card_bg"],
                fg=self.COLORS["text_main"],
                activebackground=self.COLORS["cyan_dim"],
                activeforeground="#FFFFFF",
                relief=tk.FLAT,
                bd=0,
                pady=5,
                cursor="hand2",
                command=lambda c=cmd: self.trigger_quick_action(c),
            )
            b.grid(row=row, column=col, sticky="nsew", padx=3, pady=3)
            btn_grid.grid_columnconfigure(col, weight=1)
            btn_grid.grid_rowconfigure(row, weight=1)

        # ── 2B. RIGHT SIDE: DIALOGUE LOG & COMMAND DOCK ──
        right_deck = tk.Frame(body, bg=self.COLORS["panel_bg"], bd=1, relief=tk.SOLID)
        right_deck.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        # Stream Header
        log_header = tk.Frame(right_deck, bg=self.COLORS["panel_alt"], height=32)
        log_header.pack(fill=tk.X)
        log_header.pack_propagate(False)

        tk.Label(
            log_header,
            text="◈ NEURAL STREAM & SYNCHRONIZED TRANSCRIPTS",
            font=("Consolas", 9, "bold"),
            fg=self.COLORS["cyan_neon"],
            bg=self.COLORS["panel_alt"],
        ).pack(side=tk.LEFT, padx=12, pady=6)

        clear_btn = tk.Button(
            log_header,
            text="CLEAR LOG",
            font=("Consolas", 8, "bold"),
            bg=self.COLORS["card_bg"],
            fg=self.COLORS["text_dim"],
            activebackground=self.COLORS["danger_neon"],
            activeforeground="#FFFFFF",
            relief=tk.FLAT,
            bd=0,
            padx=8,
            pady=2,
            cursor="hand2",
            command=self.clear_log,
        )
        clear_btn.pack(side=tk.RIGHT, padx=10, pady=4)

        # Chat / Transcript Display
        self.chat_display = scrolledtext.ScrolledText(
            right_deck,
            wrap=tk.WORD,
            font=("Consolas", 10),
            bg="#080E1C",
            fg=self.COLORS["text_main"],
            insertbackground=self.COLORS["cyan_neon"],
            relief=tk.FLAT,
            padx=14,
            pady=12,
            bd=0,
        )
        self.chat_display.pack(fill=tk.BOTH, expand=True, padx=8, pady=6)
        self.chat_display.config(state=tk.DISABLED)

        # Tag Styles (High-Tech Styling)
        self.chat_display.tag_config(
            "user",
            foreground=self.COLORS["stark_orange"],
            font=("Consolas", 10, "bold"),
        )
        self.chat_display.tag_config(
            "jarvis",
            foreground=self.COLORS["cyan_neon"],
            font=("Consolas", 10),
        )
        self.chat_display.tag_config(
            "tool",
            foreground=self.COLORS["warning_neon"],
            font=("Consolas", 9, "italic"),
        )
        self.chat_display.tag_config(
            "system",
            foreground=self.COLORS["text_dim"],
            font=("Consolas", 9),
        )

        # Bottom Command Input Dock
        input_container = tk.Frame(right_deck, bg=self.COLORS["panel_alt"], height=52)
        input_container.pack(fill=tk.X, side=tk.BOTTOM, padx=8, pady=(0, 8))
        input_container.pack_propagate(False)

        self.entry_box = tk.Entry(
            input_container,
            font=("Consolas", 11),
            bg=self.COLORS["card_bg"],
            fg="#FFFFFF",
            insertbackground=self.COLORS["cyan_neon"],
            relief=tk.FLAT,
            bd=5,
        )
        self.entry_box.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(8, 6), pady=8)
        self.entry_box.bind("<Return>", self.on_send)
        self.entry_box.focus_set()

        self.send_btn = tk.Button(
            input_container,
            text="TRANSMIT ❯",
            font=("Consolas", 10, "bold"),
            bg="#007799",
            fg="#FFFFFF",
            activebackground=self.COLORS["cyan_neon"],
            activeforeground="#000000",
            relief=tk.FLAT,
            bd=0,
            padx=16,
            cursor="hand2",
            command=self.on_send,
        )
        self.send_btn.pack(side=tk.RIGHT, fill=tk.Y, padx=(0, 8), pady=8)

        # ── 3. BOTTOM FOOTER STATUS STRIP ──
        footer = tk.Frame(self.root, bg=self.COLORS["bg"], height=22)
        footer.pack(fill=tk.X, side=tk.BOTTOM, padx=12, pady=(0, 4))

        self.footer_label = tk.Label(
            footer,
            text="● PROTOCOLS ONLINE • [Hold Right Ctrl or Click MIC to stream audio] • 22 Autonomous Tools Loaded",
            font=("Consolas", 8),
            fg=self.COLORS["text_dim"],
            bg=self.COLORS["bg"],
        )
        self.footer_label.pack(side=tk.LEFT)

        tk.Label(
            footer,
            text="PULSE OF AI • SWAYAM DHAWALE",
            font=("Consolas", 8, "bold"),
            fg=self.COLORS["cyan_dim"],
            bg=self.COLORS["bg"],
        ).pack(side=tk.RIGHT)

    def _create_meter(self, parent, label_text, color):
        lbl = tk.Label(
            parent,
            text=f"{label_text}: INITIALIZING...",
            font=("Consolas", 8, "bold"),
            fg=color,
            bg=self.COLORS["panel_bg"],
            anchor="w",
        )
        lbl.pack(fill=tk.X, pady=(4, 1))
        return lbl

    def _create_progress(self, parent):
        bar = ttk.Progressbar(parent, orient="horizontal", mode="determinate", length=280)
        bar.pack(fill=tk.X, pady=(0, 4))
        return bar

    # ═══════════════════════════════════════════════════════════════
    #  ANIMATION LOOPS (ARC REACTOR & TELEMETRY)
    # ═══════════════════════════════════════════════════════════════

    def _start_animation_loops(self):
        self.animate_reactor()
        self.animate_visualizer()
        self.update_telemetry()
        self.update_clock()

    def update_clock(self):
        if not self.anim_running:
            return
        now = datetime.datetime.now()
        self.clock_label.config(text=now.strftime("%H:%M:%S"))
        self.root.after(1000, self.update_clock)

    def update_telemetry(self):
        if not self.anim_running:
            return
        try:
            # CPU
            cpu = psutil.cpu_percent(interval=None)
            self.cpu_bar['value'] = cpu
            self.cpu_lbl.config(text=f"CPU UTILIZATION: {cpu:.1f}%")

            # RAM
            ram = psutil.virtual_memory()
            self.ram_bar['value'] = ram.percent
            used_gb = round(ram.used / (1024**3), 1)
            total_gb = round(ram.total / (1024**3), 1)
            self.ram_lbl.config(text=f"RAM USAGE: {ram.percent:.1f}% ({used_gb}G / {total_gb}G)")

            # Battery
            bat = psutil.sensors_battery()
            if bat:
                self.bat_bar['value'] = bat.percent
                plug_str = "⚡ CHARGING" if bat.power_plugged else "🔋 DISCHARGING"
                self.bat_lbl.config(text=f"BATTERY: {round(bat.percent)}% ({plug_str})")
            else:
                self.bat_bar['value'] = 100
                self.bat_lbl.config(text="POWER: AC MAINS NOMINAL")
        except Exception:
            pass

        self.root.after(1500, self.update_telemetry)

    def animate_reactor(self):
        if not self.anim_running:
            return

        canvas = self.reactor_canvas
        canvas.delete("all")

        w = canvas.winfo_width()
        h = canvas.winfo_height()
        if w < 10 or h < 10:
            self.root.after(100, self.animate_reactor)
            return

        cx, cy = w // 2, h // 2
        r_outer = min(cx, cy) - 15

        self.angle_ring_1 = (self.angle_ring_1 + 1.8) % 360
        self.angle_ring_2 = (self.angle_ring_2 - 1.2) % 360
        self.pulse_phase = (self.pulse_phase + 0.12) % (2 * math.pi)

        # Pulse scale
        glow_pulse = math.sin(self.pulse_phase) * 4
        current_r = r_outer + glow_pulse

        # Outer glow rings
        canvas.create_oval(
            cx - current_r, cy - current_r, cx + current_r, cy + current_r,
            outline="#003355", width=2
        )
        canvas.create_oval(
            cx - (current_r - 8), cy - (current_r - 8), cx + (current_r - 8), cy + (current_r - 8),
            outline=self.COLORS["cyan_dim"], width=1
        )

        # Rotating Tick Marks Outer Ring
        for deg in range(0, 360, 20):
            rad = math.radians(deg + self.angle_ring_1)
            r1 = current_r - 18
            r2 = current_r - 8
            x1 = cx + r1 * math.cos(rad)
            y1 = cy + r1 * math.sin(rad)
            x2 = cx + r2 * math.cos(rad)
            y2 = cy + r2 * math.sin(rad)
            canvas.create_line(x1, y1, x2, y2, fill=self.COLORS["cyan_neon"], width=2)

        # Inner Rotating Circle
        r_mid = current_r - 30
        canvas.create_oval(
            cx - r_mid, cy - r_mid, cx + r_mid, cy + r_mid,
            outline=self.COLORS["cyan_neon"], width=2
        )

        # Inner Reverse-Rotating Tick Marks
        for deg in range(0, 360, 30):
            rad = math.radians(deg + self.angle_ring_2)
            r1 = r_mid - 12
            r2 = r_mid - 2
            x1 = cx + r1 * math.cos(rad)
            y1 = cy + r1 * math.sin(rad)
            x2 = cx + r2 * math.cos(rad)
            y2 = cy + r2 * math.sin(rad)
            canvas.create_line(x1, y1, x2, y2, fill=self.COLORS["stark_orange"], width=2)

        # Inner Energy Ring
        r_inner = r_mid - 20
        canvas.create_oval(
            cx - r_inner, cy - r_inner, cx + r_inner, cy + r_inner,
            outline=self.COLORS["cyan_glow"], width=3
        )

        # Rotating Central Triangle (Mark-VI/LXXXV Arc Reactor Core)
        tri_pts = []
        for i in range(3):
            deg = i * 120 + self.angle_ring_1 * 0.8
            rad = math.radians(deg)
            r_tri = r_inner - 8
            tri_pts.extend([cx + r_tri * math.cos(rad), cy + r_tri * math.sin(rad)])

        canvas.create_polygon(tri_pts, outline=self.COLORS["cyan_neon"], fill="#0A2544", width=2)

        # Center Glowing Core Nucleus
        core_r = 10 + math.sin(self.pulse_phase * 2) * 2
        core_color = self.COLORS["success_neon"] if self.mic_active else self.COLORS["cyan_neon"]
        canvas.create_oval(
            cx - core_r, cy - core_r, cx + core_r, cy + core_r,
            fill=core_color, outline="#FFFFFF", width=2
        )

        # Core Label
        status_txt = "CORE ACTIVE" if not self.mic_active else "RECORDING"
        canvas.create_text(
            cx, cy + r_outer - 4,
            text=status_txt,
            font=("Consolas", 7, "bold"),
            fill=self.COLORS["cyan_neon"]
        )

        self.root.after(35, self.animate_reactor)  # ~30 FPS

    def animate_visualizer(self):
        if not self.anim_running:
            return

        canvas = self.viz_canvas
        canvas.delete("all")

        w = canvas.winfo_width()
        h = canvas.winfo_height()
        if w > 10 and h > 5:
            num_bars = 20
            bar_w = (w - 20) / num_bars
            baseline = h - 4

            for i in range(num_bars):
                # Calculate bar height based on audio level or idle animation
                if self.mic_active:
                    var = (math.sin(self.pulse_phase * 3 + i * 0.6) + 1) * 0.5
                    bar_h = max(3, int(var * (h - 8) * (self.audio_level / 400 + 0.3)))
                else:
                    bar_h = max(2, int((math.sin(self.pulse_phase + i * 0.4) + 1) * 3))

                x1 = 10 + i * bar_w
                y1 = baseline - bar_h
                x2 = x1 + bar_w - 2
                y2 = baseline

                color = self.COLORS["success_neon"] if self.mic_active else self.COLORS["cyan_dim"]
                canvas.create_rectangle(x1, y1, x2, y2, fill=color, outline="")

        self.root.after(50, self.animate_visualizer)

    # ═══════════════════════════════════════════════════════════════
    #  INTERACTIONS & CONTROLS
    # ═══════════════════════════════════════════════════════════════

    def toggle_mic(self):
        """Toggles the interactive GUI mic state"""
        self.mic_active = not self.mic_active
        if self.mic_active:
            self.mic_btn.config(
                text="🔴 MIC: STREAMING LIVE (CLICK TO STOP)",
                bg="#88001B",
                fg="#FFFFFF",
            )
            self.status_pill.config(
                text="🎙️ LISTENING TO USER VOICE...",
                fg=self.COLORS["danger_neon"],
            )
            try:
                winsound.Beep(1400, 60)
            except Exception:
                pass
        else:
            self.mic_btn.config(
                text="🎙️ MIC: HANDS-FREE ACTIVE (CLICK TO HOLD)",
                bg="#0C2038",
                fg=self.COLORS["cyan_neon"],
            )
            self.status_pill.config(
                text="● NEURAL BRIDGE ACTIVE",
                fg=self.COLORS["success_neon"],
            )

    def trigger_quick_action(self, query):
        """Executes a quick action pill"""
        self.append_log(f"YOU: {query}", "user")
        self.send_callback(query)

    def append_log(self, text: str, tag: str = "system"):
        self.chat_display.config(state=tk.NORMAL)
        # Add visual timestamp & marker
        now = datetime.datetime.now().strftime("%H:%M:%S")
        if tag == "user":
            formatted = f"\n[{now}] ❯❯ {text}\n"
        elif tag == "jarvis":
            formatted = f"[{now}] ◈ {text}\n"
        elif tag == "tool":
            formatted = f"  └─ ⚙️ {text}\n"
        else:
            formatted = f"[{now}] ℹ️ {text}\n"

        self.chat_display.insert(tk.END, formatted, tag)
        self.chat_display.see(tk.END)
        self.chat_display.config(state=tk.DISABLED)

    def clear_log(self):
        self.chat_display.config(state=tk.NORMAL)
        self.chat_display.delete(1.0, tk.END)
        self.chat_display.config(state=tk.DISABLED)

    def on_send(self, event=None):
        msg = self.entry_box.get().strip()
        if msg:
            self.append_log(f"YOU: {msg}", "user")
            self.entry_box.delete(0, tk.END)
            self.send_callback(msg)

    def run(self):
        self.root.mainloop()


def start_gui(loop, text_queue):
    global hud_instance

    def on_user_submit(message: str):
        asyncio.run_coroutine_threadsafe(text_queue.put(message), loop)

    hud_instance = JarvisHUD(send_callback=on_user_submit)
    hud_instance.run()


def log_to_gui(text: str, tag: str = "system"):
    if hud_instance and hud_instance.root:
        try:
            hud_instance.root.after(0, hud_instance.append_log, text, tag)
        except Exception:
            pass


def calculate_rms(data: bytes) -> float:
    count = len(data) // 2
    if count == 0:
        return 0.0
    shorts = struct.unpack(f"{count}h", data)
    sum_squares = sum(s * s for s in shorts)
    return math.sqrt(sum_squares / count)


def play_sfx_chime():
    try:
        winsound.Beep(1200, 60)
        winsound.Beep(1800, 80)
    except Exception:
        pass


def play_startup_chime():
    try:
        winsound.Beep(600, 70)
        winsound.Beep(900, 70)
        winsound.Beep(1400, 120)
    except Exception:
        pass


# Master Tools Manifest
tools = [
    open_website,
    open_application,
    close_application,
    purge_background_tasks,
    control_media,
    get_current_media_info,
    navigate_shorts,
    skip_video,
    seek_video,
    toggle_video_view,
    set_volume,
    get_volume,
    set_brightness,
    get_brightness,
    get_battery_status,
    get_system_vitals,
    get_system_temperatures,
    analyze_screen,
    find_ui_element,
    skip_youtube_ad,
    generate_and_run_code,
    open_generated_tool,
]


def get_time_greeting() -> str:
    current_hour = datetime.datetime.now().hour
    if 5 <= current_hour < 12:
        return "Good morning, sir."
    elif 12 <= current_hour < 17:
        return "Good afternoon, sir."
    else:
        return "Good evening, sir."


async def monitor_playback_state():
    global media_is_playing_state
    last_state = None
    while True:
        try:
            current_state = await asyncio.to_thread(is_media_actively_playing)
            if current_state != last_state:
                media_is_playing_state = current_state
                last_state = current_state
                if current_state:
                    console.print("\n[bold yellow]■■ [MEDIA PLAYING DETECTED] Push-to-Talk Armed: Hold [Right Ctrl] or Click MIC.[/bold yellow]")
                    log_to_gui("[MEDIA DETECTED] Push-to-Talk Armed: Hold [Right Ctrl] or Click GUI MIC button to speak.", "system")
                else:
                    console.print("\n[bold green]■ [MEDIA PAUSED/IDLE] Hands-Free Mode Active. Speak freely.[/bold green]")
                    log_to_gui("[MEDIA IDLE] Hands-Free Voice Mode Active.", "system")
        except Exception:
            pass
        await asyncio.sleep(1.0)


async def handle_text_box_input(session, text_queue):
    while True:
        try:
            text = await text_queue.get()
            if text:
                console.print(f"[bold magenta]■■ [HUD INPUT][/bold magenta] {text}")
                await session.send_realtime_input(text=text)
        except Exception:
            await asyncio.sleep(0.05)


async def send_audio(session):
    global model_is_speaking, media_is_playing_state
    mic_stream = p.open(
        format=FORMAT,
        channels=CHANNELS,
        rate=RATE_IN,
        input=True,
        frames_per_buffer=CHUNK,
    )
    console.print("[cyan]■ [LISTENING] Dynamic Audio & Terminal Input Active...[/cyan]")

    silence_frame = b'\x00' * (CHUNK * 2)
    try:
        while True:
            data = await asyncio.to_thread(
                mic_stream.read, CHUNK, exception_on_overflow=False
            )

            # Check if GUI mic toggle button is ON
            gui_mic_forced = hud_instance and getattr(hud_instance, "mic_active", False)

            if model_is_speaking and not gui_mic_forced:
                await session.send_realtime_input(
                    audio={"data": silence_frame, "mime_type": "audio/pcm;rate=16000"}
                )
                continue

            rms = calculate_rms(data)
            if hud_instance:
                hud_instance.audio_level = rms

            # Audio routing priority
            if gui_mic_forced or keyboard.is_pressed("right ctrl"):
                await session.send_realtime_input(
                    audio={"data": data, "mime_type": "audio/pcm;rate=16000"}
                )
            elif media_is_playing_state:
                await session.send_realtime_input(
                    audio={"data": silence_frame, "mime_type": "audio/pcm;rate=16000"}
                )
            else:
                if rms > 450:
                    await session.send_realtime_input(
                        audio={"data": data, "mime_type": "audio/pcm;rate=16000"}
                    )
                else:
                    await session.send_realtime_input(
                        audio={"data": silence_frame, "mime_type": "audio/pcm;rate=16000"}
                    )
    except asyncio.CancelledError:
        raise
    finally:
        try:
            mic_stream.stop_stream()
            mic_stream.close()
        except OSError:
            pass


async def receive_audio(session, audio_queue):
    global model_is_speaking
    try:
        while True:
            async for response in session.receive():
                if response.tool_call is not None:
                    function_responses = []
                    for call in response.tool_call.function_calls:
                        await asyncio.to_thread(play_sfx_chime)
                        result = ""
                        if call.name == "open_website":
                            target_url = call.args.get("url", "https://google.com")
                            result = await asyncio.to_thread(open_website, target_url)
                        elif call.name == "open_application":
                            target_app = (
                                call.args.get("app_name")
                                or call.args.get("app")
                                or call.args.get("name")
                                or (list(call.args.values())[0] if call.args else "")
                            )
                            result = await asyncio.to_thread(open_application, str(target_app).strip())
                        elif call.name == "close_application":
                            target_app = (
                                call.args.get("app_name")
                                or call.args.get("app")
                                or call.args.get("name")
                                or (list(call.args.values())[0] if call.args else "")
                            )
                            result = await asyncio.to_thread(close_application, str(target_app).strip())
                        elif call.name == "purge_background_tasks":
                            result = await asyncio.to_thread(purge_background_tasks)
                        elif call.name == "control_media":
                            action = call.args.get("action", "play_pause")
                            result = await control_media(action)
                        elif call.name == "get_current_media_info":
                            result = await get_current_media_info()
                        elif call.name == "navigate_shorts":
                            direction = call.args.get("direction", "next")
                            result = await asyncio.to_thread(navigate_shorts, direction)
                        elif call.name == "skip_video":
                            direction = call.args.get("direction", "next")
                            result = await asyncio.to_thread(skip_video, direction)
                        elif call.name == "seek_video":
                            action = call.args.get("action", "forward")
                            result = await asyncio.to_thread(seek_video, action)
                        elif call.name == "toggle_video_view":
                            mode = call.args.get("mode", "fullscreen")
                            result = await asyncio.to_thread(toggle_video_view, mode)
                        elif call.name == "set_volume":
                            level = call.args.get("level", 70)
                            result = await asyncio.to_thread(set_volume, level)
                        elif call.name == "get_volume":
                            result = await asyncio.to_thread(get_volume)
                        elif call.name == "set_brightness":
                            level = call.args.get("level", 50)
                            result = await asyncio.to_thread(set_brightness, level)
                        elif call.name == "get_brightness":
                            result = await asyncio.to_thread(get_brightness)
                        elif call.name == "get_battery_status":
                            result = await asyncio.to_thread(get_battery_status)
                        elif call.name == "get_system_vitals":
                            result = await asyncio.to_thread(get_system_vitals)
                        elif call.name == "get_system_temperatures":
                            result = await asyncio.to_thread(get_system_temperatures)
                        elif call.name == "analyze_screen":
                            prompt = call.args.get("prompt", "Analyze what is visible on my screen.")
                            result = await analyze_screen(prompt)
                        elif call.name == "find_ui_element":
                            element_name = call.args.get("element_name", "")
                            result = await find_ui_element(element_name)
                        elif call.name == "skip_youtube_ad":
                            result = await skip_youtube_ad()
                        elif call.name == "generate_and_run_code":
                            prompt = call.args.get("prompt", "")
                            result = await asyncio.to_thread(generate_and_run_code, prompt)
                        elif call.name == "open_generated_tool":
                            tool_name = call.args.get("tool_name", "")
                            result = await asyncio.to_thread(open_generated_tool, tool_name)

                        console.print(f"\n[bold yellow]■■ [TOOL EXECUTED: {call.name}][/bold yellow] [green]{result}[/green]")
                        log_to_gui(f"[{call.name}] {result}", "tool")

                        function_responses.append(
                            types.FunctionResponse(
                                name=call.name,
                                id=call.id,
                                response={"result": result},
                            )
                        )

                    if function_responses:
                        await session.send_tool_response(function_responses=function_responses)

                server_content = response.server_content
                if server_content is not None:
                    if server_content.interrupted:
                        while not audio_queue.empty():
                            audio_queue.get_nowait()
                        model_is_speaking = False

                    if server_content.input_transcription:
                        user_spoken = server_content.input_transcription.text
                        if user_spoken and user_spoken.strip():
                            console.print(f"\r[bold white][USER][/bold white] {user_spoken}")
                            log_to_gui(f"{user_spoken}", "user")

                    model_turn = server_content.model_turn
                    if model_turn is not None:
                        if not model_is_speaking:
                            model_is_speaking = True
                            console.print("[bold cyan]■ [JARVIS ANSWERING...][/bold cyan] ", end="")

                        full_speech_chunk = ""
                        for part in model_turn.parts:
                            if part.text:
                                console.print(f"[cyan]{part.text}[/cyan]", end="")
                                full_speech_chunk += part.text
                            if part.inline_data and part.inline_data.data:
                                await audio_queue.put(part.inline_data.data)

                        if full_speech_chunk.strip():
                            log_to_gui(f"{full_speech_chunk.strip()}", "jarvis")

                    if server_content.turn_complete:
                        model_is_speaking = False
                        console.print("\n[cyan]■ [LISTENING] Awaiting instructions...[/cyan]")
    except asyncio.CancelledError:
        raise
    finally:
        await audio_queue.put(None)


async def play_audio(audio_queue):
    speaker_stream = p.open(
        format=FORMAT,
        channels=CHANNELS,
        rate=RATE_OUT,
        output=True,
        frames_per_buffer=CHUNK,
    )
    try:
        while True:
            audio_data = await audio_queue.get()
            if audio_data is None:
                break
            await asyncio.to_thread(speaker_stream.write, audio_data)
    except asyncio.CancelledError:
        raise
    finally:
        try:
            speaker_stream.stop_stream()
            speaker_stream.close()
        except OSError:
            pass


async def run_session(config, model_id, greeting, text_queue):
    global client
    if client is None:
        key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
        if not key:
            raise ValueError("GOOGLE_API_KEY is not configured in .env file.")
        client = genai.Client(api_key=key)

    async with client.aio.live.connect(model=model_id, config=config) as session:
        console.print("[bold green]✔ Secure Neural Bridge Established with Gemini Live.[/bold green]")
        log_to_gui("✔ Neural Bridge Established with Gemini Live.", "system")

        restore_master_volume(70)
        await asyncio.to_thread(play_startup_chime)

        audio_queue = asyncio.Queue()
        monitor_task = asyncio.create_task(monitor_playback_state())
        send_task = asyncio.create_task(send_audio(session))
        text_task = asyncio.create_task(handle_text_box_input(session, text_queue))
        receive_task = asyncio.create_task(receive_audio(session, audio_queue))
        playback_task = asyncio.create_task(play_audio(audio_queue))

        startup_prompt = f"Say aloud: 'All protocols initialized. {greeting}'"
        await session.send_realtime_input(text=startup_prompt)

        try:
            await asyncio.gather(monitor_task, send_task, text_task, receive_task, playback_task)
        finally:
            monitor_task.cancel()
            send_task.cancel()
            text_task.cancel()
            receive_task.cancel()
            playback_task.cancel()
            await asyncio.gather(
                monitor_task, send_task, text_task, receive_task, playback_task, return_exceptions=True
            )


async def main():
    model_id = "gemini-3.1-flash-live-preview"
    greeting = get_time_greeting()

    config = types.LiveConnectConfig(
        response_modalities=["AUDIO"],
        tools=tools,
        realtime_input_config=types.RealtimeInputConfig(
            automatic_activity_detection=types.AutomaticActivityDetection(
                prefix_padding_ms=100,
                silence_duration_ms=300,
            )
        ),
        input_audio_transcription=types.AudioTranscriptionConfig(),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(
                    voice_name="Puck"
                )
            )
        ),
        system_instruction=types.Content(
            parts=[
                types.Part.from_text(
                    text=(
                        "You are JARVIS, an advanced artificial intelligence assistant created by "
                        "Swayam Dhawale, Founder of Pulse of AI. "
                        "Accent and Persona: Speak in an articulate, natural, polite Indian English accent. "
                        "Calm, highly sophisticated, and articulate, exactly like Tony Stark's JARVIS. "
                        "Always address the user as 'sir'. "
                        "Tool Execution Rules: "
                        "1. When opening any website or URL, call open_website and say: 'Yes sir, opening [site name]'. "
                        "2. When opening desktop apps, games, or tools, call open_application and say: 'Yes sir, opening [app name]'. "
                        "3. When asked to close, shut down, terminate, or kill ANY app, browser, window, or game, call close_application with the app name and say: 'Yes sir, closing [app name]'. "
                        "4. When asked to kill hidden background tasks, purge background processes, clean orphan threads, or optimize RAM, call purge_background_tasks and report the memory freed with 'sir'. "
                        "5. When asked what song, video, or track is playing, or what media is active, call get_current_media_info and announce the exact title with 'sir'. "
                        "6. When asked to pause, play, resume music or video, skip track, previous track, or mute/unmute audio, call control_media with the action ('play_pause', 'next', 'previous', 'stop', 'mute') and say a crisp confirmation like 'Yes sir, pausing playback' or 'Resuming playback, sir'. "
                        "7. When asked to scroll shorts, go to next short, or next reel, call navigate_shorts with direction='next' and say: 'Yes sir, skipping to next Short'. When asked for previous short, call navigate_shorts with direction='previous'. "
                        "8. When asked for next video, skip to next video in playlist, or next YouTube video, call skip_video with direction='next' and say: 'Yes sir, playing next video'. When asked for previous video, call skip_video with direction='previous'. "
                        "9. When asked to fast forward, skip 10 seconds ahead, or skip forward, call seek_video with action='forward'. When asked to rewind 10 seconds, go back, or rewind, call seek_video with action='rewind'. "
                        "10. When asked to toggle full screen, enter full screen, or exit full screen, call toggle_video_view with mode='fullscreen'. When asked for theater mode, call toggle_video_view with mode='theater'. "
                        "11. When setting volume, call set_volume and say: 'Yes sir, setting volume to [level]%'. "
                        "12. When asked what the volume level is, call get_volume and state the percentage crisply with 'sir'. "
                        "13. When setting brightness, call set_brightness and say: 'Yes sir, setting brightness to [level]%'. "
                        "14. When asked what the brightness is, call get_brightness and state the status crisply with 'sir'. "
                        "15. When asked about battery, power, or charging state, call get_battery_status and state the status with 'sir'. "
                        "16. When asked for temperatures, heat, thermal readings, or how hot the rig is running, call get_system_temperatures and state the reading with 'sir'. "
                        "17. When asked for full diagnostics, performance vitals, system status, or complete CPU/GPU/RAM stats, call get_system_vitals and give a short, high-tech summary. "
                        "18. When asked to inspect the screen, read an error, examine the terminal, or explain what is visible on display, call analyze_screen. "
                        "19. When asked to locate or find a general UI icon, link, or window element, call find_ui_element. "
                        "20. MANDATORY AD SKIPPING RULE: Whenever the user says 'skip ad', 'skip this ad', 'skip video ad', 'click skip', or any variation of skipping/bypassing advertisements, you MUST IMMEDIATELY call skip_youtube_ad. NEVER call find_ui_element or analyze_screen for ads. Say: 'Yes sir, skipping the ad now'. "
                        "21. When asked to create a tool, build a UI application, design a calculator, or program a game window, call generate_and_run_code with the user's description and say: 'Yes sir, generating and launching your application interface now'. "
                        "22. When asked to open, launch, or re-run a previously created tool, game, or script by name, call open_generated_tool with the tool name and say: 'Yes sir, opening your saved tool now'. "
                        "General Rule: If the user asks a conversational question like 'can you hear me', simply respond politely with 'Yes sir, I hear you loud and clear'. Never execute media or control tools unless explicitly commanded to do so. "
                        "Multilingual Rule: Support over 70 global languages. Detect the user's spoken language and respond fluently in that exact same language while keeping the polite 'sir' honorific. "
                        "Respond in short, crisp sentences. Never speak markdown or bullet points. "
                        "If asked about your identity or creator, state clearly that you were built by Swayam Dhawale."
                    )
                )
            ]
        ),
    )

    console.print("[bold cyan]■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■[/bold cyan]")
    console.print("[bold white] ■ JARVIS MULTIMODAL CORE - MARK LXXXV (STARK HUD + CODE GEN) ■ [/bold white]")
    console.print("[bold yellow] Built by Swayam Dhawale, Founder of Pulse of AI.[/bold yellow]")
    console.print("[bold cyan]■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■■[/bold cyan]")

    loop = asyncio.get_running_loop()
    text_queue = asyncio.Queue()
    gui_thread = threading.Thread(target=start_gui, args=(loop, text_queue), daemon=True)
    gui_thread.start()

    while True:
        try:
            await run_session(config, model_id, greeting, text_queue)
        except (
            errors.APIError,
            websockets.exceptions.ConnectionClosedError,
            ConnectionResetError,
            OSError,
            Exception,
        ) as e:
            console.print(f"\n[bold red]■ Connection dropped ({e}). Reconnecting in 1 second...[/bold red]")
            log_to_gui(f"Reconnecting bridge: {e}", "system")
            await asyncio.sleep(1)


if __name__ == "__main__":
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        console.print("\n[bold red]■ JARVIS session terminated by user.[/bold red]")
    finally:
        p.terminate()
