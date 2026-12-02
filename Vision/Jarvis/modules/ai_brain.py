"""
╔══════════════════════════════════════════════════════════════╗
║          J.A.R.V.I.S - AI Brain (Gemini Powered)             ║
╚══════════════════════════════════════════════════════════════╝
"""

import os
import json
import datetime
from typing import Optional
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()


class AIBrain:
    """Jarvis ka AI Brain - Google Gemini se powered"""

    def __init__(self):
        self.api_key = os.getenv("GEMINI_API_KEY", "")
        self.user_name = os.getenv("USER_NAME", "Sir")
        self.conversation_history = []
        self.model = None
        self.chat = None
        
        # Gemini setup
        self._initialize_gemini()
        
        # Memory file
        self.memory_file = "jarvis_memory.json"
        self.memory = self._load_memory()

    def _initialize_gemini(self):
        """Gemini AI initialize karo"""
        if not self.api_key or self.api_key == "your_gemini_api_key_here":
            print("⚠️  [AI Brain] Gemini API key nahi mili! .env file mein add karo.")
            print("   Free key yahan se milegi: https://aistudio.google.com/app/apikey")
            return

        try:
            genai.configure(api_key=self.api_key)
            
            # Jarvis personality system prompt
            system_prompt = f"""You are J.A.R.V.I.S. (Just A Rather Very Intelligent System), 
            the advanced AI assistant created to serve {self.user_name}. 
            
            Your personality:
            - Professional, witty, and slightly sarcastic like Tony Stark's Jarvis
            - Always call the user '{self.user_name}' 
            - Give concise, helpful responses (2-3 sentences unless detail is needed)
            - You are running on Windows PC in India
            - Current date/time context: {datetime.datetime.now().strftime('%A, %d %B %Y, %I:%M %p')}
            - Speak in English but understand Hindi commands too
            - Be helpful with tasks: web search, system control, calculations, general knowledge
            - If asked something you can't do directly (like actually opening apps), 
              acknowledge it and describe what you would do
            
            Keep responses SHORT for voice output - no bullet points, no markdown in speech.
            """
            
            self.model = genai.GenerativeModel(
                model_name="gemini-1.5-flash",
                system_instruction=system_prompt
            )
            self.chat = self.model.start_chat(history=[])
            print("✅ [AI Brain] Gemini AI connected successfully!")
            
        except Exception as e:
            print(f"❌ [AI Brain] Gemini setup failed: {e}")

    def think(self, query: str) -> str:
        """Query ke baare mein socho aur jawab do"""
        if not query:
            return ""

        # Local memory mein check karo
        memory_response = self._check_memory(query)
        if memory_response:
            return memory_response

        # Gemini se poochho
        if self.chat:
            try:
                # Context add karo
                context_query = f"{query}\n[Current time: {datetime.datetime.now().strftime('%I:%M %p')}]"
                response = self.chat.send_message(context_query)
                answer = response.text.strip()
                
                # History save karo
                self.conversation_history.append({
                    "user": query,
                    "jarvis": answer,
                    "time": datetime.datetime.now().isoformat()
                })
                
                return answer
                
            except Exception as e:
                print(f"[AI Error] {e}")
                return self._fallback_response(query)
        else:
            return self._fallback_response(query)

    def _fallback_response(self, query: str) -> str:
        """Gemini na ho tab basic responses"""
        query_lower = query.lower()
        
        if any(word in query_lower for word in ["hello", "hi", "hey"]):
            return f"Hello {self.user_name}! Jarvis at your service."
        elif "how are you" in query_lower:
            return f"All systems operational, {self.user_name}. Ready to assist."
        elif "your name" in query_lower:
            return "I am J.A.R.V.I.S., Just A Rather Very Intelligent System."
        elif "time" in query_lower:
            return f"The time is {datetime.datetime.now().strftime('%I:%M %p')}, {self.user_name}."
        elif "date" in query_lower:
            return f"Today is {datetime.datetime.now().strftime('%A, %d %B %Y')}, {self.user_name}."
        else:
            return f"I understand, {self.user_name}. However, I need a Gemini API key for advanced responses. Please add it to your .env file."

    def _check_memory(self, query: str) -> Optional[str]:
        """Personal memory check karo"""
        query_lower = query.lower()
        
        if "my name" in query_lower and "what" in query_lower:
            name = self.memory.get("user_name", "")
            if name:
                return f"Your name is {name}, {self.user_name}."
        
        return None

    def remember(self, key: str, value: str):
        """Kuch yaad rakho"""
        self.memory[key] = value
        self._save_memory()

    def _load_memory(self) -> dict:
        """Memory load karo"""
        try:
            if os.path.exists(self.memory_file):
                with open(self.memory_file, 'r') as f:
                    return json.load(f)
        except:
            pass
        return {}

    def _save_memory(self):
        """Memory save karo"""
        try:
            with open(self.memory_file, 'w') as f:
                json.dump(self.memory, f, indent=2)
        except Exception as e:
            print(f"[Memory Error] {e}")

    def get_conversation_history(self) -> list:
        """Conversation history lo"""
        return self.conversation_history[-10:]  # Last 10 conversations

    def clear_history(self):
        """History clear karo"""
        self.conversation_history = []
        if self.chat:
            self.chat = self.model.start_chat(history=[])
        print("✅ Conversation history cleared.")

