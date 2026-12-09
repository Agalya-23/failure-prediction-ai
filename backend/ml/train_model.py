# Random Forest Classifier for Startup Failure Prediction
from pathlib import Path
import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split

FEATURES = [
    "budget_adequacy",
    "market_validation",
    "technical_readiness",
    "team_experience",
    "resource_availability",
    "competition_intensity",
    "regulatory_complexity",
]

TARGET = "risk_level"

ml_dir = Path(__file__).resolve().parent
df = pd.read_csv(ml_dir / "dataset.csv")

X = df[FEATURES]
y = df[TARGET]

X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, random_state=42, stratify=y
)

model = RandomForestClassifier(
    n_estimators=150,
    random_state=42,
    max_depth=10,
    class_weight="balanced",
)

model.fit(X_train, y_train)
predictions = model.predict(X_test)
accuracy = accuracy_score(y_test, predictions)

print("Model training completed. Accuracy: {:.2f}".format(accuracy))
print("\nClassification Report:")
print(classification_report(y_test, predictions, zero_division=0))
print("\nConfusion Matrix:")
print(confusion_matrix(y_test, predictions, labels=["Low", "Moderate", "High", "Critical"]))

model_path = ml_dir / "failure_model.pkl"
joblib.dump(
    {
        "model": model,
        "features": FEATURES,
        "classes": list(model.classes_),
    },
    model_path,
)

print(f"\nModel saved to {model_path}")
