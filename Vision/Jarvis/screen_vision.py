"""
screen_vision.py
Local Zero-Latency Vision & Autonomous Grounding Tools for JARVIS.
Built by Swayam Dhawale, Founder of Pulse of AI.
"""

import os
import io
import asyncio
import pyautogui
from PIL import Image
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
api_key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
client = genai.Client(api_key=api_key) if api_key else None

def _get_client():
    global client
    if client is None:
        key = os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY")
        if key:
            client = genai.Client(api_key=key)
    return client

async def analyze_screen(prompt: str = "Analyze what is visible on my screen.") -> str:
    """Takes a live screenshot and analyzes it using Gemini Multimodal Vision."""
    try:
        c = _get_client()
        if not c:
            return "Google API key is not configured for screen analysis, sir."

        # Take screenshot
        screenshot = await asyncio.to_thread(pyautogui.screenshot)
        img_byte_arr = io.BytesIO()
        screenshot.save(img_byte_arr, format='JPEG', quality=85)
        image_bytes = img_byte_arr.getvalue()

        # Send to Gemini Vision
        response = await asyncio.to_thread(
            c.models.generate_content,
            model='gemini-3.6-flash',
            contents=[
                types.Part.from_bytes(data=image_bytes, mime_type='image/jpeg'),
                f"You are JARVIS assisting the user. Answer in 2-3 concise sentences: {prompt}"
            ]
        )
        if response and response.text:
            return response.text.strip()
        return "Screen analyzed, but no visual insights could be generated, sir."
    except Exception as e:
        return f"Visual inspection failed: {str(e)}"

async def find_ui_element(element_name: str) -> str:
    """Locates a specific UI element, button, or link on screen."""
    try:
        c = _get_client()
        if not c:
            return "Vision grounding engine requires GOOGLE_API_KEY, sir."

        screenshot = await asyncio.to_thread(pyautogui.screenshot)
        w, h = screenshot.size
        img_byte_arr = io.BytesIO()
        screenshot.save(img_byte_arr, format='JPEG', quality=85)
        image_bytes = img_byte_arr.getvalue()

        query = (
            f"Detect the pixel coordinate of '{element_name}' on this screen of dimensions {w}x{h}. "
            "Reply with 'FOUND: [x, y]' where x and y are the center coordinates, or 'NOT_FOUND'."
        )
        response = await asyncio.to_thread(
            c.models.generate_content,
            model='gemini-3.6-flash',
            contents=[
                types.Part.from_bytes(data=image_bytes, mime_type='image/jpeg'),
                query
            ]
        )
        text = response.text.strip() if response and response.text else ""
        if "FOUND" in text:
            import re
            coords = re.findall(r'\d+', text)
            if len(coords) >= 2:
                x, y = int(coords[0]), int(coords[1])
                await asyncio.to_thread(pyautogui.moveTo, x, y, duration=0.3)
                return f"Located '{element_name}' at coordinates ({x}, {y}) on your display, sir."
        return f"Could not precisely locate '{element_name}' on the current screen, sir."
    except Exception as e:
        return f"UI Grounding failed: {str(e)}"

async def skip_youtube_ad() -> str:
    """Autonomously searches for YouTube 'Skip Ad' buttons on screen and clicks them."""
    try:
        screenshot = await asyncio.to_thread(pyautogui.screenshot)
        w, h = screenshot.size
        
        # Standard YouTube skip ad positions are usually bottom right of the video player
        # First attempt: search via Vision API
        c = _get_client()
        if c:
            img_byte_arr = io.BytesIO()
            screenshot.save(img_byte_arr, format='JPEG', quality=75)
            image_bytes = img_byte_arr.getvalue()

            query = (
                f"Is there a YouTube 'Skip Ad', 'Skip Ads', or 'Skip' button on this screen ({w}x{h})? "
                "If yes, return coordinates as 'CLICK: [x, y]'. If no ad button is found, return 'NO_AD'."
            )
            response = await asyncio.to_thread(
                c.models.generate_content,
                model='gemini-3.6-flash',
                contents=[
                    types.Part.from_bytes(data=image_bytes, mime_type='image/jpeg'),
                    query
                ]
            )
            text = response.text.strip() if response and response.text else ""
            if "CLICK" in text:
                import re
                coords = re.findall(r'\d+', text)
                if len(coords) >= 2:
                    x, y = int(coords[0]), int(coords[1])
                    await asyncio.to_thread(pyautogui.click, x, y)
                    return "Advertisement bypassed successfully, sir."

        # Fallback click at common YouTube Skip Ad coordinate (relative to screen)
        # Typically around 70-85% width, 65-80% height in full / normal mode
        fallback_x = int(w * 0.78)
        fallback_y = int(h * 0.72)
        await asyncio.to_thread(pyautogui.click, fallback_x, fallback_y)
        return "Dispatched skip advertisement interaction sequence, sir."
    except Exception as e:
        return f"Ad skip sequence error: {str(e)}"

