from pathlib import Path
import joblib
import pandas as pd
from app.schemas import RiskInput

_ML_BUNDLE = None


def _get_ml_bundle():
    global _ML_BUNDLE
    if _ML_BUNDLE is None:
        model_path = Path(__file__).resolve().parent.parent.parent / "ml" / "failure_model.pkl"
        if not model_path.exists():
            raise FileNotFoundError(f"ML model not found at {model_path}")
        _ML_BUNDLE = joblib.load(model_path)
    return _ML_BUNDLE


def predict_project_risk(inputs: RiskInput | dict) -> dict:
    """Predict failure risk class and probabilities using the trained Random Forest model."""
    bundle = _get_ml_bundle()
    model = bundle["model"]
    features = bundle["features"]
    classes = bundle["classes"]

    data = inputs.model_dump() if isinstance(inputs, RiskInput) else dict(inputs)
    row = {f: int(data.get(f, data.get("technical_readiness", 3))) for f in features}
    df_row = pd.DataFrame([row], columns=features)

    pred_class = str(model.predict(df_row)[0])
    probs = model.predict_proba(df_row)[0]
    prob_map = {str(cls): round(float(p) * 100, 1) for cls, p in zip(classes, probs)}

    return {
        "predicted_class": pred_class,
        "warning_level": pred_class,
        "confidence": prob_map.get(pred_class, 0.0),
        "probabilities": prob_map,
        "model_name": "RandomForestClassifier (150 trees)",
    }
