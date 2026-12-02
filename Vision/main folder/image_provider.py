import base64

import requests

from config import HF_IMAGE_MODEL, HF_TOKEN


class ImageGenerationError(RuntimeError):
    def __init__(self, message, status_code=502):
        super().__init__(message)
        self.status_code = status_code


def check_image_engine():
    return {
        "provider": "Hugging Face Inference (Nscale)",
        "model": HF_IMAGE_MODEL,
        "configured": bool(HF_TOKEN),
        "error": None if HF_TOKEN else (
            "Set HF_TOKEN in the project .env.local file. Create a Hugging Face token "
            "with Inference Providers permission, then restart Vision."
        ),
    }


def _decode_image(encoded):
    try:
        return base64.b64decode(encoded, validate=True)
    except (ValueError, TypeError) as exc:
        raise ImageGenerationError("Hugging Face returned invalid image data.") from exc


def generate_image(prompt):
    if not HF_TOKEN:
        raise ImageGenerationError(
            "Hugging Face image generation is not configured. Add HF_TOKEN "
            "to the project .env.local file and restart Vision.",
            status_code=503,
        )

    try:
        response = requests.post(
            "https://router.huggingface.co/nscale/v1/images/generations",
            headers={
                "Authorization": f"Bearer {HF_TOKEN}",
                "Content-Type": "application/json",
            },
            json={
                "model": HF_IMAGE_MODEL,
                "prompt": prompt,
                "size": "1024x1024",
                "response_format": "b64_json",
            },
            timeout=120,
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
        status = exc.response.status_code if exc.response is not None else "unknown"
        error_body = {}
        if exc.response is not None:
            try:
                body = exc.response.json()
            except ValueError:
                body = {}
            if isinstance(body, dict):
                error_body = body
        provider_error = error_body.get("error", "")
        if isinstance(provider_error, dict):
            error_text = " ".join(
                str(provider_error.get(field, ""))
                for field in ("code", "type", "message")
            ).lower()
        else:
            error_text = str(provider_error).lower()
        error_text += " " + str(error_body.get("message", "")).lower()

        if status == 401:
            message = "Hugging Face rejected HF_TOKEN. Check that it is valid and has Inference Providers permission."
        elif status == 402 or any(term in error_text for term in ("credit", "billing", "payment")):
            message = "Hugging Face or its inference provider needs available credits/payment to generate images. Check your Hugging Face Inference Providers billing and usage."
            status = 402
        elif status == 403:
            message = "Hugging Face denied this image request. Check the token's Inference Providers permission and access to the model."
        elif status == 404:
            message = f"The Hugging Face provider does not currently serve model {HF_IMAGE_MODEL}. Check the selected model's Inference Providers."
        elif status == 429:
            message = "Hugging Face image request limit was reached. Wait briefly and try again."
        elif status == 503:
            message = "The Hugging Face image provider is temporarily unavailable. Try again shortly."
        else:
            message = f"Hugging Face Inference rejected the request (HTTP {status}). Check model and provider access."
        raise ImageGenerationError(message, status_code=status if isinstance(status, int) else 502) from exc
    except requests.RequestException as exc:
        raise ImageGenerationError(
            f"Hugging Face image request failed: {type(exc).__name__}."
        ) from exc

    try:
        content_type = response.headers.get("Content-Type", "").lower()
        if content_type.startswith("image/"):
            return response.content
        data = response.json().get("data", [])
        encoded = data[0].get("b64_json") if data and isinstance(data[0], dict) else None
        if not encoded:
            raise ImageGenerationError("Hugging Face returned no image data.")
        return _decode_image(encoded)
    except (ValueError, TypeError, IndexError, AttributeError) as exc:
        raise ImageGenerationError(
            "Hugging Face returned an invalid image response."
        ) from exc
