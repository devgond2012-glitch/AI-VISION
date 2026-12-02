"""
╔══════════════════════════════════════════════════════════════╗
║          J.A.R.V.I.S - Utilities & Information               ║
║      Time, Date, Weather, News, Wikipedia, Calculator        ║
╚══════════════════════════════════════════════════════════════╝
"""

import datetime
import requests
import os
import json
import math
import random
from typing import Optional

try:
    import wikipedia
    WIKI_AVAILABLE = True
except ImportError:
    WIKI_AVAILABLE = False


class InfoUtils:
    """Information aur Utility functions"""

    def __init__(self):
        self.weather_api_key = os.getenv("WEATHER_API_KEY", "")
        self.user_name = os.getenv("USER_NAME", "Sir")
        
        # Wikipedia language
        if WIKI_AVAILABLE:
            wikipedia.set_lang("en")
        
        # Fun facts & jokes
        self.jokes = [
            "Why don't scientists trust atoms? Because they make up everything!",
            "I told my wife she was drawing her eyebrows too high. She looked surprised.",
            "Why did the scarecrow win an award? Because he was outstanding in his field!",
            "I'm reading a book about anti-gravity. It's impossible to put down!",
            "Did you hear about the mathematician who's afraid of negative numbers? He'll stop at nothing to avoid them!",
            "Why do programmers prefer dark mode? Because light attracts bugs!",
            "Why did the Python developer wear glasses? Because they couldn't C sharp!",
            "What do you call a fake noodle? An impasta!",
        ]
        
        self.motivational_quotes = [
            "The future belongs to those who believe in the beauty of their dreams.",
            "Success is not final, failure is not fatal: It is the courage to continue that counts.",
            "The only way to do great work is to love what you do.",
            "Innovation distinguishes between a leader and a follower.",
            "Your time is limited, don't waste it living someone else's life.",
            "The best time to plant a tree was 20 years ago. The second best time is now.",
        ]

    # ═══════════════════════════════════════
    #  DATE & TIME
    # ═══════════════════════════════════════

    def get_time(self) -> str:
        """Current time batao"""
        now = datetime.datetime.now()
        time_str = now.strftime("%I:%M %p")
        return f"The time is {time_str}, {self.user_name}."

    def get_date(self) -> str:
        """Aaj ki date batao"""
        now = datetime.datetime.now()
        date_str = now.strftime("%A, %d %B %Y")
        return f"Today is {date_str}, {self.user_name}."

    def get_day(self) -> str:
        """Aaj ka din batao"""
        day = datetime.datetime.now().strftime("%A")
        return f"Today is {day}, {self.user_name}."

    def get_greeting(self) -> str:
        """Waqt ke hisaab se greet karo"""
        hour = datetime.datetime.now().hour
        
        if 5 <= hour < 12:
            greeting = "Good Morning"
        elif 12 <= hour < 17:
            greeting = "Good Afternoon"
        elif 17 <= hour < 21:
            greeting = "Good Evening"
        else:
            greeting = "Good Night"
        
        return greeting

    def get_full_datetime(self) -> str:
        """Poori date aur time batao"""
        now = datetime.datetime.now()
        return f"It is {now.strftime('%A, %d %B %Y')}, and the time is {now.strftime('%I:%M %p')}, {self.user_name}."

    def set_reminder(self, task: str, minutes: int) -> str:
        """Reminder set karo"""
        import threading
        
        def remind():
            time_module = __import__('time')
            time_module.sleep(minutes * 60)
            print(f"\n🔔 REMINDER: {task}")
            # This would trigger a voice alert
        
        thread = threading.Thread(target=remind, daemon=True)
        thread.start()
        
        return f"Reminder set for {minutes} minutes from now: {task}, {self.user_name}."

    # ═══════════════════════════════════════
    #  WEATHER
    # ═══════════════════════════════════════

    def get_weather(self, city: str = "Delhi") -> str:
        """Weather batao"""
        if not self.weather_api_key or self.weather_api_key == "your_weather_api_key_here":
            return f"Weather API key not configured, {self.user_name}. Please add WEATHER_API_KEY to your .env file. Get free key at openweathermap.org"
        
        try:
            url = f"http://api.openweathermap.org/data/2.5/weather?q={city}&appid={self.weather_api_key}&units=metric"
            response = requests.get(url, timeout=5)
            data = response.json()
            
            if data.get("cod") != 200:
                return f"Could not get weather for {city}, {self.user_name}."
            
            temp = round(data["main"]["temp"])
            feels_like = round(data["main"]["feels_like"])
            description = data["weather"][0]["description"]
            humidity = data["main"]["humidity"]
            
            return (f"In {city}, it's currently {temp} degrees Celsius with {description}. "
                   f"Feels like {feels_like} degrees. Humidity is {humidity} percent, {self.user_name}.")
        
        except requests.exceptions.ConnectionError:
            return f"No internet connection. Cannot fetch weather for {city}."
        except Exception as e:
            return f"Could not fetch weather: {str(e)}"

    # ═══════════════════════════════════════
    #  WIKIPEDIA SEARCH
    # ═══════════════════════════════════════

    def search_wikipedia(self, query: str) -> str:
        """Wikipedia par search karo"""
        if not WIKI_AVAILABLE:
            return "Wikipedia module not installed, Sir."
        
        try:
            wikipedia.set_lang("en")
            
            # Search karo
            search_results = wikipedia.search(query, results=3)
            
            if not search_results:
                return f"No Wikipedia results found for '{query}', {self.user_name}."
            
            # Best match ka summary lo
            try:
                summary = wikipedia.summary(search_results[0], sentences=3)
                return f"According to Wikipedia: {summary}"
            except wikipedia.exceptions.DisambiguationError as e:
                # Pehla disambiguation option use karo
                try:
                    summary = wikipedia.summary(e.options[0], sentences=3)
                    return f"According to Wikipedia: {summary}"
                except:
                    return f"Multiple results found for '{query}'. Please be more specific, {self.user_name}."
            
        except Exception as e:
            return f"Wikipedia search failed: {str(e)}"

    # ═══════════════════════════════════════
    #  CALCULATOR
    # ═══════════════════════════════════════

    def calculate(self, expression: str) -> str:
        """Math calculation karo"""
        # Clean the expression
        expression = expression.lower()
        expression = expression.replace("what is", "").replace("calculate", "")
        expression = expression.replace("plus", "+").replace("minus", "-")
        expression = expression.replace("times", "*").replace("multiplied by", "*")
        expression = expression.replace("divided by", "/").replace("divide", "/")
        expression = expression.replace("power", "**").replace("squared", "**2")
        expression = expression.replace("^", "**")
        expression = expression.strip()
        
        try:
            # Safe eval
            allowed_names = {
                "abs": abs, "round": round, "min": min, "max": max,
                "sqrt": math.sqrt, "pi": math.pi, "e": math.e,
                "sin": math.sin, "cos": math.cos, "tan": math.tan,
                "log": math.log, "log10": math.log10,
                "ceil": math.ceil, "floor": math.floor,
                "pow": math.pow, "factorial": math.factorial,
            }
            
            result = eval(expression, {"__builtins__": {}}, allowed_names)
            
            if isinstance(result, float):
                if result.is_integer():
                    result = int(result)
                else:
                    result = round(result, 6)
            
            return f"The answer is {result}, {self.user_name}."
        
        except ZeroDivisionError:
            return f"Cannot divide by zero, {self.user_name}. Even I can't break math."
        except Exception:
            return f"I couldn't calculate that, {self.user_name}. Please rephrase."

    # ═══════════════════════════════════════
    #  FUN FEATURES
    # ═══════════════════════════════════════

    def tell_joke(self) -> str:
        """Ek joke sunao"""
        joke = random.choice(self.jokes)
        return joke

    def give_motivation(self) -> str:
        """Motivational quote do"""
        quote = random.choice(self.motivational_quotes)
        return f"Here's a thought for you, {self.user_name}: {quote}"

    def flip_coin(self) -> str:
        """Sikka uchhalo"""
        result = random.choice(["Heads", "Tails"])
        return f"The coin landed on {result}, {self.user_name}."

    def roll_dice(self, sides: int = 6) -> str:
        """Dice roll karo"""
        result = random.randint(1, sides)
        return f"Rolled a {sides}-sided dice and got {result}, {self.user_name}."

    def pick_random_number(self, start: int = 1, end: int = 100) -> str:
        """Random number choose karo"""
        result = random.randint(start, end)
        return f"Your random number between {start} and {end} is {result}, {self.user_name}."

    # ═══════════════════════════════════════
    #  NEWS
    # ═══════════════════════════════════════

    def get_news(self) -> str:
        """Latest news headlines batao"""
        try:
            # Google News RSS
            url = "https://news.google.com/rss?hl=en-IN&gl=IN&ceid=IN:en"
            response = requests.get(url, timeout=5)
            
            # Simple XML parsing
            import re
            titles = re.findall(r'<title>(.*?)</title>', response.text)
            
            # First few news items (skip the first which is "Google News")
            news_titles = [t for t in titles[2:7] if t != "Google News"]
            
            if news_titles:
                news_text = "Here are today's top headlines: "
                for i, title in enumerate(news_titles[:3], 1):
                    # Remove HTML entities
                    title = title.replace('&amp;', '&').replace('&lt;', '<').replace('&gt;', '>').replace('&#39;', "'")
                    news_text += f"{i}. {title}. "
                return news_text
            
            return f"Could not fetch news at this time, {self.user_name}."
        
        except Exception:
            return f"No internet connection to fetch news, {self.user_name}."

    # ═══════════════════════════════════════
    #  UNIT CONVERTER
    # ═══════════════════════════════════════

    def convert_units(self, value: float, from_unit: str, to_unit: str) -> str:
        """Units convert karo"""
        conversions = {
            # Temperature
            ("celsius", "fahrenheit"): lambda x: x * 9/5 + 32,
            ("fahrenheit", "celsius"): lambda x: (x - 32) * 5/9,
            ("celsius", "kelvin"): lambda x: x + 273.15,
            # Distance
            ("km", "miles"): lambda x: x * 0.621371,
            ("miles", "km"): lambda x: x * 1.60934,
            ("meters", "feet"): lambda x: x * 3.28084,
            ("feet", "meters"): lambda x: x * 0.3048,
            # Weight
            ("kg", "pounds"): lambda x: x * 2.20462,
            ("pounds", "kg"): lambda x: x * 0.453592,
            # Data
            ("gb", "mb"): lambda x: x * 1024,
            ("mb", "gb"): lambda x: x / 1024,
            ("tb", "gb"): lambda x: x * 1024,
        }
        
        key = (from_unit.lower(), to_unit.lower())
        if key in conversions:
            result = conversions[key](value)
            result = round(result, 4)
            return f"{value} {from_unit} is equal to {result} {to_unit}, {self.user_name}."
        
        return f"Cannot convert {from_unit} to {to_unit}, {self.user_name}. Conversion not supported."

