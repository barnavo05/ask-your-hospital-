"""Train a gradient boosting classifier that predicts whether an encounter
results in any readmission (readmitted != 'NO'), using the same 4 features
exposed by the Risk Prediction form in app.py, and save it with joblib."""
import sqlite3
from pathlib import Path

import joblib
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier
from sklearn.metrics import accuracy_score, roc_auc_score
from sklearn.model_selection import train_test_split

from model_utils import FEATURE_COLUMNS, MODEL_PATH_NAME, encode_age

BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "hospital.db"
MODEL_PATH = BASE_DIR / MODEL_PATH_NAME


def load_training_data() -> pd.DataFrame:
    uri = f"file:{DB_PATH}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    try:
        df = pd.read_sql_query(
            "SELECT age, admission_type_id, num_medications, time_in_hospital, "
            "number_inpatient, number_emergency, number_outpatient, number_diagnoses, "
            "readmitted FROM encounters",
            conn,
        )
    finally:
        conn.close()
    return df


def main() -> None:
    df = load_training_data()

    df["age_ordinal"] = df["age"].map(encode_age)
    df["target"] = (df["readmitted"] != "NO").astype(int)

    X = df[FEATURE_COLUMNS]
    y = df["target"]

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )

    model = GradientBoostingClassifier(random_state=42)
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)
    y_proba = model.predict_proba(X_test)[:, 1]

    accuracy = accuracy_score(y_test, y_pred)
    auc = roc_auc_score(y_test, y_proba)

    print(f"Accuracy: {accuracy:.4f}")
    print(f"AUC: {auc:.4f}")

    feature_importances = dict(zip(FEATURE_COLUMNS, model.feature_importances_))

    joblib.dump(
        {
            "model": model,
            "feature_columns": FEATURE_COLUMNS,
            "accuracy": accuracy,
            "auc": auc,
            "feature_importances": feature_importances,
            "n_train_rows": len(X_train),
            "n_test_rows": len(X_test),
        },
        MODEL_PATH,
    )
    print(f"Saved model bundle to {MODEL_PATH.name}")


if __name__ == "__main__":
    main()
