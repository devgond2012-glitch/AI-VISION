from flask import Blueprint, jsonify, request

from core.compat import resolve_main_attr
from ml.price_predictor import model, predict_house_price

bp = Blueprint("ml", __name__)


@bp.route("/predict_price", methods=["POST"])
def predict_price():
    active_model = resolve_main_attr("model", model)
    if active_model is None:
        return jsonify({"predicted_price": "Model not loaded"})
    try:
        data = request.get_json(silent=True) or {}
        prediction = predict_house_price(
            (float(data["size"]), int(data["bedrooms"]), float(data["bathrooms"])),
            active_model=active_model,
        )
        return jsonify({"predicted_price": round(prediction, 2)})
    except Exception as exc:
        print("Prediction Error:", exc)
        return jsonify({"predicted_price": "Error"})
