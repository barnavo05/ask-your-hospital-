# `encounters` table schema

Source: `diabetic_data.csv` (UCI "Diabetes 130-US hospitals for years 1999-2008" dataset),
loaded into `hospital.db` (SQLite) by `load_data.py`.

**Missing values:** the raw CSV uses the literal string `?` as a placeholder for missing
data. `load_data.py` reads the CSV with `na_values=["?"]`, which converts those
placeholders to real NULLs in SQLite. Pandas' default NA handling also normalizes the
literal string `None` (used by `max_glu_serum` / `A1Cresult` to mean "test not
performed") to NULL, which is semantically the same thing. No other columns are
affected by this. 101,766 data rows are loaded (one header row).

One row = one inpatient encounter. A single patient (`patient_nbr`) may appear in
multiple rows/encounters.

| Column | Type | Description |
|---|---|---|
| `encounter_id` | integer | Unique identifier of the encounter. Primary key. |
| `patient_nbr` | integer | Unique identifier of the patient. A patient can have multiple encounters. |
| `race` | text | Patient race: `Caucasian`, `AfricanAmerican`, `Asian`, `Hispanic`, `Other`. ~2.2% missing. |
| `gender` | text | `Male`, `Female`, or `Unknown/Invalid`. |
| `age` | text | Age bracket in 10-year bins, e.g. `[0-10)`, `[10-20)`, ... `[90-100)`. |
| `weight` | text | Patient weight in pounds, as a bracketed range (e.g. `[75-100)`). ~96.9% missing — largely unusable as a predictor. |
| `admission_type_id` | integer | Coded admission type (e.g. emergency, urgent, elective, newborn, not available). No mapping file was supplied with this dataset, so raw codes are kept as-is. |
| `discharge_disposition_id` | integer | Coded discharge disposition (e.g. discharged to home, expired, transferred). Raw code, no mapping file supplied. |
| `admission_source_id` | integer | Coded admission source (e.g. physician referral, emergency room, transfer). Raw code, no mapping file supplied. |
| `time_in_hospital` | integer | Length of stay, in days, from admission to discharge. |
| `payer_code` | text | Coded payer/insurer (e.g. `MC` = Medicare, `BC` = Blue Cross). ~39.6% missing. |
| `medical_specialty` | text | Specialty of the admitting physician (e.g. `Cardiology`, `InternalMedicine`, `Family/GeneralPractice`). ~49.1% missing. |
| `num_lab_procedures` | integer | Number of lab tests performed during the encounter. |
| `num_procedures` | integer | Number of non-lab procedures performed during the encounter. |
| `num_medications` | integer | Number of distinct generic medications administered during the encounter. |
| `number_outpatient` | integer | Number of outpatient visits by the patient in the year preceding this encounter. |
| `number_emergency` | integer | Number of emergency visits by the patient in the year preceding this encounter. |
| `number_inpatient` | integer | Number of inpatient visits by the patient in the year preceding this encounter. |
| `diag_1` | text | Primary diagnosis, ICD-9 code (first 3 digits). <0.1% missing. |
| `diag_2` | text | Secondary diagnosis, ICD-9 code. ~0.4% missing. |
| `diag_3` | text | Additional secondary diagnosis, ICD-9 code. ~1.4% missing. |
| `number_diagnoses` | integer | Number of diagnoses recorded for the encounter. |
| `max_glu_serum` | text | Glucose serum test result range: `>200`, `>300`, `Norm`, or NULL if not tested (~94.7% NULL). |
| `A1Cresult` | text | A1C test result range: `>7`, `>8`, `Norm`, or NULL if not tested (~83.3% NULL). |
| `metformin` | text | Dosage change for metformin: `No`, `Steady`, `Up`, `Down`. |
| `repaglinide` | text | Dosage change for repaglinide: `No`, `Steady`, `Up`, `Down`. |
| `nateglinide` | text | Dosage change for nateglinide: `No`, `Steady`, `Up`, `Down`. |
| `chlorpropamide` | text | Dosage change for chlorpropamide: `No`, `Steady`, `Up`, `Down`. |
| `glimepiride` | text | Dosage change for glimepiride: `No`, `Steady`, `Up`, `Down`. |
| `acetohexamide` | text | Dosage change for acetohexamide: `No`, `Steady`, `Up`, `Down`. |
| `glipizide` | text | Dosage change for glipizide: `No`, `Steady`, `Up`, `Down`. |
| `glyburide` | text | Dosage change for glyburide: `No`, `Steady`, `Up`, `Down`. |
| `tolbutamide` | text | Dosage change for tolbutamide: `No`, `Steady`, `Up`, `Down`. |
| `pioglitazone` | text | Dosage change for pioglitazone: `No`, `Steady`, `Up`, `Down`. |
| `rosiglitazone` | text | Dosage change for rosiglitazone: `No`, `Steady`, `Up`, `Down`. |
| `acarbose` | text | Dosage change for acarbose: `No`, `Steady`, `Up`, `Down`. |
| `miglitol` | text | Dosage change for miglitol: `No`, `Steady`, `Up`, `Down`. |
| `troglitazone` | text | Dosage change for troglitazone: `No`, `Steady`, `Up`, `Down`. |
| `tolazamide` | text | Dosage change for tolazamide: `No`, `Steady`, `Up`, `Down`. |
| `examide` | text | Dosage change for examide: `No`, `Steady`, `Up`, `Down` (in practice always `No` in this dataset). |
| `citoglipton` | text | Dosage change for citoglipton: `No`, `Steady`, `Up`, `Down` (in practice always `No` in this dataset). |
| `insulin` | text | Dosage change for insulin: `No`, `Steady`, `Up`, `Down`. |
| `glyburide-metformin` | text | Dosage change for the glyburide-metformin combination drug: `No`, `Steady`, `Up`, `Down`. |
| `glipizide-metformin` | text | Dosage change for the glipizide-metformin combination drug: `No`, `Steady`, `Up`, `Down`. |
| `glimepiride-pioglitazone` | text | Dosage change for the glimepiride-pioglitazone combination drug: `No`, `Steady`, `Up`, `Down`. |
| `metformin-rosiglitazone` | text | Dosage change for the metformin-rosiglitazone combination drug: `No`, `Steady`, `Up`, `Down`. |
| `metformin-pioglitazone` | text | Dosage change for the metformin-pioglitazone combination drug: `No`, `Steady`, `Up`, `Down`. |
| `change` | text | Whether any diabetic medication dosage/name changed during the encounter: `Ch` (changed) or `No`. |
| `diabetesMed` | text | Whether any diabetic medication was prescribed during the encounter: `Yes` or `No`. |
| `readmitted` | text | Readmission outcome: `NO` (no readmission recorded), `<30` (readmitted within 30 days), `>30` (readmitted after 30 days). Common prediction target. |
