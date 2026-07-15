# Ask Your Hospital

Ask plain-English questions about 100k+ diabetic patient encounters and get SQL-backed answers, charts, and a readmission risk predictor — all in one Streamlit app.

## Architecture

```mermaid
flowchart LR
    CSV[diabetic_data.csv] -->|load_data.py| DB[(hospital.db<br/>SQLite: encounters)]

    DB -->|train_model.py| MODEL[readmission_model.joblib<br/>GradientBoostingClassifier]

    subgraph APP[app.py — Streamlit]
        CHAT[Ask Your Hospital tab]
        RISK[Risk Prediction tab]
    end

    DB --> APP
    MODEL --> RISK

    CHAT -->|question + schema.md| GEMINI[Gemini API<br/>text-to-SQL]
    GEMINI -->|validated SELECT-only query| DB
    DB -->|result table| CHAT
    CHAT -->|result preview| GEMINI
    GEMINI -->|2-sentence explanation| CHAT

    RISK -->|form inputs| MODEL
    MODEL -->|risk score| RISK
```

## Features

- **Natural-language chat** ("Ask Your Hospital" tab) — type a question, Gemini writes the SQL, the app runs it and explains the result in 2 plain-English sentences.
- **SQL safety validation** — every generated query must be a single read-only `SELECT`/`WITH` statement; multi-statement and mutating queries (`INSERT`, `DROP`, `PRAGMA`, `ATTACH`, ...) are rejected, and the DB connection itself is opened read-only as defense in depth.
- **Auto-charting** — a Plotly chart renders automatically whenever a query result has exactly 2 columns.
- **Resilient Gemini calls** — automatic retry (3 attempts, backoff) with a friendly "Gemini is busy, retrying..." message on `503` overload errors instead of a raw stack trace.
- **Risk Prediction tab** — a Gradient Boosting classifier estimates the probability that an encounter results in readmission, with a live accuracy/AUC readout, a feature-importance chart, and a gauge visual driven by an 8-field form.
- **12 analytical SQL queries** (`analysis_queries.sql`) covering readmission by age, admission type, diagnosis, length of stay, and more — written with CTEs and window functions.
- **Fully documented schema** (`schema.md`) — every column in the source dataset explained, including missing-value handling.

## Screenshots

*Add your own screenshots below — drop PNGs into a `screenshots/` folder and update the paths.*

### Ask Your Hospital
![Ask Your Hospital chat tab](screenshots/chat-tab.png)

### Risk Prediction
![Risk Prediction tab](screenshots/risk-tab.png)

## Setup

**1. Clone and enter the repo**

```bash
cd ask-your-hospital
```

**2. Create and activate a virtual environment**

```bash
python3 -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
```

**3. Install dependencies**

```bash
pip install -r requirements.txt
```

**4. Get a free Gemini API key**

Go to [aistudio.google.com](https://aistudio.google.com), sign in, and generate a free API key (no billing required for the free tier).

**5. Create your `.env` file**

```bash
echo "GEMINI_API_KEY=your_key_here" > .env
```

`.env` is already gitignored, so your key won't be committed.

**6. Build the database**

```bash
python load_data.py
```

Loads `diabetic_data.csv` into `hospital.db` as the `encounters` table (`?` placeholders converted to NULL). Prints the row count when done.

**7. Train the risk model**

```bash
python train_model.py
```

Trains the Gradient Boosting classifier, prints accuracy/AUC, and saves `readmission_model.joblib`.

**8. Run the app**

```bash
streamlit run app.py
```

Opens at `http://localhost:8501`.

## Key Insights

**To:** Hospital Operations Leadership
**From:** Data & Analytics
**Re:** What's driving readmissions in this patient population

We analyzed 101,766 inpatient encounters. Five findings stand out:

1. **Readmission is the norm, not the exception.** 46.1% of all encounters (46,902 of 101,766) result in a readmission at some point — this is a population-wide management problem, not an edge case.

2. **Risk climbs steadily with age, then plateaus.** Readmission rates rise from 18.0% for patients under 10 to a peak of 48.3% for patients aged 70–90, before dipping slightly for the 90+ group. Elderly patients (60+) should be the primary target for post-discharge follow-up programs.

3. **Longer stays predict more readmissions, not fewer.** Splitting encounters into length-of-stay quartiles shows readmission rising monotonically — from 42.3% for the shortest stays (1–2 days) to 49.5% for the longest (6–14 days). A longer admission is a signal of instability, not a resolved case.

4. **Medication burden matters, but only up to a point.** Readmission rate climbs from 33.2% (1–5 medications) to a peak of 50.1% (21–30 medications) — then drops to 43.8% for patients on 31+ medications. This non-monotonic pattern suggests the heaviest-regimen patients may be a distinct, more closely managed subgroup, and deserves a follow-up study rather than a blanket "more meds = more risk" rule.

5. **A patient's own history outpredicts everything else.** In our risk model, prior inpatient visit count alone accounts for 61% of total predictive power — more than age, admission type, medication count, and length of stay combined. Past utilization is the single strongest early-warning signal available at discharge time.

## Model Improvement Story

The first version of the risk model used 4 features available on a simple intake form — age group, admission type, medication count, and length of stay — and scored **0.561 accuracy / 0.577 AUC**, barely better than a coin flip.

Adding 4 features describing each patient's utilization history over the prior year — `number_inpatient`, `number_emergency`, `number_outpatient`, and `number_diagnoses` — lifted performance to **0.627 accuracy / 0.662 AUC**.

| | Features | Accuracy | AUC |
|---|---|---|---|
| v1 | age, admission type, medications, length of stay | 0.561 | 0.577 |
| v2 | v1 + inpatient/emergency/outpatient visits, diagnosis count | **0.627** | **0.662** |

Prior utilization mattered because it captures each patient's underlying chronic-disease burden and clinical instability directly, rather than approximating it through administrative codes — a patient with 5 inpatient visits last year is a fundamentally different risk profile than a first-time admission, even if their age and current medication count look identical.

## Repository Structure

| File | Purpose |
|---|---|
| `diabetic_data.csv` | Source dataset (UCI Diabetes 130-US hospitals, 1999–2008) |
| `load_data.py` | Loads the CSV into `hospital.db` as the `encounters` table |
| `schema.md` | Column-by-column documentation of `encounters` |
| `analysis_queries.sql` | 12 commented exploratory SQL queries |
| `model_utils.py` | Shared feature encoding/constants for training and inference |
| `train_model.py` | Trains and saves the readmission risk model |
| `app.py` | Streamlit app (chat + risk prediction tabs) |
| `test_flash_models.py` | Sanity-checks which Gemini flash models respond for this API key |
| `requirements.txt` | Python dependencies |
