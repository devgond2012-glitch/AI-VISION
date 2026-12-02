"""
Vision AI dataset loader and quality checker
Usage:
  python load_vision_dataset.py
  python load_vision_dataset.py vision_ai_learning_dataset.csv

Install dependency once:
  python -m pip install pandas
"""
from pathlib import Path
import sys
import pandas as pd

REQUIRED_COLUMNS = [
    "intent", "user_query", "ideal_response", "category", "source", "split"
]

def main():
    default_file = Path(__file__).with_name("vision_ai_learning_dataset.csv")
    csv_file = Path(sys.argv[1]) if len(sys.argv) > 1 else default_file

    if not csv_file.exists():
        raise FileNotFoundError(
            f"Dataset nahi mili: {csv_file}\n"
            "CSV file ko is Python file ke same folder mein rakhein "
            "ya command mein CSV ka path dein."
        )

    data = pd.read_csv(csv_file, keep_default_na=True)
    print("\\n=== Vision AI Dataset Report ===")
    print(f"File: {csv_file.resolve()}")
    print(f"Rows: {len(data)}")
    print(f"Columns: {len(data.columns)}")
    print("\\nColumn names:", list(data.columns))

    missing_columns = [col for col in REQUIRED_COLUMNS if col not in data.columns]
    if missing_columns:
        raise ValueError(f"Required columns missing: {missing_columns}")

    print("\\n--- Data types ---")
    print(data.dtypes.to_string())

    print("\\n--- Missing values per column ---")
    print(data.isna().sum().to_string())

    print("\\n--- Duplicate rows ---")
    print(int(data.duplicated().sum()))

    # Check blank text cells as well as true missing values.
    text_columns = ["intent", "user_query", "ideal_response", "category", "source", "split"]
    blank_counts = {
        col: int(data[col].fillna("").astype(str).str.strip().eq("").sum())
        for col in text_columns
    }
    print("\\n--- Blank text fields ---")
    print(pd.Series(blank_counts).to_string())

    print("\\n--- Examples per intent ---")
    print(data["intent"].value_counts(dropna=False).to_string())

    print("\\n--- Split distribution ---")
    print(data["split"].value_counts(dropna=False).to_string())

    # Export a cleaned copy; preserve original dataset.
    cleaned = data.drop_duplicates().copy()
    for col in text_columns:
        cleaned[col] = cleaned[col].fillna("").astype(str).str.strip()
    cleaned = cleaned[
        cleaned["user_query"].ne("") & cleaned["ideal_response"].ne("")
    ]
    cleaned_path = csv_file.with_name(csv_file.stem + "_cleaned.csv")
    cleaned.to_csv(cleaned_path, index=False, encoding="utf-8-sig")

    print(f"\\nCleaned copy saved to: {cleaned_path.resolve()}")
    print("Note: cleaning is basic; review labels and responses manually before training.")

if __name__ == "__main__":
    main()
