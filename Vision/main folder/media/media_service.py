import asyncio
from concurrent.futures import ThreadPoolExecutor, as_completed
import json
import logging
import os
import queue
import re
import threading
import uuid
from io import BytesIO

import edge_tts
from gtts import gTTS
from PIL import Image
from moviepy import (
    AudioFileClip,
    ImageClip,
    VideoFileClip,
    concatenate_videoclips,
)

from core.config import OUTPUT_DIR
from ai_engine.llm_service import ask_groq
from media.image_provider import (
    ImageGenerationError,
    check_image_engine,
    generate_image,
)

os.makedirs(OUTPUT_DIR, exist_ok=True)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("vision.media")

speak_queue = queue.Queue()
video_jobs = {}
video_jobs_lock = threading.Lock()

USE_EDGE_TTS = True
DEFAULT_IMAGE_COUNT = 5
VIDEO_WIDTH = 720
VIDEO_HEIGHT = 1280
VIDEO_FPS = 24


def _job_meta_path(job_id):
    safe_id = re.sub(r"[^a-zA-Z0-9_-]", "", str(job_id or ""))
    if not safe_id:
        return None
    return os.path.join(OUTPUT_DIR, f"{safe_id}_job.json")


def _persist_video_job(job_id, payload):
    path = _job_meta_path(job_id)
    if not path:
        return
    try:
        os.makedirs(OUTPUT_DIR, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False)
    except OSError:
        logger.warning("Could not persist video job metadata: %s", path)


def update_video_job(job_id, **changes):
    with video_jobs_lock:
        if job_id not in video_jobs:
            video_jobs[job_id] = {}
        video_jobs[job_id].update(changes)
        snapshot = dict(video_jobs[job_id])
    _persist_video_job(job_id, snapshot)


def get_video_job(job_id):
    with video_jobs_lock:
        job = video_jobs.get(job_id)
        if job:
            return dict(job)
    path = _job_meta_path(job_id)
    if path and os.path.isfile(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                if data.get("status") in ("queued", "processing"):
                    data["status"] = "failed"
                    data["error"] = "Server restarted while video was processing. Please try again."
                return data
        except (OSError, ValueError):
            logger.warning("Could not read persisted video job metadata: %s", path)
    return {"status": "not_found"}


def generate_script(idea, model_provider="groq"):
    idea = str(idea or "").strip()
    if not idea:
        raise ValueError("Video ka topic khaali hai.")

    script = ask_groq(
        "Write a clear, motivational Hindi voice-over script "
        "of approximately 60 seconds about this topic:\n"
        f"{idea}\n"
        "Return only the spoken script.",
        model_provider=model_provider,
    )
    script = str(script or "").strip()
    if not script:
        raise RuntimeError("Groq se video script nahi mili.")
    return script


def _crop_to_aspect_fill(img, target_width=VIDEO_WIDTH, target_height=VIDEO_HEIGHT):
    """Center-crop an image to the target 9:16 aspect ratio without stretching."""
    src_w, src_h = img.size
    if src_w <= 0 or src_h <= 0:
        return img
    target_ratio = target_width / float(target_height)
    src_ratio = src_w / float(src_h)
    if abs(src_ratio - target_ratio) < 0.01:
        return img.resize((target_width, target_height), Image.Resampling.LANCZOS)
    if src_ratio > target_ratio:
        new_w = max(1, int(round(src_h * target_ratio)))
        left = (src_w - new_w) // 2
        cropped = img.crop((left, 0, left + new_w, src_h))
    else:
        new_h = max(1, int(round(src_w / target_ratio)))
        top = (src_h - new_h) // 2
        cropped = img.crop((0, top, src_w, top + new_h))
    return cropped.resize((target_width, target_height), Image.Resampling.LANCZOS)


def generate_images(idea, count=DEFAULT_IMAGE_COUNT, job_id=None):
    if not job_id:
        job_id = uuid.uuid4().hex

    count = max(1, min(int(count), 8))
    results = {}

    def _render_scene(index):
        prompt = (
            "Cinematic vertical 9:16 scene for a video about "
            f"{idea}. Scene {index + 1} of {count}. "
            "Consistent visual style, realistic lighting, "
            "no text, no watermark."
        )
        image_bytes = generate_image(prompt)
        if not image_bytes:
            logger.warning("Image %s returned no data", index + 1)
            return None
        filename = f"{job_id}img{index + 1}.jpg"
        path = os.path.join(OUTPUT_DIR, filename)
        with Image.open(BytesIO(image_bytes)) as source:
            framed = _crop_to_aspect_fill(source.convert("RGB"), VIDEO_WIDTH, VIDEO_HEIGHT)
            framed.save(path, "JPEG", quality=92, optimize=True)
        return path

    workers = min(3, count)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(_render_scene, idx): idx for idx in range(count)}
        for future in as_completed(futures):
            idx = futures[future]
            try:
                path = future.result()
                if path:
                    results[idx] = path
            except ImageGenerationError:
                logger.exception("Image provider failed on scene %s", idx + 1)
            except Exception:
                logger.exception("Could not save image scene %s", idx + 1)

    paths = [results[idx] for idx in sorted(results)]
    if not paths:
        raise RuntimeError(
            "Koi image generate nahi hui. Image provider, token "
            "aur provider access check karo."
        )

    return paths


def select_edge_tts_voice(text):
    """Choose a Hindi Edge TTS voice for Hindi/Devanagari scripts, else English."""
    content = str(text or "")
    if re.search(r"[\u0900-\u097F]", content):
        return "hi-IN-MadhurNeural"
    if re.search(r"\b(hai|hain|nahi|karo|kya|aur|mein|aap|hum|kaise)\b", content.lower()):
        return "hi-IN-MadhurNeural"
    return "en-GB-RyanNeural"


async def tts_edge(text, path, voice=None):
    chosen_voice = voice or select_edge_tts_voice(text)
    await edge_tts.Communicate(
        text=text,
        voice=chosen_voice,
    ).save(path)


def generate_voice_edge(script, job_id):
    path = os.path.join(OUTPUT_DIR, f"{job_id}_voice_edge.mp3")
    asyncio.run(tts_edge(script, path))
    if not os.path.isfile(path) or os.path.getsize(path) == 0:
        raise RuntimeError("Edge TTS ne audio file nahi banayi.")
    return path


def generate_voice(script, job_id):
    path = os.path.join(OUTPUT_DIR, f"{job_id}_voice.mp3")
    gTTS(text=script, lang="hi").save(path)
    if not os.path.isfile(path) or os.path.getsize(path) == 0:
        raise RuntimeError("gTTS ne audio file nahi banayi.")
    return path


def create_voice(script, job_id):
    if USE_EDGE_TTS:
        try:
            return generate_voice_edge(script, job_id)
        except Exception:
            logger.exception("Edge TTS failed; trying gTTS")
    return generate_voice(script, job_id)


def set_clip_duration(clip, duration):
    if hasattr(clip, "with_duration"):
        return clip.with_duration(duration)
    return clip.set_duration(duration)


def resize_clip(clip, size):
    if hasattr(clip, "resized"):
        return clip.resized(new_size=size)
    return clip.resize(newsize=size)


def trim_clip(clip, start, end):
    if hasattr(clip, "subclipped"):
        return clip.subclipped(start, end)
    return clip.subclip(start, end)


def attach_audio(video, audio):
    if hasattr(video, "with_audio"):
        return video.with_audio(audio)
    return video.set_audio(audio)


def get_audio_duration(path):
    audio = AudioFileClip(path)
    try:
        duration = float(audio.duration or 0)
        if duration <= 0:
            raise ValueError("Audio duration valid nahi hai.")
        return duration
    finally:
        audio.close()


def images_to_video(paths, output_path, audio_duration):
    if not paths:
        raise ValueError("Video banane ke liye images nahi mili.")
    if audio_duration <= 0:
        raise ValueError("Audio duration invalid hai.")

    clips = []
    video = None

    try:
        duration_per_image = audio_duration / len(paths)
        for path in paths:
            clip = ImageClip(path)
            clip = set_clip_duration(clip, duration_per_image)
            if getattr(clip, "size", None) != (VIDEO_WIDTH, VIDEO_HEIGHT):
                clip = resize_clip(clip, (VIDEO_WIDTH, VIDEO_HEIGHT))
            clips.append(clip)

        video = concatenate_videoclips(clips, method="compose")
        video.write_videofile(
            output_path,
            fps=VIDEO_FPS,
            codec="libx264",
            audio=False,
            logger=None,
        )

        if not os.path.isfile(output_path):
            raise RuntimeError("Silent video file create nahi hui.")
        return output_path
    finally:
        if video is not None:
            video.close()
        for clip in clips:
            try:
                clip.close()
            except Exception:
                logger.exception("Image clip cleanup failed")


def merge_all(video_path, voice_path, output_path):
    video = None
    audio = None
    final = None

    try:
        video = VideoFileClip(video_path)
        audio = AudioFileClip(voice_path)

        duration = min(
            float(video.duration or 0),
            float(audio.duration or 0),
        )
        if duration <= 0:
            raise ValueError("Video ya voice ki duration invalid hai.")

        video_part = trim_clip(video, 0, duration)
        audio_part = trim_clip(audio, 0, duration)
        final = attach_audio(video_part, audio_part)

        final.write_videofile(
            output_path,
            fps=VIDEO_FPS,
            codec="libx264",
            audio_codec="aac",
            logger=None,
        )

        if not os.path.isfile(output_path):
            raise RuntimeError("Final MP4 create nahi hui.")
        return output_path
    finally:
        if final is not None:
            final.close()
        if video is not None:
            video.close()
        if audio is not None:
            audio.close()


def video_background(topic, job_id, model_provider="groq"):
    silent_path = os.path.join(OUTPUT_DIR, f"{job_id}_silent.mp4")
    final_path = os.path.join(OUTPUT_DIR, f"{job_id}_final.mp4")

    try:
        update_video_job(
            job_id,
            status="processing",
            topic=topic,
            video_url=None,
            error=None,
        )

        script = generate_script(topic, model_provider=model_provider)
        voice_path = create_voice(script, job_id)
        images = generate_images(
            topic,
            count=DEFAULT_IMAGE_COUNT,
            job_id=job_id,
        )
        audio_duration = get_audio_duration(voice_path)
        images_to_video(images, silent_path, audio_duration)
        merge_all(silent_path, voice_path, final_path)

        update_video_job(
            job_id,
            status="completed",
            script=script,
            video_url=f"/generated/{os.path.basename(final_path)}",
            error=None,
        )
        logger.info("Video job %s completed", job_id)
    except Exception as exc:
        logger.exception("Video job %s failed", job_id)
        update_video_job(
            job_id,
            status="failed",
            video_url=None,
            error=str(exc)[:500],
        )
    finally:
        try:
            if os.path.isfile(silent_path):
                os.remove(silent_path)
        except OSError:
            logger.warning("Could not remove temporary video: %s", silent_path)


def start_video_job(topic):
    topic = str(topic or "").strip()
    if not topic:
        raise ValueError("Video topic required hai.")

    job_id = uuid.uuid4().hex
    update_video_job(
        job_id,
        status="queued",
        topic=topic,
        video_url=None,
        error=None,
    )

    worker = threading.Thread(
        target=video_background,
        args=(topic, job_id),
        daemon=True,
    )
    worker.start()

    return {
        "job_id": job_id,
        "status": "queued",
        "status_url": f"/video_status/{job_id}",
    }


def speak_async(text):
    if text:
        speak_queue.put(str(text))

