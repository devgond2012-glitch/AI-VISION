"""
╔══════════════════════════════════════════════════════════════╗
║          J.A.R.V.I.S - Voice & Speech Engine                 ║
║      Just A Rather Very Intelligent System                   ║
╚══════════════════════════════════════════════════════════════╝
"""

import pyttsx3
import speech_recognition as sr
import threading
import queue
import time


class VoiceEngine:
    """Jarvis ka Voice Engine - Bolne aur Sunne ka kaam karta hai"""

    def __init__(self, voice_rate=175, voice_volume=1.0):
        # TTS Engine Initialize
        self.engine = pyttsx3.init('sapi5')
        self.voices = self.engine.getProperty('voices')
        
        # Male voice set karo (David - more Jarvis-like)
        self.engine.setProperty('voice', self.voices[0].id)
        self.engine.setProperty('rate', voice_rate)
        self.engine.setProperty('volume', voice_volume)
        
        # Speech Recognizer
        self.recognizer = sr.Recognizer()
        self.recognizer.pause_threshold = 1
        self.recognizer.energy_threshold = 300
        self.recognizer.dynamic_energy_threshold = True
        
        # Speaking lock
        self._lock = threading.Lock()
        self._speaking = False

    def speak(self, text: str, interrupt: bool = False):
        """Jarvis bolega"""
        if not text:
            return
            
        print(f"\n🤖 JARVIS: {text}")
        
        with self._lock:
            self._speaking = True
            try:
                self.engine.say(text)
                self.engine.runAndWait()
            except Exception as e:
                print(f"[Voice Error] {e}")
            finally:
                self._speaking = False

    def listen(self, timeout: int = 5, phrase_time_limit: int = 10) -> str:
        """Microphone se sunna"""
        try:
            with sr.Microphone() as source:
                print("\n👂 Listening...")
                self.recognizer.adjust_for_ambient_noise(source, duration=0.5)
                
                try:
                    audio = self.recognizer.listen(
                        source,
                        timeout=timeout,
                        phrase_time_limit=phrase_time_limit
                    )
                except sr.WaitTimeoutError:
                    return ""

            print("🔄 Recognizing...")
            query = self.recognizer.recognize_google(audio, language='en-in')
            print(f"👤 YOU: {query}")
            return query.lower().strip()

        except sr.UnknownValueError:
            return ""
        except sr.RequestError as e:
            print(f"[Recognition Error] Network issue: {e}")
            return ""
        except Exception as e:
            print(f"[Listen Error] {e}")
            return ""

    def listen_for_wake_word(self, wake_word: str = "jarvis") -> bool:
        """Wake word detect karo"""
        query = self.listen(timeout=3, phrase_time_limit=3)
        return wake_word.lower() in query.lower() if query else False

    def change_voice(self, gender: str = "male"):
        """Voice change karo"""
        if gender == "female" and len(self.voices) > 1:
            self.engine.setProperty('voice', self.voices[1].id)
        else:
            self.engine.setProperty('voice', self.voices[0].id)

    def set_speed(self, rate: int):
        """Speaking speed set karo"""
        self.engine.setProperty('rate', rate)

