import base64
import io
import os
import requests
from PIL import Image

from core.config import HF_IMAGE_MODEL, HF_TOKEN


class ImageGenerationError(RuntimeError):
    def __init__(self, message, status_code=502):
        super().__init__(message)
        self.status_code = status_code


def get_hf_token():
    token = HF_TOKEN or os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACEHUB_API_TOKEN")
    if token and not token.lower().startswith(("your_", "replace", "<")):
        return token.strip().strip('"').strip("'")
    return None


def get_hf_model():
    return HF_IMAGE_MODEL or os.getenv("HF_IMAGE_MODEL", "black-forest-labs/FLUX.1-schnell")


def check_image_engine():
    token = get_hf_token()
    configured = bool(token)
    return {
        "provider": "Hugging Face Inference",
        "model": get_hf_model(),
        "configured": configured,
        "error": None if configured else (
            "Set HF_TOKEN in the project .env.local file. Create a Hugging Face token "
            "with Inference Providers permission, then restart Vision."
        ),
    }


def _decode_image(encoded):
    try:
        return base64.b64decode(encoded, validate=True)
    except (ValueError, TypeError) as exc:
        raise ImageGenerationError("Hugging Face returned invalid image data.") from exc


def _try_openai_style_router(provider, model_name, prompt, token):
    """Attempt image generation using HF OpenAI-compatible router endpoints."""
    url = f"https://router.huggingface.co/{provider}/v1/images/generations"
    response = requests.post(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
        json={
            "model": model_name,
            "prompt": prompt,
            "size": "1024x1024",
            "response_format": "b64_json",
        },
        timeout=90,
    )
    if response.status_code == 200:
        data = response.json()
        items = data.get("data")
        if items and isinstance(items, list):
            b64_str = items[0].get("b64_json")
            if b64_str:
                return _decode_image(b64_str)
    return None


def _try_serverless_inference(model_name, prompt, token):
    """Attempt image generation using HF Serverless Inference API endpoints."""
    endpoints = [
        f"https://router.huggingface.co/hf-inference/models/{model_name}",
        f"https://api-inference.huggingface.co/models/{model_name}",
        "https://api-inference.huggingface.co/models/black-forest-labs/FLUX.1-schnell",
        "https://api-inference.huggingface.co/models/stabilityai/stable-diffusion-xl-base-1.0",
    ]
    for url in endpoints:
        try:
            response = requests.post(
                url,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json",
                    "x-use-cache": "false",
                },
                json={"inputs": prompt},
                timeout=90,
            )
            if response.status_code == 200:
                raw_bytes = response.content
                # Verify that response is a valid image (PNG/JPEG)
                if raw_bytes and (
                    raw_bytes.startswith(b"\x89PNG")
                    or raw_bytes.startswith(b"\xff\xd8\xff")
                    or raw_bytes.startswith(b"RIFF")
                ):
                    return raw_bytes
        except Exception:
            continue
    return None


def generate_image(prompt):
    token = get_hf_token()
    if not token:
        raise ImageGenerationError(
            "Hugging Face image generation is not configured. Add HF_TOKEN "
            "to the project .env.local file and restart Vision.",
            status_code=503,
        )

    clean_prompt = str(prompt or "").strip()
    if not clean_prompt:
        raise ImageGenerationError("Image prompt cannot be empty.", status_code=400)

    model_name = get_hf_model()
    last_error_message = None
    last_status = 502

    # 1. Try providers via router (nscale, fal-ai, together)
    for provider in ("nscale", "together", "fal-ai"):
        try:
            img = _try_openai_style_router(provider, model_name, clean_prompt, token)
            if img:
                return img
        except Exception as exc:
            last_error_message = str(exc)

    # 2. Try Hugging Face Serverless Inference fallback
    try:
        serverless_img = _try_serverless_inference(model_name, clean_prompt, token)
        if serverless_img:
            return serverless_img
    except Exception as exc:
        last_error_message = str(exc)

    # 3. Direct detailed request to diagnose exact provider error
    try:
        primary_url = f"https://router.huggingface.co/nscale/v1/images/generations"
        response = requests.post(
            primary_url,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            json={
                "model": model_name,
                "prompt": clean_prompt,
                "size": "1024x1024",
                "response_format": "b64_json",
            },
            timeout=30,
        )
        response.raise_for_status()
    except requests.exceptions.ConnectionError as exc:
        raise ImageGenerationError(
            "Could not connect to Hugging Face Inference. Check this computer's internet connection."
        ) from exc
    except requests.exceptions.Timeout as exc:
        raise ImageGenerationError(
            "Hugging Face image generation timed out. Try again in a moment.",
            status_code=504,
        ) from exc
    except requests.exceptions.HTTPError as exc:
        status = exc.response.status_code if exc.response is not None else 502
        error_body = {}
        if exc.response is not None:
            try:
                error_body = exc.response.json()
            except ValueError:
                error_body = {}
        provider_error = str(error_body.get("error", "")).lower()

        if status == 401:
            message = "Hugging Face rejected HF_TOKEN. Check that your token is valid and has Inference Providers permissions."
        elif status == 402 or "credit" in provider_error or "billing" in provider_error:
            message = "Hugging Face or its inference provider needs available credits. Check your Hugging Face Inference Providers billing or switch to a free model."
        elif status == 403:
            message = "Hugging Face denied access to model. Check that your token has access to " + model_name
        elif status == 429:
            message = "Hugging Face rate limit reached. Please wait a minute and try again."
        elif status == 503:
            message = "Hugging Face model is currently loading or temporarily unavailable. Please retry in a moment."
        else:
            message = f"Hugging Face rejected the request (HTTP {status}): {provider_error or exc}"
        raise ImageGenerationError(message, status_code=status) from exc
    except Exception as exc:
        raise ImageGenerationError(last_error_message or f"Image generation failed: {exc}", status_code=last_status) from exc

    raise ImageGenerationError("No image was returned by Hugging Face providers.", status_code=502)
