import os
from pathlib import Path

from PIL import Image


def validate_image(path: str, width: int = None, height: int = None) -> dict:
    file_path = Path(path)
    if not file_path.is_file() or file_path.stat().st_size < 100:
        raise ValueError("Image file is missing or empty.")
    with Image.open(file_path) as image:
        image.verify()
    with Image.open(file_path) as image:
        actual_width, actual_height = image.size
    if width and actual_width != width:
        raise ValueError("Rendered image width is incorrect.")
    if height and actual_height != height:
        raise ValueError("Rendered image height is incorrect.")
    return {
        "valid": True,
        "path": str(file_path),
        "width": actual_width,
        "height": actual_height,
        "bytes": file_path.stat().st_size,
    }
