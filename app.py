"""Ask Your Hospital - natural language chat over the encounters SQLite table."""
import os
import re
import sqlite3
import time
from pathlib import Path

import joblib
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from dotenv import load_dotenv
from google import genai
from google.genai.errors import APIError

from model_utils import ADMISSION_TYPE_IDS, AGE_ORDER, MODEL_PATH_NAME, encode_age

BASE_DIR = Path(__file__).parent
DB_PATH = BASE_DIR / "hospital.db"
SCHEMA_PATH = BASE_DIR / "schema.md"
RISK_MODEL_PATH = BASE_DIR / MODEL_PATH_NAME

# Stable, non-preview flash model. Preview models (e.g. gemini-3-flash-preview)
# can 404 when rotated out or 503 under high demand; "-latest" aliases point at
# whatever the current stable flash release is. gemini-flash-lite-latest was
# chosen over gemini-flash-latest after test_flash_models.py showed the
# latter hitting 503s while the lite variant responded reliably.
MODEL_NAME = "gemini-flash-lite-latest"

MAX_RETRIES = 3
RETRY_WAIT_SECONDS = 4

load_dotenv(BASE_DIR / ".env")
API_KEY = os.getenv("GEMINI_API_KEY", "")

# Statement keywords that are never allowed in a generated query, even if it
# technically starts with SELECT/WITH (e.g. a SELECT that smuggles a second
# statement after a semicolon).
FORBIDDEN_KEYWORDS = [
    "INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE", "REPLACE",
    "ATTACH", "DETACH", "PRAGMA", "VACUUM", "REINDEX", "TRIGGER",
]


@st.cache_data
def load_schema() -> str:
    return SCHEMA_PATH.read_text()


@st.cache_resource
def get_client() -> genai.Client:
    return genai.Client(api_key=API_KEY)


@st.cache_resource
def load_risk_model() -> dict:
    return joblib.load(RISK_MODEL_PATH)


def clean_sql(raw: str) -> str:
    """Strip markdown code fences and surrounding whitespace from a model response."""
    text = raw.strip()
    text = re.sub(r"^```(?:sql)?\s*", "", text, flags=re.IGNORECASE)
    text = re.sub(r"\s*```$", "", text)
    return text.strip().rstrip(";").strip()


def validate_select_only(sql: str) -> tuple[bool, str]:
    """Return (is_valid, error_message). Only a single read-only SELECT is allowed."""
    if not sql:
        return False, "The model returned an empty query."

    # Reject multiple statements smuggled in via a semicolon.
    if ";" in sql:
        return False, "Multiple SQL statements are not allowed."

    stripped_upper = sql.strip().upper()
    if not (stripped_upper.startswith("SELECT") or stripped_upper.startswith("WITH")):
        return False, "Only SELECT queries are allowed (query must start with SELECT or WITH)."

    for keyword in FORBIDDEN_KEYWORDS:
        if re.search(rf"\b{keyword}\b", sql, flags=re.IGNORECASE):
            return False, f"Query contains a disallowed keyword: {keyword}."

    return True, ""


def call_with_retry(fn, status_placeholder=None, action_desc: str = "Contacting Gemini"):
    """Call fn(), retrying on 503 (model overloaded) up to MAX_RETRIES times.

    Any other APIError, or a 503 on the final attempt, is re-raised for the
    caller to handle.
    """
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            return fn()
        except APIError as exc:
            is_overloaded = exc.code == 503
            if not is_overloaded or attempt == MAX_RETRIES:
                raise
            if status_placeholder is not None:
                status_placeholder.info(
                    f"Gemini is experiencing high demand (503). Retrying "
                    f"{action_desc.lower()}... (attempt {attempt}/{MAX_RETRIES})"
                )
            time.sleep(RETRY_WAIT_SECONDS)


def run_query(sql: str) -> pd.DataFrame:
    # mode=ro opens the file read-only at the OS/SQLite level as defense in depth
    # on top of the text-based validation above.
    uri = f"file:{DB_PATH}?mode=ro"
    conn = sqlite3.connect(uri, uri=True)
    try:
        return pd.read_sql_query(sql, conn)
    finally:
        conn.close()


def generate_sql(client: genai.Client, question: str, schema: str, status_placeholder=None) -> str:
    prompt = f"""You are a SQLite expert. Given the database schema below, write a single
SQLite SELECT query that answers the user's question.

Rules:
- Output ONLY the raw SQL query. No markdown code fences, no explanation, no commentary.
- The query MUST be a single read-only SELECT statement (CTEs with WITH are fine).
- Only query the `encounters` table described below.
- Do not include a trailing semicolon.

Schema:
{schema}

Question: {question}

SQL query:"""
    response = call_with_retry(
        lambda: client.models.generate_content(model=MODEL_NAME, contents=prompt),
        status_placeholder,
        action_desc="SQL generation",
    )
    return clean_sql(response.text)


def explain_result(client: genai.Client, question: str, df: pd.DataFrame, status_placeholder=None) -> str:
    preview = df.head(20).to_csv(index=False)
    prompt = f"""A user asked this question about a hospital encounters dataset:
"{question}"

The query returned this result (CSV, possibly truncated to 20 rows):
{preview}

In exactly 2 plain-English sentences, explain what this result shows. Do not
mention SQL, CSV, or the query itself - just describe the finding in
accessible, non-technical language."""
    response = call_with_retry(
        lambda: client.models.generate_content(model=MODEL_NAME, contents=prompt),
        status_placeholder,
        action_desc="result explanation",
    )
    return response.text.strip()


def render_chart(df: pd.DataFrame) -> None:
    if df.shape[1] != 2:
        return
    x_col, y_col = df.columns[0], df.columns[1]
    if not pd.api.types.is_numeric_dtype(df[y_col]):
        return
    try:
        if pd.api.types.is_numeric_dtype(df[x_col]) and df.shape[0] > 1:
            fig = px.line(df, x=x_col, y=y_col, markers=True)
        else:
            fig = px.bar(df, x=x_col, y=y_col)
        st.plotly_chart(fig, use_container_width=True)
    except Exception as exc:  # noqa: BLE001 - chart rendering is best-effort
        st.caption(f"(Couldn't render chart: {exc})")


def handle_question(client: genai.Client, schema: str, question: str, status_placeholder=None) -> dict:
    result: dict = {"question": question}

    try:
        sql = generate_sql(client, question, schema, status_placeholder)
    except APIError as exc:
        if exc.code == 503:
            result["error"] = "Gemini is still overloaded (503) after several retries. Please try again shortly."
        else:
            result["error"] = f"Gemini API error while generating SQL: {exc}"
        return result
    except Exception as exc:  # noqa: BLE001
        result["error"] = f"Unexpected error while generating SQL: {exc}"
        return result
    finally:
        if status_placeholder is not None:
            status_placeholder.empty()

    result["sql"] = sql

    is_valid, validation_error = validate_select_only(sql)
    if not is_valid:
        result["error"] = f"Rejected generated query: {validation_error}"
        return result

    try:
        df = run_query(sql)
    except sqlite3.Error as exc:
        result["error"] = f"SQL execution failed: {exc}"
        return result
    except Exception as exc:  # noqa: BLE001
        result["error"] = f"Unexpected error while running the query: {exc}"
        return result

    if df.empty:
        result["empty"] = True
        return result

    result["df"] = df

    try:
        result["explanation"] = explain_result(client, question, df, status_placeholder)
    except APIError as exc:
        if exc.code == 503:
            result["explanation_error"] = (
                "Gemini is still overloaded (503) after several retries, so no explanation "
                "is available, but the results below are accurate."
            )
        else:
            result["explanation_error"] = f"Gemini API error while explaining the result: {exc}"
    except Exception as exc:  # noqa: BLE001
        result["explanation_error"] = f"Unexpected error while explaining the result: {exc}"
    finally:
        if status_placeholder is not None:
            status_placeholder.empty()

    return result


def render_result(result: dict) -> None:
    if "error" in result:
        st.error(result["error"])
        if "sql" in result:
            with st.expander("Generated SQL"):
                st.code(result["sql"], language="sql")
        return

    if result.get("explanation"):
        st.markdown(f"**{result['explanation']}**")
    elif result.get("explanation_error"):
        st.warning(result["explanation_error"])

    if result.get("empty"):
        st.info("The query ran successfully but returned no rows.")
        with st.expander("Generated SQL"):
            st.code(result["sql"], language="sql")
        return

    df = result["df"]
    st.dataframe(df, use_container_width=True)
    render_chart(df)
    with st.expander("Generated SQL"):
        st.code(result["sql"], language="sql")


def render_risk_gauge(risk_pct: float) -> None:
    fig = go.Figure(
        go.Indicator(
            mode="gauge+number",
            value=risk_pct,
            number={"suffix": "%"},
            title={"text": "Readmission Risk"},
            gauge={
                "axis": {"range": [0, 100]},
                "bar": {"color": "#1f77b4"},
                "steps": [
                    {"range": [0, 33], "color": "#d4edda"},
                    {"range": [33, 66], "color": "#fff3cd"},
                    {"range": [66, 100], "color": "#f8d7da"},
                ],
            },
        )
    )
    fig.update_layout(height=300, margin=dict(l=20, r=20, t=50, b=20))
    st.plotly_chart(fig, use_container_width=True)


def render_risk_tab() -> None:
    st.title("Risk Prediction")
    st.caption(
        "A gradient boosting classifier trained on the encounters table estimates "
        "the probability that an encounter results in any readmission."
    )

    if not RISK_MODEL_PATH.exists():
        st.error(f"{RISK_MODEL_PATH.name} not found. Run train_model.py first.")
        return

    try:
        bundle = load_risk_model()
    except Exception as exc:  # noqa: BLE001
        st.error(f"Failed to load the risk model: {exc}")
        return

    model = bundle["model"]
    feature_columns = bundle["feature_columns"]

    col1, col2 = st.columns(2)
    col1.metric("Accuracy", f"{bundle['accuracy']:.1%}")
    col2.metric("AUC", f"{bundle['auc']:.3f}")

    st.subheader("Feature importance")
    importances = bundle["feature_importances"]
    importance_df = pd.DataFrame(
        {"feature": list(importances.keys()), "importance": list(importances.values())}
    ).sort_values("importance", ascending=True)
    fig = px.bar(importance_df, x="importance", y="feature", orientation="h")
    st.plotly_chart(fig, use_container_width=True)

    st.subheader("Predict risk for an encounter")
    with st.form("risk_form"):
        c1, c2 = st.columns(2)
        age = c1.selectbox("Age group", AGE_ORDER, index=6)
        admission_type_id = c2.selectbox("Admission type ID", ADMISSION_TYPE_IDS)
        num_medications = c1.number_input("Number of medications", min_value=1, max_value=81, value=16)
        time_in_hospital = c2.number_input("Time in hospital (days)", min_value=1, max_value=14, value=4)
        number_inpatient = c1.number_input("Inpatient visits (past year)", min_value=0, max_value=21, value=0)
        number_emergency = c2.number_input("Emergency visits (past year)", min_value=0, max_value=76, value=0)
        number_outpatient = c1.number_input("Outpatient visits (past year)", min_value=0, max_value=42, value=0)
        number_diagnoses = c2.number_input("Number of diagnoses", min_value=1, max_value=16, value=7)
        submitted = st.form_submit_button("Predict risk")

    if submitted:
        row = pd.DataFrame(
            [
                {
                    "age_ordinal": encode_age(age),
                    "admission_type_id": admission_type_id,
                    "num_medications": num_medications,
                    "time_in_hospital": time_in_hospital,
                    "number_inpatient": number_inpatient,
                    "number_emergency": number_emergency,
                    "number_outpatient": number_outpatient,
                    "number_diagnoses": number_diagnoses,
                }
            ]
        )[feature_columns]

        try:
            risk_prob = model.predict_proba(row)[0, 1]
        except Exception as exc:  # noqa: BLE001
            st.error(f"Prediction failed: {exc}")
            return

        render_risk_gauge(risk_prob * 100)
        st.caption(
            f"Estimated probability of any readmission: {risk_prob:.1%}, based only on "
            "the 8 inputs above."
        )


def main() -> None:
    st.set_page_config(page_title="Ask Your Hospital", page_icon="🏥", layout="wide")

    if "history" not in st.session_state:
        st.session_state.history = []

    chat_tab, risk_tab = st.tabs(["Ask Your Hospital", "Risk Prediction"])

    with chat_tab:
        st.title("Ask Your Hospital")
        st.caption(
            "Ask a question in plain English about the diabetic patient encounters "
            "dataset. Gemini translates it into a read-only SQL query."
        )

        if not API_KEY or API_KEY == "placeholder":
            st.warning(
                "GEMINI_API_KEY is not set (or is still the placeholder value) in .env. "
                "Set a real key before asking a question."
            )

        if not DB_PATH.exists():
            st.error(f"{DB_PATH.name} not found. Run load_data.py first.")
            return

        schema = load_schema()

        for turn in st.session_state.history:
            with st.chat_message("user"):
                st.write(turn["question"])
            with st.chat_message("assistant"):
                render_result(turn)

        question = st.chat_input("e.g. What is the readmission rate by age group?")
        if question:
            with st.chat_message("user"):
                st.write(question)

            with st.chat_message("assistant"):
                if not API_KEY or API_KEY == "placeholder":
                    st.error("Cannot reach Gemini: GEMINI_API_KEY is not configured in .env.")
                    st.session_state.history.append(
                        {"question": question, "error": "GEMINI_API_KEY is not configured."}
                    )
                else:
                    status_placeholder = st.empty()
                    with st.spinner("Thinking..."):
                        try:
                            client = get_client()
                            result = handle_question(client, schema, question, status_placeholder)
                        except Exception as exc:  # noqa: BLE001
                            result = {"question": question, "error": f"Unexpected error: {exc}"}
                        finally:
                            status_placeholder.empty()
                    render_result(result)
                    st.session_state.history.append(result)

    with risk_tab:
        render_risk_tab()


if __name__ == "__main__":
    main()
