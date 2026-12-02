import asyncio
import base64
import os
import queue
import threading
from io import BytesIO

import edge_tts
import requests
from gtts import gTTS
from moviepy import AudioFileClip, ImageClip, VideoFileClip, concatenate_videoclips
from PIL import Image

from ai_service import ask_groq
from config import IMAGE_API_URL, OUTPUT_DIR

speak_queue = queue.Queue()
video_jobs = {}
video_jobs_lock = threading.Lock()
USE_EDGE_TTS = True


def speak_worker():
    try:
        import pyttsx3
        engine = pyttsx3.init()
    except Exception as exc:
        print("TTS initialization error:", exc)
        return
    while True:
        text = speak_queue.get()
        try:
            if text is None:
                break
            engine.say(str(text))
            engine.runAndWait()
        except Exception as exc:
            print("TTS Error:", exc)
        finally:
            speak_queue.task_done()


threading.Thread(target=speak_worker, daemon=True).start()


def speak_async(text):
    if text:
        speak_queue.put(text)


def generate_image(prompt):
    try:
        response = requests.post(IMAGE_API_URL, json={
            "prompt": prompt, "steps": 20, "width": 720, "height": 1280,
            "sampler_index": "Euler a",
        }, timeout=90)
        response.raise_for_status()
        images = response.json().get("images", [])
        return base64.b64decode(images[0].split(",", 1)[-1]) if images else None
    except requests.exceptions.ConnectionError:
        print("Image Error: Stable Diffusion API is not reachable at", IMAGE_API_URL)
    except requests.exceptions.Timeout:
        print("Image Error: Stable Diffusion API timed out")
    except Exception as exc:
        print("Image Error:", repr(exc))
    return None


def generate_script(idea):
    return ask_groq(f"Write a motivational Hindi script of approximately 60 seconds about: {idea}. Return only the script.")


def generate_images(idea, count=5, job_id=None):
    paths = []
    for index in range(count):
        image_bytes = generate_image(f"Ultra realistic cinematic vertical 9:16 scene about {idea}, scene {index + 1}, no text, no watermark")
        if image_bytes:
            try:
                path = os.path.join(OUTPUT_DIR, f"{job_id}_img_{index + 1}.jpg")
                Image.open(BytesIO(image_bytes)).convert("RGB").save(path, "JPEG", quality=95)
                paths.append(path)
            except Exception as exc:
                print("Image save error:", exc)
    return paths


def generate_voice(script, job_id):
    path = os.path.join(OUTPUT_DIR, f"{job_id}_voice.mp3")
    gTTS(text=script, lang="hi").save(path)
    return path


async def tts_edge(text, path):
    await edge_tts.Communicate(text=text, voice="hi-IN-MadhurNeural").save(path)


def generate_voice_edge(script, job_id):
    path = os.path.join(OUTPUT_DIR, f"{job_id}_voice_edge.mp3")
    asyncio.run(tts_edge(script, path))
    return path


def get_audio_duration(path):
    clip = AudioFileClip(path)
    try:
        return max(float(clip.duration or 0), 1)
    finally:
        clip.close()


def images_to_video(paths, output_path, audio_duration):
    if not paths:
        raise ValueError("Video banane ke liye images nahi mili.")
    clips = []
    video = None
    try:
        duration = max(2, audio_duration / len(paths))
        clips = [ImageClip(path).set_duration(duration).resize(newsize=(720, 1280)) for path in paths]
        video = concatenate_videoclips(clips, method="compose")
        video.write_videofile(output_path, fps=24, codec="libx264", audio=False, logger=None)
        return output_path
    finally:
        if video:
            video.close()
        for clip in clips:
            clip.close()


def merge_all(video_path, voice_path, output_path):
    video = audio = final = None
    try:
        video = VideoFileClip(video_path)
        audio = AudioFileClip(voice_path)
        duration = min(video.duration, audio.duration)
        final = video.subclip(0, duration).set_audio(audio.subclip(0, duration))
        final.write_videofile(output_path, fps=24, codec="libx264", audio_codec="aac", logger=None)
        return output_path
    finally:
        if final:
            final.close()
        elif video:
            video.close()
        if audio:
            audio.close()


def video_background(topic, job_id):
    try:
        with video_jobs_lock:
            video_jobs[job_id] = {"status": "processing", "topic": topic, "video_url": None, "error": None}
        script = generate_script(topic)
        try:
            voice = generate_voice_edge(script, job_id) if USE_EDGE_TTS else generate_voice(script, job_id)
        except Exception:
            voice = generate_voice(script, job_id)
        images = generate_images(topic, 5, job_id)
        silent = os.path.join(OUTPUT_DIR, f"{job_id}_silent.mp4")
        final = os.path.join(OUTPUT_DIR, f"{job_id}_final.mp4")
        images_to_video(images, silent, get_audio_duration(voice))
        merge_all(silent, voice, final)
        with video_jobs_lock:
            video_jobs[job_id] = {"status": "completed", "topic": topic, "video_url": f"/generated/{os.path.basename(final)}", "error": None}
    except Exception as exc:
        print("Video Error:", exc)
        with video_jobs_lock:
            video_jobs[job_id] = {"status": "failed", "topic": topic, "video_url": None, "error": str(exc)}
