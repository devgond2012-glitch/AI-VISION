"""
Quick Setup Script for J.A.R.V.I.S.
Run this first: python setup.py
"""

import os
import sys
import shutil
import subprocess


def check_python():
    """Python version check"""
    version = sys.version_info
    if version.major < 3 or (version.major == 3 and version.minor < 8):
        print("❌ Python 3.8+ required!")
        sys.exit(1)
    print(f"✅ Python {version.major}.{version.minor}.{version.micro} detected")


def setup_env():
    """Setup .env file"""
    if not os.path.exists(".env"):
        if os.path.exists(".env.example"):
            shutil.copy(".env.example", ".env")
            print("✅ Created .env file from example")
            print("⚠️  IMPORTANT: Open .env file and add your API keys!")
            print("   - GEMINI_API_KEY: Get free at https://aistudio.google.com/app/apikey")
            print("   - WEATHER_API_KEY: Get free at https://openweathermap.org/api")
        else:
            print("⚠️  .env.example not found. Creating basic .env...")
            with open(".env", "w") as f:
                f.write("GEMINI_API_KEY=your_gemini_api_key_here\n")
                f.write("WEATHER_API_KEY=your_weather_api_key_here\n")
                f.write("USER_NAME=Sir\n")
    else:
        print("✅ .env file already exists")


def check_microphone():
    """Microphone check"""
    try:
        import speech_recognition as sr
        with sr.Microphone() as source:
            print("✅ Microphone detected and working")
    except Exception as e:
        print(f"⚠️  Microphone issue: {e}")
        print("   Jarvis will still work with text input!")


def install_packages():
    """pip se packages install karo"""
    print("\n📦 Installing required packages...")
    print("   This may take a few minutes...\n")
    
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
        print("\n✅ All packages installed successfully!")
    except subprocess.CalledProcessError as e:
        print(f"\n⚠️  Some packages failed to install: {e}")
        print("   Try installing manually:")
        print("   pip install speechrecognition pyttsx3 pyaudio wikipedia requests")
        print("   pip install google-generativeai python-dotenv pygame psutil pyautogui pillow")


def main():
    print("╔══════════════════════════════════════════════╗")
    print("║     J.A.R.V.I.S. Setup & Installation       ║")
    print("╚══════════════════════════════════════════════╝\n")
    
    check_python()
    setup_env()
    
    install_choice = input("\nInstall packages now? (y/n): ").strip().lower()
    if install_choice == 'y':
        install_packages()
    
    # Check mic after install
    try:
        check_microphone()
    except:
        pass
    
    print("\n" + "═"*50)
    print("🎉 Setup complete!")
    print("\nNEXT STEPS:")
    print("1. Open .env file and add your Gemini API key")
    print("   Get free at: https://aistudio.google.com/app/apikey")
    print("\n2. Run Jarvis:")
    print("   python jarvis.py          (CLI mode)")
    print("   python jarvis.py --gui    (Futuristic HUD mode)")
    print("═"*50)


if __name__ == "__main__":
    main()

