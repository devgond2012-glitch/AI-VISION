import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestRegressor
import pickle

print("Loading dataset...")

df = pd.read_csv("House_Data.csv")

print("Total rows:",len(df))


# ========= CLEAN SIZE =========
df["size"] = df["size"].str.extract(r'(\d+)')
df["size"] = pd.to_numeric(df["size"], errors="coerce")


# ========= CLEAN SQFT =========
def convert_sqft(x):

    if isinstance(x,str):

        if '-' in x:
            tokens = x.split('-')
            return (float(tokens[0]) + float(tokens[1])) / 2

        try:
            return float(x)

        except:
            return None

    return x


df["total_sqft"] = df["total_sqft"].apply(convert_sqft)


# ========= CLEAN BATH =========
df["bath"] = pd.to_numeric(df["bath"], errors="coerce")


# ========= CLEAN PRICE =========
df["price"] = pd.to_numeric(df["price"], errors="coerce")


# ========= DROP BAD DATA =========
df = df.dropna()


print("Rows after cleaning:",len(df))


# ========= FEATURES =========
X = df[["total_sqft","size","bath"]]
y = df["price"]


# ========= TRAIN TEST =========
X_train,X_test,y_train,y_test = train_test_split(X,y,test_size=0.2,random_state=42)


print("Training model...")

model = RandomForestRegressor(n_estimators=200, random_state=42, n_jobs=-1)

model.fit(X_train,y_train)


score = model.score(X_test,y_test)

print("Model Accuracy:",score)


# ========= SAVE MODEL =========
pickle.dump(model,open("model.pkl","wb"))

print("✅ Model saved as model.pkl")