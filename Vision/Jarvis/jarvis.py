"""
╔══════════════════════════════════════════════════════════════════════╗
║                                                                      ║
║        ██╗ █████╗ ██████╗ ██╗   ██╗██╗███████╗                     ║
║        ██║██╔══██╗██╔══██╗██║   ██║██║██╔════╝                     ║
║        ██║███████║██████╔╝██║   ██║██║███████╗                     ║
║   ██   ██║██╔══██║██╔══██╗╚██╗ ██╔╝██║╚════██║                     ║
║   ╚█████╔╝██║  ██║██║  ██║ ╚████╔╝ ██║███████║                     ║
║    ╚════╝ ╚═╝  ╚═╝╚═╝  ╚═╝  ╚═══╝  ╚═╝╚══════╝                     ║
║                                                                      ║
║   Just A Rather Very Intelligent System  v2.0                        ║
║   Powered by Google Gemini AI + Python                               ║
║   Inspired by PulseOfAIHQ                                            ║
║                                                                      ║
╚══════════════════════════════════════════════════════════════════════╝

HOW TO RUN:
  1. Install requirements: pip install -r requirements.txt
  2. Copy .env.example to .env and add your API keys
  3. Run: python jarvis.py
  4. Optional GUI: python jarvis.py --gui

FEATURES:
  ✅ Voice Recognition (Google Speech API)
  ✅ Text-to-Speech (Windows SAPI5)
  ✅ AI Brain (Google Gemini 1.5 Flash)
  ✅ App Control (Open/Close applications)
  ✅ Web Search (Google, YouTube, Wikipedia)
  ✅ System Info (CPU, RAM, Battery)
  ✅ Power Control (Shutdown, Restart, Sleep, Lock)
  ✅ Volume Control
  ✅ Screenshot
  ✅ Weather Info
  ✅ News Headlines
  ✅ Calculator
  ✅ Fun Features (Jokes, Motivation, Dice, Coin)
  ✅ Futuristic HUD Interface (GUI mode)
  ✅ Memory System
  ✅ Type Commands (no mic needed)
"""

import sys
import os
import threading
import time
import argparse

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dotenv import load_dotenv
load_dotenv()


def print_banner():
    """Startup banner print karo"""
    banner = """
    ╔══════════════════════════════════════════════════════╗
    ║          J.A.R.V.I.S  v2.0  INITIALIZING...         ║
    ║      Just A Rather Very Intelligent System           ║
    ╚══════════════════════════════════════════════════════╝
    """
    print(banner)
    print("  Loading modules...")


def initialize_modules():
    """Saare modules load karo"""
    print("  ⚙️  Loading Voice Engine...", end=" ")
    from modules.voice_engine import VoiceEngine
    voice = VoiceEngine()
    print("✅")

    print("  ⚙️  Loading AI Brain...", end=" ")
    from modules.ai_brain import AIBrain
    ai = AIBrain()
    print("✅")

    print("  ⚙️  Loading System Controller...", end=" ")
    from modules.system_controller import SystemController
    sys_ctrl = SystemController()
    print("✅")

    print("  ⚙️  Loading Info Utils...", end=" ")
    from modules.info_utils import InfoUtils
    info = InfoUtils()
    print("✅")

    print("  ⚙️  Loading Command Processor...", end=" ")
    from modules.command_processor import CommandProcessor
    processor = CommandProcessor(sys_ctrl, info, ai)
    print("✅")

    return voice, ai, sys_ctrl, info, processor


def run_cli_mode(voice, processor, info):
    """CLI mode - bina GUI ke chalao"""
    user_name = os.getenv("USER_NAME", "Sir")
    
    print(f"\n  ✅ All systems online!")
    print(f"  💡 Say 'Jarvis' as wake word, or just type commands")
    print(f"  💡 Type 'exit' to quit | 'help' for commands list")
    print(f"  {'─'*50}")
    
    # Welcome message
    greeting = info.get_greeting()
    welcome_msg = f"{greeting}, {user_name}! J.A.R.V.I.S online and ready to serve."
    voice.speak(welcome_msg)
    
    # Reminder
    print(f"\n  📝 TIP: You can also TYPE commands below if mic not available!")
    print(f"  {'─'*50}\n")
    
    running = True
    use_voice = True
    
    while running:
        try:
            print("\n  [Press Ctrl+C to stop | Type command or press Enter for voice]\n")
            
            # Give option to type or speak
            try:
                # Non-blocking input check
                user_input = input("  > Type command (or press Enter for voice): ").strip()
            except EOFError:
                user_input = ""
            
            if user_input:
                # Typed command
                query = user_input.lower()
                print(f"\n  ⌨️  Command: {query}")
            else:
                # Voice command
                print("\n  🎤 Say your command now...")
                query = voice.listen(timeout=6, phrase_time_limit=12)
                
                if not query:
                    print("  (Nothing heard, try again...)")
                    continue
            
            # Process the command
            response, should_exit = processor.process(query)
            
            if response:
                voice.speak(response)
            
            if should_exit:
                running = False
                break
                
        except KeyboardInterrupt:
            print("\n\n  Shutting down J.A.R.V.I.S...")
            voice.speak(f"J.A.R.V.I.S. going offline. Goodbye, {user_name}.")
            break
        except Exception as e:
            print(f"\n  ⚠️  Error: {e}")
            continue
    
    print("\n  ╔══════════════════════════════╗")
    print("  ║  J.A.R.V.I.S. OFFLINE       ║")
    print("  ╚══════════════════════════════╝")


def run_gui_mode(voice, processor, info):
    """GUI mode - Futuristic HUD ke saath"""
    user_name = os.getenv("USER_NAME", "Sir")
    
    from modules.hud_interface import JarvisHUD
    
    hud = None
    
    def handle_voice_command():
        """Voice command handle karo"""
        if hud:
            hud.set_listening(True)
        
        query = voice.listen(timeout=6, phrase_time_limit=12)
        
        if hud:
            hud.set_listening(False)
        
        if not query:
            return
        
        if hud:
            hud.log_user(query)
        
        response, should_exit = processor.process(query)
        
        if response:
            if hud:
                hud.log_jarvis(response)
                hud.set_speaking(True)
            
            voice.speak(response)
            
            if hud:
                hud.set_speaking(False)
        
        if should_exit:
            if hud:
                hud.close()

    def handle_text_command(text: str):
        """Text command handle karo"""
        if not text:
            return
        
        if hud:
            hud.log_user(text)
        
        response, should_exit = processor.process(text)
        
        if response:
            if hud:
                hud.log_jarvis(response)
                hud.set_speaking(True)
            
            voice.speak(response)
            
            if hud:
                hud.set_speaking(False)
        
        if should_exit:
            if hud:
                hud.close()

    # Create HUD
    hud = JarvisHUD(
        on_speak=handle_text_command,
        on_listen=handle_voice_command
    )
    
    # Welcome in background thread
    def startup_sequence():
        time.sleep(1)
        greeting = info.get_greeting()
        welcome = f"{greeting}, {user_name}! J.A.R.V.I.S. online. All systems operational."
        
        if hud:
            hud.log_system("J.A.R.V.I.S. v2.0 Initialized")
            hud.log_system("All modules loaded successfully")
            hud.log_jarvis(welcome)
            hud.set_speaking(True)
        
        voice.speak(welcome)
        
        if hud:
            hud.set_speaking(False)
    
    startup_thread = threading.Thread(target=startup_sequence, daemon=True)
    startup_thread.start()
    
    # Run the GUI (blocking)
    print("  ✅ Launching J.A.R.V.I.S. HUD Interface...")
    hud.run()


def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(
        description="J.A.R.V.I.S. - AI Voice Assistant"
    )
    parser.add_argument("--gui", action="store_true",
                       help="Launch with Futuristic HUD interface")
    parser.add_argument("--cli", action="store_true",
                       help="CLI mode only (no GUI)")
    parser.add_argument("--text-only", action="store_true",
                       help="Text input only (no microphone)")
    
    args = parser.parse_args()
    
    print_banner()
    
    try:
        voice, ai, sys_ctrl, info, processor = initialize_modules()
    except ImportError as e:
        print(f"\n  ❌ Import Error: {e}")
        print("  Please run: pip install -r requirements.txt")
        sys.exit(1)
    except Exception as e:
        print(f"\n  ❌ Initialization Error: {e}")
        sys.exit(1)
    
    print(f"\n  {'═'*50}")
    
    # Decide mode
    if args.gui:
        try:
            run_gui_mode(voice, processor, info)
        except ImportError:
            print("  ⚠️  GUI modules not found. Falling back to CLI mode.")
            run_cli_mode(voice, processor, info)
        except Exception as e:
            print(f"  ⚠️  GUI Error: {e}. Falling back to CLI mode.")
            run_cli_mode(voice, processor, info)
    else:
        # Default: CLI mode
        run_cli_mode(voice, processor, info)


if __name__ == "__main__":
    main()

