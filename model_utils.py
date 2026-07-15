"""Shared constants/helpers for the readmission risk model, used by both
train_model.py (training) and app.py (inference) so encoding never drifts
between the two."""

AGE_ORDER = [
    "[0-10)", "[10-20)", "[20-30)", "[30-40)", "[40-50)",
    "[50-60)", "[60-70)", "[70-80)", "[80-90)", "[90-100)",
]

ADMISSION_TYPE_IDS = [1, 2, 3, 4, 5, 6, 7, 8]

FEATURE_COLUMNS = [
    "age_ordinal",
    "admission_type_id",
    "num_medications",
    "time_in_hospital",
    "number_inpatient",
    "number_emergency",
    "number_outpatient",
    "number_diagnoses",
]

MODEL_PATH_NAME = "readmission_model.joblib"


def encode_age(age: str) -> int:
    return AGE_ORDER.index(age)
