import os
import shutil
import subprocess
import tempfile
import threading
from pathlib import Path

import numpy as np

from core.config import WHISPER_MODEL_PATH


MAX_AUDIO_BYTES = 20 * 1024 * 1024
MAX_RECORDING_SECONDS = 30
ALLOWED_AUDIO_EXTENSIONS = {".webm", ".ogg", ".wav", ".mp4", ".m4a"}
SUPPORTED_LANGUAGES = {"en", "hi"}

_MODEL_LOCK = threading.Lock()
_TRANSCRIPTION_LOCK = threading.Lock()
_MODEL = None
_TRUSTED_FFMPEG = None


class OfflineTranscriptionError(RuntimeError):
    """Raised when local speech recognition cannot process a recording."""


def _get_trusted_ffmpeg():
    global _TRUSTED_FFMPEG
    if _TRUSTED_FFMPEG and Path(_TRUSTED_FFMPEG).is_file():
        return _TRUSTED_FFMPEG

    candidates = []

    # 1. Prefer imageio-ffmpeg bundled binary (official Gyan.dev signed build)
    try:
        import imageio_ffmpeg
        candidates.append(imageio_ffmpeg.get_ffmpeg_exe())
    except Exception:
        pass

    # 2. Check shutil.which("ffmpeg")
    which_exe = shutil.which("ffmpeg")
    if which_exe:
        candidates.append(which_exe)

    # Test candidates to ensure they aren't blocked by Windows Application Control
    for candidate in candidates:
        if not candidate or not Path(candidate).is_file():
            continue
        try:
            res = subprocess.run(
                [candidate, "-version"],
                capture_output=True,
                check=True,
                timeout=3,
            )
            if res.returncode == 0:
                _TRUSTED_FFMPEG = str(candidate)
                # Prepend trusted directory to PATH
                parent_dir = str(Path(_TRUSTED_FFMPEG).parent)
                os.environ["PATH"] = parent_dir + os.pathsep + os.environ.get("PATH", "")
                return _TRUSTED_FFMPEG
        except (subprocess.SubprocessError, OSError):
            continue

    raise OfflineTranscriptionError(
        "A working FFmpeg audio decoder could not be found or was blocked by Windows."
    )


def _patch_whisper_ffmpeg():
    try:
        import whisper.audio

        ffmpeg_bin = _get_trusted_ffmpeg()

        def safe_load_audio(file: str, sr: int = whisper.audio.SAMPLE_RATE):
            cmd = [
                ffmpeg_bin,
                "-nostdin",
                "-threads", "0",
                "-i", file,
                "-f", "s16le",
                "-ac", "1",
                "-acodec", "pcm_s16le",
                "-ar", str(sr),
                "-"
            ]
            try:
                out = subprocess.run(cmd, capture_output=True, check=True).stdout
            except subprocess.CalledProcessError as e:
                raise RuntimeError(f"Failed to load audio: {e.stderr.decode()}") from e

            return np.frombuffer(out, np.int16).flatten().astype(np.float32) / 32768.0

        whisper.audio.load_audio = safe_load_audio
    except Exception as exc:
        raise OfflineTranscriptionError(
            f"Could not configure Whisper audio decoder: {exc}"
        ) from exc


def _load_model():
    global _MODEL
    if _MODEL is not None:
        return _MODEL

    with _MODEL_LOCK:
        if _MODEL is not None:
            return _MODEL
        if not WHISPER_MODEL_PATH.is_file():
            raise OfflineTranscriptionError(
                "Offline speech model is missing. Rebuild Vision Desktop or install "
                f"the multilingual Whisper base model at {WHISPER_MODEL_PATH}."
            )

        try:
            import torch
            import whisper

            torch.set_num_threads(max(1, min(os.cpu_count() or 1, 4)))
            _patch_whisper_ffmpeg()
            _MODEL = whisper.load_model(str(WHISPER_MODEL_PATH), device="cpu")
        except OfflineTranscriptionError:
            raise
        except Exception as exc:
            raise OfflineTranscriptionError(
                f"Could not load the offline speech model: {exc}"
            ) from exc
        return _MODEL


def transcribe_audio(audio_bytes, extension=".webm", language="hi"):
    if not isinstance(audio_bytes, bytes) or not audio_bytes:
        raise ValueError("Recording mein audio nahi mila.")
    if len(audio_bytes) > MAX_AUDIO_BYTES:
        raise ValueError("Recording 20 MB se chhoti honi chahiye.")

    extension = str(extension or "").lower()
    if extension not in ALLOWED_AUDIO_EXTENSIONS:
        raise ValueError("Unsupported recording format. Browser se dobara record karein.")

    language = str(language or "").lower().split("-", maxsplit=1)[0]
    if language not in SUPPORTED_LANGUAGES:
        language = None

    try:
        with tempfile.NamedTemporaryFile(
            prefix="vision-mic-",
            suffix=extension,
            delete=False,
        ) as recording:
            recording.write(audio_bytes)
            recording_path = Path(recording.name)

        with _TRANSCRIPTION_LOCK:
            model = _load_model()
            result = model.transcribe(
                str(recording_path),
                language=language,
                task="transcribe",
                fp16=False,
                verbose=False,
                temperature=0.0,
                condition_on_previous_text=False,
            )
    except ValueError:
        raise
    except OfflineTranscriptionError:
        raise
    except Exception as exc:
        raise OfflineTranscriptionError(
            f"Offline speech recognition failed: {exc}"
        ) from exc
    finally:
        if "recording_path" in locals():
            recording_path.unlink(missing_ok=True)

    text = str(result.get("text", "")).strip()
    if not text:
        raise ValueError("Koi awaaz samajh nahi aayi. Mic ke paas bolkar dobara try karein.")
    return text
