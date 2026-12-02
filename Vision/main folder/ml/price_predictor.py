import os
import re
import sys
from pathlib import Path

MAIN_DIR = Path(__file__).resolve().parent.parent
if str(MAIN_DIR) not in sys.path:
    sys.path.insert(0, str(MAIN_DIR))

import joblib
import pandas as pd

from core.config import MODEL_FILE

model = None


def load_price_model(path=None):
    global model
    target_path = path or MODEL_FILE
    if os.path.isfile(target_path):
        try:
            model = joblib.load(target_path)
            print("Price Model Loaded from", target_path)
            return model
        except Exception as exc:
            print("Model load error:", exc)
    model = None
    return None


# Initial attempt to load
load_price_model()


def extract_house_details(text):
    text = (text or "").lower()
    total_sqft = bedrooms = bathrooms = None
    size_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:sq\.?\s*ft|sqft|square\s*feet)", text)
    bhk_match = re.search(r"(\d+)\s*(?:bhk|bedroom|bedrooms)", text)
    bath_match = re.search(r"(\d+(?:\.\d+)?)\s*(?:bath|baths|bathroom|bathrooms)", text)
    if size_match:
        total_sqft = float(size_match.group(1))
    if bhk_match:
        bedrooms = int(bhk_match.group(1))
    if bath_match:
        bathrooms = float(bath_match.group(1))
    numbers = re.findall(r"\d+(?:\.\d+)?", text)
    if len(numbers) == 3 and (total_sqft is None or bedrooms is None or bathrooms is None):
        values = list(map(float, numbers))
        total_sqft = total_sqft if total_sqft is not None else values[0]
        bedrooms = bedrooms if bedrooms is not None else int(values[1])
        bathrooms = bathrooms if bathrooms is not None else values[2]
    if total_sqft and bedrooms and bathrooms is not None and total_sqft > 0 and bedrooms > 0 and bathrooms > 0:
        return float(total_sqft), int(bedrooms), float(bathrooms)
    return None


def predict_house_price(details, active_model=None):
    current_model = active_model if active_model is not None else model
    if current_model is None:
        raise RuntimeError("Price model not loaded.")
    features = pd.DataFrame([details], columns=["total_sqft", "size", "bath"])
    return float(current_model.predict(features)[0])

