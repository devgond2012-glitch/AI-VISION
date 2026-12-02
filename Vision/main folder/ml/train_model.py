import os
import sys
from pathlib import Path

MAIN_DIR = Path(__file__).resolve().parent.parent
if str(MAIN_DIR) not in sys.path:
    sys.path.insert(0, str(MAIN_DIR))

import pickle
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.model_selection import train_test_split

try:
    from core.config import BASE_DIR, MODEL_FILE
except ImportError:
    from config import BASE_DIR, MODEL_FILE

# Search for House_Data.csv in known locations
CSV_CANDIDATES = [
    "House_Data.csv",
    os.path.join(BASE_DIR, "House_Data.csv"),
    os.path.join(BASE_DIR, "unwanted", "House_Data.csv"),
    os.path.join(BASE_DIR, "unwanted", "Bengaluru_House_Data.csv"),
]
CSV_PATH = next((path for path in CSV_CANDIDATES if os.path.isfile(path)), None)

if not CSV_PATH:
    raise FileNotFoundError("House_Data.csv not found in known locations.")

print(f"Loading dataset from {CSV_PATH}...")
df = pd.read_csv(CSV_PATH)
print("Total rows:", len(df))

# ========= CLEAN SIZE =========
df["size"] = df["size"].astype(str).str.extract(r"(\d+)")
df["size"] = pd.to_numeric(df["size"], errors="coerce")


# ========= CLEAN SQFT =========
def convert_sqft(x):
    if isinstance(x, str):
        if "-" in x:
            tokens = x.split("-")
            try:
                return (float(tokens[0]) + float(tokens[1])) / 2
            except Exception:
                return None
        try:
            return float(x)
        except Exception:
            return None
    return x


df["total_sqft"] = df["total_sqft"].apply(convert_sqft)

# ========= CLEAN BATH & PRICE =========
df["bath"] = pd.to_numeric(df["bath"], errors="coerce")
df["price"] = pd.to_numeric(df["price"], errors="coerce")

# ========= DROP BAD DATA =========
df = df.dropna()
print("Rows after cleaning:", len(df))

# ========= FEATURES =========
X = df[["total_sqft", "size", "bath"]]
y = df["price"]

# ========= TRAIN TEST =========
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

print("Training model...")
model = RandomForestRegressor(n_estimators=200, random_state=42, n_jobs=-1)
model.fit(X_train, y_train)

score = model.score(X_test, y_test)
print("Model Accuracy (R2 Score):", score)

# ========= SAVE MODEL =========
os.makedirs(os.path.dirname(MODEL_FILE), exist_ok=True)
with open(MODEL_FILE, "wb") as f:
    pickle.dump(model, f)

print(f"✅ Model saved to: {MODEL_FILE}")

