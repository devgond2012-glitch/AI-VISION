"""
╔══════════════════════════════════════════════════════════════╗
║          J.A.R.V.I.S - Command Processor                     ║
║      Voice commands ko samjho aur execute karo               ║
╚══════════════════════════════════════════════════════════════╝
"""

import re
import os
from typing import Optional, Tuple


class CommandProcessor:
    """Voice commands ko process karne wala engine"""

    def __init__(self, system_controller, info_utils, ai_brain):
        self.sys = system_controller
        self.info = info_utils
        self.ai = ai_brain
        self.user_name = os.getenv("USER_NAME", "Sir")

        # Command patterns
        self.commands = {
            # ── TIME & DATE ──
            "time": self._handle_time,
            "date": self._handle_date,
            "day": self._handle_day,
            "datetime": self._handle_full_datetime,
            
            # ── APPS ──
            "open": self._handle_open,
            "close": self._handle_close,
            "launch": self._handle_open,
            "start": self._handle_open,
            
            # ── WEB ──
            "search": self._handle_search,
            "google": self._handle_google,
            "youtube": self._handle_youtube,
            "play": self._handle_play,
            "website": self._handle_website,
            "open youtube": self._handle_youtube_open,
            
            # ── SYSTEM INFO ──
            "system": self._handle_system_info,
            "battery": self._handle_battery,
            "cpu": self._handle_cpu,
            "ram": self._handle_ram,
            "memory": self._handle_ram,
            
            # ── POWER ──
            "shutdown": self._handle_shutdown,
            "restart": self._handle_restart,
            "sleep": self._handle_sleep,
            "lock": self._handle_lock,
            "cancel shutdown": self._handle_cancel_shutdown,
            
            # ── VOLUME ──
            "volume up": self._handle_volume_up,
            "volume down": self._handle_volume_down,
            "mute": self._handle_mute,
            "unmute": self._handle_mute,
            
            # ── SCREENSHOT ──
            "screenshot": self._handle_screenshot,
            "capture screen": self._handle_screenshot,
            
            # ── WIKIPEDIA ──
            "wikipedia": self._handle_wikipedia,
            "tell me about": self._handle_wikipedia,
            "who is": self._handle_wikipedia,
            "what is": self._handle_what_is,
            
            # ── WEATHER ──
            "weather": self._handle_weather,
            
            # ── CALCULATOR ──
            "calculate": self._handle_calculate,
            "what is": self._handle_what_is,
            
            # ── NEWS ──
            "news": self._handle_news,
            "headlines": self._handle_news,
            
            # ── FUN ──
            "joke": self._handle_joke,
            "motivate": self._handle_motivation,
            "motivation": self._handle_motivation,
            "quote": self._handle_motivation,
            "flip coin": self._handle_coin,
            "roll dice": self._handle_dice,
            "random number": self._handle_random,
            
            # ── JARVIS IDENTITY ──
            "your name": self._handle_name,
            "who are you": self._handle_identity,
            "hello": self._handle_hello,
            "hi": self._handle_hello,
            "hey": self._handle_hello,
            "how are you": self._handle_how_are_you,
            "help": self._handle_help,
            "what can you do": self._handle_help,
            
            # ── MEMORY ──
            "remember": self._handle_remember,
            "my name is": self._handle_set_name,
            
            # ── EXIT ──
            "exit": self._handle_exit,
            "quit": self._handle_exit,
            "goodbye": self._handle_exit,
            "bye": self._handle_exit,
            "stop": self._handle_exit,
            "offline": self._handle_exit,
            
            # ── CLIPBOARD ──
            "clipboard": self._handle_clipboard,
        }

    def process(self, query: str) -> Tuple[str, bool]:
        """
        Command process karo.
        Returns: (response_text, should_exit)
        """
        if not query:
            return "", False
        
        query_lower = query.lower().strip()
        
        # Exact / partial command match
        for command, handler in self.commands.items():
            if command in query_lower:
                response = handler(query_lower)
                
                # Exit check
                if command in ["exit", "quit", "goodbye", "bye", "stop", "offline"]:
                    return response, True
                
                return response, False
        
        # Koi command match nahi mila - AI Brain se poochho
        return self._handle_ai_query(query), False

    # ══════════════════════════════════════════════
    #  HANDLERS
    # ══════════════════════════════════════════════

    def _handle_time(self, query):
        return self.info.get_time()

    def _handle_date(self, query):
        return self.info.get_date()

    def _handle_day(self, query):
        return self.info.get_day()

    def _handle_full_datetime(self, query):
        return self.info.get_full_datetime()

    def _handle_open(self, query):
        # "open chrome", "open youtube", "open notepad"
        app = self._extract_after(query, ["open", "launch", "start"])
        
        # Website check
        websites = {
            "youtube": "https://youtube.com",
            "google": "https://google.com",
            "github": "https://github.com",
            "gmail": "https://gmail.com",
            "whatsapp": "https://web.whatsapp.com",
            "netflix": "https://netflix.com",
            "amazon": "https://amazon.in",
            "flipkart": "https://flipkart.com",
            "instagram": "https://instagram.com",
            "twitter": "https://twitter.com",
            "facebook": "https://facebook.com",
            "linkedin": "https://linkedin.com",
            "stackoverflow": "https://stackoverflow.com",
            "reddit": "https://reddit.com",
        }
        
        for site, url in websites.items():
            if site in app:
                return self.sys.open_website(url)
        
        return self.sys.open_application(app)

    def _handle_close(self, query):
        app = self._extract_after(query, ["close", "kill"])
        return self.sys.close_application(app)

    def _handle_search(self, query):
        # "search X on google/youtube"
        if "youtube" in query:
            search_term = self._extract_search_term(query, "youtube")
            return self.sys.search_youtube(search_term)
        else:
            search_term = self._extract_search_term(query, "google")
            return self.sys.search_google(search_term)

    def _handle_google(self, query):
        # "google something" or "search on google"
        term = self._extract_after(query, ["google", "search for", "search"])
        if term:
            return self.sys.search_google(term)
        return self.sys.open_website("https://google.com")

    def _handle_youtube(self, query):
        # "youtube something"
        term = self._extract_after(query, ["youtube", "on youtube"])
        if term and term != "youtube":
            return self.sys.search_youtube(term)
        return self.sys.open_website("https://youtube.com")

    def _handle_youtube_open(self, query):
        return self.sys.open_website("https://youtube.com")

    def _handle_play(self, query):
        # "play something on youtube"
        term = query.replace("play", "").replace("on youtube", "").strip()
        if term:
            return self.sys.play_youtube(term)
        return "Please specify what to play, Sir."

    def _handle_website(self, query):
        # "open website example.com"
        url = self._extract_after(query, ["website", "open", "go to"])
        return self.sys.open_website(url)

    def _handle_system_info(self, query):
        return self.sys.get_system_info()

    def _handle_battery(self, query):
        return self.sys.get_battery_status()

    def _handle_cpu(self, query):
        return self.sys.get_cpu_usage()

    def _handle_ram(self, query):
        return self.sys.get_ram_usage()

    def _handle_shutdown(self, query):
        if "cancel" in query or "abort" in query:
            return self.sys.cancel_shutdown()
        
        # Delay check
        delay = 30
        numbers = re.findall(r'\d+', query)
        if numbers:
            delay = int(numbers[0])
        
        return self.sys.shutdown(delay)

    def _handle_restart(self, query):
        return self.sys.restart()

    def _handle_sleep(self, query):
        return self.sys.sleep()

    def _handle_lock(self, query):
        return self.sys.lock_screen()

    def _handle_cancel_shutdown(self, query):
        return self.sys.cancel_shutdown()

    def _handle_volume_up(self, query):
        return self.sys.volume_up()

    def _handle_volume_down(self, query):
        return self.sys.volume_down()

    def _handle_mute(self, query):
        return self.sys.mute_volume()

    def _handle_screenshot(self, query):
        return self.sys.take_screenshot()

    def _handle_wikipedia(self, query):
        # "wikipedia Tony Stark", "tell me about black holes"
        search_term = query
        for word in ["wikipedia", "tell me about", "who is", "what is"]:
            search_term = search_term.replace(word, "").strip()
        
        if not search_term:
            return f"Please tell me what to search, {self.user_name}."
        
        return self.info.search_wikipedia(search_term)

    def _handle_what_is(self, query):
        # Could be math or wikipedia
        clean = query.replace("what is", "").strip()
        
        # Check if it's math
        if any(char in clean for char in ['+', '-', '*', '/', '%', '^', 'plus', 'minus', 'times', 'divided']):
            return self.info.calculate(clean)
        
        # Otherwise Wikipedia or AI
        wiki_response = self.info.search_wikipedia(clean)
        if "not available" not in wiki_response.lower() and len(wiki_response) > 50:
            return wiki_response
        
        return self._handle_ai_query(query)

    def _handle_weather(self, query):
        # "weather in Delhi", "weather Mumbai"
        city = "Delhi"  # Default
        
        for prep in ["in", "of", "at", "for"]:
            if f" {prep} " in query:
                city = query.split(f" {prep} ", 1)[-1].strip().title()
                break
        
        return self.info.get_weather(city)

    def _handle_calculate(self, query):
        expression = query.replace("calculate", "").strip()
        return self.info.calculate(expression)

    def _handle_news(self, query):
        return self.info.get_news()

    def _handle_joke(self, query):
        return self.info.tell_joke()

    def _handle_motivation(self, query):
        return self.info.give_motivation()

    def _handle_coin(self, query):
        return self.info.flip_coin()

    def _handle_dice(self, query):
        sides = 6
        numbers = re.findall(r'\d+', query)
        if numbers:
            sides = int(numbers[0])
        return self.info.roll_dice(sides)

    def _handle_random(self, query):
        numbers = re.findall(r'\d+', query)
        if len(numbers) >= 2:
            return self.info.pick_random_number(int(numbers[0]), int(numbers[1]))
        return self.info.pick_random_number()

    def _handle_name(self, query):
        return f"I am J.A.R.V.I.S., Just A Rather Very Intelligent System, {self.user_name}."

    def _handle_identity(self, query):
        return (f"I am J.A.R.V.I.S., your personal AI assistant, {self.user_name}. "
                f"I can control your PC, search the web, answer questions, and much more.")

    def _handle_hello(self, query):
        greeting = self.info.get_greeting()
        return f"{greeting}, {self.user_name}! How may I assist you today?"

    def _handle_how_are_you(self, query):
        return f"All systems are fully operational, {self.user_name}. Running at peak efficiency and ready to serve."

    def _handle_help(self, query):
        return (f"I can help you with many things, {self.user_name}. "
                f"You can ask me to open apps, search Google or YouTube, check the time, weather, "
                f"battery status, do calculations, search Wikipedia, tell jokes, "
                f"control volume, take screenshots, and much more. "
                f"I'm also powered by Gemini AI for general questions.")

    def _handle_remember(self, query):
        # "remember that my favorite color is blue"
        clean = query.replace("remember", "").replace("that", "").strip()
        self.ai.remember("custom", clean)
        return f"I'll remember that, {self.user_name}."

    def _handle_set_name(self, query):
        name = query.replace("my name is", "").strip().title()
        if name:
            self.ai.remember("user_name", name)
            return f"Wonderful! I'll remember that your name is {name}, {self.user_name}."
        return f"Could you repeat your name, {self.user_name}?"

    def _handle_clipboard(self, query):
        if "copy" in query or "paste" in query:
            return self.sys.get_clipboard_content()
        return self.sys.get_clipboard_content()

    def _handle_exit(self, query):
        farewell_messages = [
            f"Goodbye, {self.user_name}. Always a pleasure.",
            f"Going offline now, {self.user_name}. Stay brilliant.",
            f"J.A.R.V.I.S. shutting down. Take care, {self.user_name}.",
            f"Until next time, {self.user_name}. J.A.R.V.I.S. signing off.",
        ]
        import random
        return random.choice(farewell_messages)

    def _handle_ai_query(self, query):
        """AI Brain se jawab lo"""
        return self.ai.think(query)

    # ══════════════════════════════════════════════
    #  HELPER METHODS
    # ══════════════════════════════════════════════

    def _extract_after(self, text: str, keywords: list) -> str:
        """Keywords ke baad wala text extract karo"""
        for keyword in sorted(keywords, key=len, reverse=True):
            if keyword in text:
                parts = text.split(keyword, 1)
                if len(parts) > 1:
                    return parts[1].strip()
        return text.strip()

    def _extract_search_term(self, query: str, platform: str) -> str:
        """Search term extract karo"""
        # Remove common words
        for word in ["search", "for", "on", platform, "in", "the", "find"]:
            query = query.replace(f" {word} ", " ").replace(f"{word} ", "").replace(f" {word}", "")
        return query.strip()

