import pyttsx3

engine = pyttsx3.init("sapi5")

voices = engine.getProperty("voices")

print("\n--- AVAILABLE WINDOWS VOICES ---")

for i, voice in enumerate(voices):
    print(f"\nVoice {i}")
    print("Name:", voice.name)
    print("ID:", voice.id)
    print("Languages:", voice.languages)

engine.stop()