import asyncio
import logging
import os
import queue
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


def update_video_job(job_id, **changes):
    with video_jobs_lock:
        if job_id not in video_jobs:
            video_jobs[job_id] = {}
        video_jobs[job_id].update(changes)


def get_video_job(job_id):
    with video_jobs_lock:
        job = video_jobs.get(job_id)
        return dict(job) if job else {"status": "not_found"}


def generate_script(idea):
    idea = str(idea or "").strip()
    if not idea:
        raise ValueError("Video ka topic khaali hai.")

    script = ask_groq(
        "Write a clear, motivational Hindi voice-over script "
        "of approximately 60 seconds about this topic:\n"
        f"{idea}\n"
        "Return only the spoken script."
    )
    script = str(script or "").strip()
    if not script:
        raise RuntimeError("Groq se video script nahi mili.")
    return script


def generate_images(idea, count=DEFAULT_IMAGE_COUNT, job_id=None):
    if not job_id:
        job_id = uuid.uuid4().hex

    count = max(1, min(int(count), 8))
    paths = []

    for index in range(count):
        prompt = (
            "Cinematic vertical 9:16 scene for a video about "
            f"{idea}. Scene {index + 1} of {count}. "
            "Consistent visual style, realistic lighting, "
            "no text, no watermark."
        )

        try:
            image_bytes = generate_image(prompt)
            if not image_bytes:
                logger.warning("Image %s returned no data", index + 1)
                continue

            filename = f"{job_id}img{index + 1}.jpg"
            path = os.path.join(OUTPUT_DIR, filename)

            with Image.open(BytesIO(image_bytes)) as source:
                source.convert("RGB").save(
                    path,
                    "JPEG",
                    quality=92,
                    optimize=True,
                )

            paths.append(path)
        except ImageGenerationError:
            logger.exception("Image provider failed on scene %s", index + 1)
        except Exception:
            logger.exception("Could not save image scene %s", index + 1)

    if not paths:
        raise RuntimeError(
            "Koi image generate nahi hui. Image provider, token "
            "aur provider access check karo."
        )

    return paths


async def tts_edge(text, path):
    await edge_tts.Communicate(
        text=text,
        voice="en-GB-RyanNeural",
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


def video_background(topic, job_id):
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

        script = generate_script(topic)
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

