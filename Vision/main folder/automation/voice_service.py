import html
import re
import threading
import wave
from io import BytesIO
from pathlib import Path

try:
    from winrt.windows.media.speechsynthesis import SpeechSynthesizer
    from winrt.windows.storage.streams import DataReader
except ImportError:
    SpeechSynthesizer = None
    DataReader = None


# ==========================================
# CONFIGURATION
# ==========================================

VOICE_NAME = "Microsoft Ravi"
VOICE_LANGUAGE = "en-IN"
SPEAKING_RATE = "0%"

MAX_SPEECH_CHARACTERS = 3000

OUTPUT_TEST_FILE = Path(__file__).with_name("ravi_test.wav")

_SPEECH_LOCK = threading.Lock()


class VoiceSynthesisError(Exception):
    """Raised when Windows voice synthesis fails."""
    pass


# ==========================================
# TEXT SANITIZATION FOR NATURAL SPEECH
# ==========================================

def sanitize_text_for_speech(text: str) -> str:
    """Cleans text so Windows TTS speaks naturally without halting or reading code/symbols."""
    if not isinstance(text, str) or not text:
        return ""

    # Remove sources and URLs
    text = re.sub(r"(?i)sources:\s*[\s\S]*", "", text)
    text = re.sub(r"https?://\S+", "", text)

    # Replace code blocks
    text = re.sub(r"```[\s\S]*?```", "Code available on screen.", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)

    # Remove markdown formatting
    text = re.sub(r"#+\s*", "", text)
    text = re.sub(r"[*_~]+", "", text)
    text = re.sub(r"\|+", " ", text)
    text = re.sub(r"[-=]{2,}", " ", text)
    text = re.sub(r"[•►—–]", " ", text)
    text = re.sub(r"[\[\]{}<>()/\\]", " ", text)
    text = text.replace("&", " and ")

    # Remove emojis and non-speech symbols while preserving English, Hindi, and basic punctuation
    text = re.sub(r"[^\w\s.,!?'\u0900-\u097F-]", " ", text)

    # Collapse multiple punctuation (e.g. "..." -> ".")
    text = re.sub(r"\.{2,}", ".", text)
    text = re.sub(r",+", ",", text)
    text = re.sub(r"\s+", " ", text)

    return text.strip()


# ==========================================
# GET AVAILABLE WINDOWS VOICES
# ==========================================

def get_available_voices():
    if SpeechSynthesizer is None:
        raise VoiceSynthesisError(
            "Native Windows speech synthesis is unavailable in the hosted web app."
        )
    try:
        return list(SpeechSynthesizer.all_voices)
    except Exception as error:
        raise VoiceSynthesisError(
            f"Unable to retrieve Windows voices: {error}"
        ) from error


def print_available_voices():
    print("\nAVAILABLE WINDOWS VOICES\n")
    for voice in get_available_voices():
        print(f"Name: {voice.display_name}")
        print(f"Language: {voice.language}")
        print(f"ID: {voice.id}")
        print("-" * 35)


# ==========================================
# SELECT VOICE (MICROSOFT RAVI WITH FALLBACKS)
# ==========================================

def get_selected_voice(voice_id=None, language=None):
    voices = get_available_voices()

    if voice_id:
        for voice in voices:
            if voice.id == voice_id:
                return voice
        raise VoiceSynthesisError(
            "The selected Windows voice is no longer available. Choose another voice in Settings."
        )

    if language:
        language_matches = [
            voice for voice in voices
            if voice.language.casefold() == language.casefold()
        ]
        if language_matches:
            preferred_name = (
                "kalpana" if language.casefold() == "hi-in" else "ravi"
            )
            for voice in language_matches:
                if preferred_name in voice.display_name.casefold():
                    return voice
            return language_matches[0]

    # 1. Exact match for Microsoft Ravi en-IN
    for voice in voices:
        if (
            voice.display_name.casefold() == VOICE_NAME.casefold()
            and voice.language.casefold() == VOICE_LANGUAGE.casefold()
        ):
            return voice

    # 2. Match Ravi by name
    for voice in voices:
        if VOICE_NAME.casefold() in voice.display_name.casefold():
            return voice

    # 3. Match any Indian voice (Heera, Hemant, Kalpana)
    for voice in voices:
        if voice.language.casefold() in ("en-in", "hi-in"):
            return voice

    # 4. Fallback to system default or first available voice
    if voices:
        try:
            return SpeechSynthesizer.default_voice or voices[0]
        except Exception:
            return voices[0]

    raise VoiceSynthesisError("No Windows voices are available on this system.")


# ==========================================
# VALIDATE WAV AUDIO
# ==========================================

def validate_wav(audio_bytes):
    if not audio_bytes:
        raise VoiceSynthesisError("Generated audio is empty.")

    try:
        with wave.open(BytesIO(audio_bytes), "rb") as wav_file:
            channels = wav_file.getnchannels()
            sample_rate = wav_file.getframerate()
            frames = wav_file.getnframes()

            if channels <= 0 or sample_rate <= 0 or frames <= 0:
                raise VoiceSynthesisError(
                    "Generated WAV file contains invalid audio data."
                )

    except wave.Error as error:
        raise VoiceSynthesisError(
            f"Generated audio is not a valid WAV file: {error}"
        ) from error

    return audio_bytes


# ==========================================
# CORE SPEECH SYNTHESIS (SSML + PROSODY RATE)
# ==========================================

def synthesize_speech(text, voice_id=None, speaking_rate=0, language=None):
    """
    Returns generated WAV audio as bytes using native Windows Speech Synthesis.
    Explicitly uses Microsoft Ravi via SSML with natural speaking rate (+18%).
    """
    if not isinstance(text, str):
        raise ValueError("Speech text must be a string.")
    if (
        isinstance(speaking_rate, bool)
        or not isinstance(speaking_rate, int)
        or not -15 <= speaking_rate <= 15
    ):
        raise ValueError("Speaking rate must be a whole number from -15 to 15.")
    if language is not None and (
        not isinstance(language, str) or language not in {"en-IN", "hi-IN"}
    ):
        raise ValueError("Language must be en-IN or hi-IN.")

    cleaned_text = sanitize_text_for_speech(text)
    if not cleaned_text:
        cleaned_text = text.strip()
    if not cleaned_text:
        raise ValueError("Speech text cannot be empty.")

    if len(cleaned_text) > MAX_SPEECH_CHARACTERS:
        cleaned_text = cleaned_text[:MAX_SPEECH_CHARACTERS]

    with _SPEECH_LOCK:
        speech_stream = None
        input_stream = None
        reader = None
        try:
            synthesizer = SpeechSynthesizer()
            selected_voice = get_selected_voice(voice_id, language=language)
            voice_name = selected_voice.display_name if selected_voice else VOICE_NAME
            voice_lang = selected_voice.language if selected_voice else VOICE_LANGUAGE
            rate = f"{speaking_rate:+d}%" if speaking_rate else SPEAKING_RATE

            # Apply selected voice object to synthesizer
            if selected_voice:
                synthesizer.voice = selected_voice

            # IMPORTANT: Windows Runtime SpeechSynthesizer requires SSML to reliably
            # switch voices away from the Windows system default (David) and apply speaking rate.
            escaped_text = html.escape(cleaned_text, quote=True).replace("&#x27;", "&apos;")
            ssml = (
                f'<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="{voice_lang}">'
                f'<voice name="{html.escape(voice_name, quote=True)}">'
                f'<prosody rate="{rate}">{escaped_text}</prosody>'
                f'</voice>'
                f'</speak>'
            )

            speech_stream = synthesizer.synthesize_ssml_to_stream_async(ssml).get()

            size = int(speech_stream.size)
            if size <= 0:
                raise VoiceSynthesisError("Windows generated an empty audio stream.")

            input_stream = speech_stream.get_input_stream_at(0)
            reader = DataReader(input_stream)
            reader.load_async(size).get()

            audio_buffer = reader.read_buffer(size)
            audio_bytes = bytes(audio_buffer)

            return validate_wav(audio_bytes)

        except Exception as error:
            if isinstance(error, (VoiceSynthesisError, ValueError)):
                raise
            raise VoiceSynthesisError(
                f"Windows speech synthesis failed: {error}"
            ) from error

        finally:
            for resource in (reader, input_stream, speech_stream):
                if resource is not None:
                    try:
                        resource.close()
                    except Exception:
                        pass


async def synthesize_speech_async(text):
    """Async wrapper for synthesize_speech."""
    return synthesize_speech(text)


# ==========================================
# TEST FUNCTION
# ==========================================

def test_voice():
    print_available_voices()
    print(f"\nTesting {VOICE_NAME}...\n")

    test_text = (
        "Hello! I am Ravi, your AI Vision voice assistant. "
        "My voice is smooth, natural, and powered by the Windows speech engine."
    )

    try:
        audio_bytes = synthesize_speech(test_text)
        OUTPUT_TEST_FILE.write_bytes(audio_bytes)
        print("VOICE SYNTHESIS SUCCESSFUL!")
        print(f"Selected voice: {VOICE_NAME}")
        print(f"Audio saved at: {OUTPUT_TEST_FILE}")
        print(f"Audio size: {len(audio_bytes)} bytes")
    except Exception as error:
        print(f"\nVOICE ERROR: {error}")


if __name__ == "__main__":
    test_voice()
