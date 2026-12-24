import base64
import os
import requests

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
    hf_token = get_hf_token()
    configured = bool(hf_token)
    return {
        "provider": "Hugging Face Inference",
        "model": get_hf_model(),
        "configured": configured,
        "error": None if configured else (
            "Set HF_TOKEN in the server environment or desktop .env.local file, "
            "then restart Vision."
        ),
    }


def _decode_image(encoded):
    try:
        return base64.b64decode(encoded, validate=True)
    except (ValueError, TypeError) as exc:
        raise ImageGenerationError("Image provider returned invalid base64 image data.") from exc


def _extract_error_detail(response):
    try:
        body = response.json()
        if isinstance(body, dict):
            err = body.get("error")
            if isinstance(err, dict):
                return str(err.get("message") or err)
            if err:
                return str(err)
            if body.get("message"):
                return str(body["message"])
    except ValueError:
        pass
    return (response.text or "").strip()[:240]


def _classify_http_error(provider_label, status, detail, model_name=""):
    lower = (detail or "").lower()
    if status == 401:
        return ImageGenerationError(
            f"{provider_label} rejected credentials (HTTP 401). Check your API token.",
            status_code=401,
        )
    if status == 402 or "credit" in lower or "billing" in lower or "quota" in lower:
        return ImageGenerationError(
            f"{provider_label} requires available credits or billing (HTTP {status}).",
            status_code=402,
        )
    if status == 403:
        return ImageGenerationError(
            f"{provider_label} denied access to {model_name or 'the requested model'} (HTTP 403).",
            status_code=403,
        )
    if status == 429:
        return ImageGenerationError(
            f"{provider_label} rate limit reached (HTTP 429). Please wait and try again.",
            status_code=429,
        )
    if status == 503:
        return ImageGenerationError(
            f"{provider_label} model is loading or temporarily unavailable (HTTP 503).",
            status_code=503,
        )
    return ImageGenerationError(
        f"{provider_label} rejected the request (HTTP {status}): {detail or 'Unknown error'}",
        status_code=status,
    )


def _try_hf_router(provider, model_name, prompt, token, timeout=35):
    """Attempt image generation via HF OpenAI-compatible router."""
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
        timeout=timeout,
    )
    if response.status_code == 200:
        data = response.json()
        items = data.get("data")
        if items and isinstance(items, list):
            b64_str = items[0].get("b64_json")
            if b64_str:
                return _decode_image(b64_str), None
        return None, ImageGenerationError("Hugging Face returned an empty image payload.", status_code=502)

    detail = _extract_error_detail(response)
    return None, _classify_http_error(f"Hugging Face ({provider})", response.status_code, detail, model_name)


def _try_hf_serverless(model_name, prompt, token, timeout=40):
    """Attempt image generation via current HF Router Serverless Inference endpoint."""
    url = f"https://router.huggingface.co/hf-inference/models/{model_name}"
    response = requests.post(
        url,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "x-use-cache": "false",
        },
        json={"inputs": prompt},
        timeout=timeout,
    )
    if response.status_code == 200:
        raw_bytes = response.content
        if raw_bytes and (
            raw_bytes.startswith(b"\x89PNG")
            or raw_bytes.startswith(b"\xff\xd8\xff")
            or raw_bytes.startswith(b"RIFF")
        ):
            return raw_bytes, None
        return None, ImageGenerationError("Hugging Face returned non-image response bytes.", status_code=502)

    detail = _extract_error_detail(response)
    return None, _classify_http_error("Hugging Face (hf-inference)", response.status_code, detail, model_name)


def generate_image(prompt):
    hf_token = get_hf_token()
    if not hf_token:
        raise ImageGenerationError(
            "Image generation is not configured. Set HF_TOKEN in "
            "the server environment or desktop .env.local file, then restart Vision.",
            status_code=503,
        )

    clean_prompt = str(prompt or "").strip()
    if not clean_prompt:
        raise ImageGenerationError("Image prompt cannot be empty.", status_code=400)

    model_name = get_hf_model()
    last_error = None

    for provider in ("hf-inference", "nscale", "together", "fal-ai"):
        try:
            if provider == "hf-inference":
                img, err = _try_hf_serverless(model_name, clean_prompt, hf_token)
            else:
                img, err = _try_hf_router(provider, model_name, clean_prompt, hf_token)
            if img:
                return img
            if err is not None:
                last_error = err
                if err.status_code in (401, 402):
                    break
        except requests.exceptions.Timeout:
            last_error = ImageGenerationError(
                f"Hugging Face ({provider}) timed out.", status_code=504
            )
        except requests.exceptions.ConnectionError:
            last_error = ImageGenerationError(
                "Could not connect to Hugging Face Inference. Check internet connection.",
                status_code=502,
            )
        except ImageGenerationError as exc:
            last_error = exc
        except Exception as exc:
            last_error = ImageGenerationError(f"Hugging Face ({provider}) error: {exc}", status_code=502)

    if last_error is not None:
        raise last_error
    raise ImageGenerationError("No image was returned by Hugging Face providers.", status_code=502)
