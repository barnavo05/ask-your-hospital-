-- analysis_queries.sql
-- Exploratory analysis queries against hospital.db (table: encounters)
-- readmitted values: 'NO', '<30', '>30'
-- Run with: sqlite3 hospital.db < analysis_queries.sql
-- or copy individual queries into a sqlite3 session / Python.


-- =====================================================================
-- 1. Readmission rate by age group
--    Overall rate of any readmission (<30 or >30) per age bracket,
--    plus the <30 (early readmission) rate specifically.
-- =====================================================================
WITH age_stats AS (
    SELECT
        age,
        COUNT(*) AS n_encounters,
        SUM(CASE WHEN readmitted != 'NO' THEN 1 ELSE 0 END) AS n_readmitted,
        SUM(CASE WHEN readmitted = '<30' THEN 1 ELSE 0 END) AS n_readmitted_early
    FROM encounters
    GROUP BY age
)
SELECT
    age,
    n_encounters,
    n_readmitted,
    ROUND(100.0 * n_readmitted / n_encounters, 2) AS readmission_rate_pct,
    ROUND(100.0 * n_readmitted_early / n_encounters, 2) AS early_readmission_rate_pct
FROM age_stats
ORDER BY age;


-- =====================================================================
-- 2. Readmission rate by admission type, ranked from highest to lowest
--    Uses RANK() as a window function over the aggregated CTE.
-- =====================================================================
WITH admission_stats AS (
    SELECT
        admission_type_id,
        COUNT(*) AS n_encounters,
        ROUND(100.0 * SUM(CASE WHEN readmitted != 'NO' THEN 1 ELSE 0 END) / COUNT(*), 2) AS readmission_rate_pct
    FROM encounters
    GROUP BY admission_type_id
)
SELECT
    admission_type_id,
    n_encounters,
    readmission_rate_pct,
    RANK() OVER (ORDER BY readmission_rate_pct DESC) AS readmission_rank
FROM admission_stats
ORDER BY readmission_rank;


-- =====================================================================
-- 3. Average time in hospital by primary diagnosis (diag_1)
--    Restricted to the 15 most frequent diagnosis codes so the result
--    isn't dominated by one-off codes.
-- =====================================================================
WITH diag_counts AS (
    SELECT diag_1, COUNT(*) AS n_encounters
    FROM encounters
    WHERE diag_1 IS NOT NULL
    GROUP BY diag_1
    ORDER BY n_encounters DESC
    LIMIT 15
)
SELECT
    e.diag_1,
    dc.n_encounters,
    ROUND(AVG(e.time_in_hospital), 2) AS avg_days_in_hospital
FROM encounters e
JOIN diag_counts dc ON dc.diag_1 = e.diag_1
GROUP BY e.diag_1, dc.n_encounters
ORDER BY avg_days_in_hospital DESC;


-- =====================================================================
-- 4. Medication count vs readmission
--    Buckets num_medications into ranges and reports the readmission
--    rate within each bucket.
-- =====================================================================
WITH med_buckets AS (
    SELECT
        CASE
            WHEN num_medications <= 5  THEN '01-05'
            WHEN num_medications <= 10 THEN '06-10'
            WHEN num_medications <= 15 THEN '11-15'
            WHEN num_medications <= 20 THEN '16-20'
            WHEN num_medications <= 30 THEN '21-30'
            ELSE '31+'
        END AS med_bucket,
        readmitted
    FROM encounters
)
SELECT
    med_bucket,
    COUNT(*) AS n_encounters,
    ROUND(100.0 * SUM(CASE WHEN readmitted != 'NO' THEN 1 ELSE 0 END) / COUNT(*), 2) AS readmission_rate_pct,
    ROUND(100.0 * SUM(CASE WHEN readmitted = '<30' THEN 1 ELSE 0 END) / COUNT(*), 2) AS early_readmission_rate_pct
FROM med_buckets
GROUP BY med_bucket
ORDER BY med_bucket;


-- =====================================================================
-- 5. Readmission rate by discharge disposition, top 10 by volume
-- =====================================================================
WITH disposition_stats AS (
    SELECT
        discharge_disposition_id,
        COUNT(*) AS n_encounters,
        SUM(CASE WHEN readmitted != 'NO' THEN 1 ELSE 0 END) AS n_readmitted
    FROM encounters
    GROUP BY discharge_disposition_id
)
SELECT
    discharge_disposition_id,
    n_encounters,
    ROUND(100.0 * n_readmitted / n_encounters, 2) AS readmission_rate_pct
FROM disposition_stats
ORDER BY n_encounters DESC
LIMIT 10;


-- =====================================================================
-- 6. Readmission rate by admission source, top 10 by volume
-- =====================================================================
WITH source_stats AS (
    SELECT
        admission_source_id,
        COUNT(*) AS n_encounters,
        SUM(CASE WHEN readmitted != 'NO' THEN 1 ELSE 0 END) AS n_readmitted
    FROM encounters
    GROUP BY admission_source_id
)
SELECT
    admission_source_id,
    n_encounters,
    ROUND(100.0 * n_readmitted / n_encounters, 2) AS readmission_rate_pct
FROM source_stats
ORDER BY n_encounters DESC
LIMIT 10;


-- =====================================================================
-- 7. Time in hospital by quartile (NTILE window function)
--    Splits all encounters into 4 equal-sized groups by time_in_hospital
--    and shows the readmission rate per quartile.
-- =====================================================================
WITH quartiles AS (
    SELECT
        time_in_hospital,
        readmitted,
        NTILE(4) OVER (ORDER BY time_in_hospital) AS los_quartile
    FROM encounters
)
SELECT
    los_quartile,
    COUNT(*) AS n_encounters,
    MIN(time_in_hospital) AS min_days,
    MAX(time_in_hospital) AS max_days,
    ROUND(100.0 * SUM(CASE WHEN readmitted != 'NO' THEN 1 ELSE 0 END) / COUNT(*), 2) AS readmission_rate_pct
FROM quartiles
GROUP BY los_quartile
ORDER BY los_quartile;


-- =====================================================================
-- 8. Readmission rate by race and gender, with each group's share of
--    total readmissions (window function SUM() OVER () as denominator)
-- =====================================================================
WITH group_stats AS (
    SELECT
        race,
        gender,
        COUNT(*) AS n_encounters,
        SUM(CASE WHEN readmitted != 'NO' THEN 1 ELSE 0 END) AS n_readmitted
    FROM encounters
    WHERE race IS NOT NULL
    GROUP BY race, gender
)
SELECT
    race,
    gender,
    n_encounters,
    n_readmitted,
    ROUND(100.0 * n_readmitted / n_encounters, 2) AS readmission_rate_pct,
    ROUND(100.0 * n_readmitted / SUM(n_readmitted) OVER (), 2) AS pct_of_all_readmissions
FROM group_stats
ORDER BY readmission_rate_pct DESC;


-- =====================================================================
-- 9. Readmission rate by number_diagnoses, with a running (cumulative)
--    average readmission rate as number_diagnoses increases.
-- =====================================================================
WITH diag_count_stats AS (
    SELECT
        number_diagnoses,
        COUNT(*) AS n_encounters,
        ROUND(100.0 * SUM(CASE WHEN readmitted != 'NO' THEN 1 ELSE 0 END) / COUNT(*), 2) AS readmission_rate_pct
    FROM encounters
    GROUP BY number_diagnoses
)
SELECT
    number_diagnoses,
    n_encounters,
    readmission_rate_pct,
    ROUND(AVG(readmission_rate_pct) OVER (ORDER BY number_diagnoses
                                           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW), 2) AS running_avg_readmission_rate_pct
FROM diag_count_stats
ORDER BY number_diagnoses;


-- =====================================================================
-- 10. Top 10 medical specialties by encounter volume, ranked by their
--     readmission rate, with the change vs. the next-highest specialty
--     shown using LAG().
-- =====================================================================
WITH specialty_stats AS (
    SELECT
        medical_specialty,
        COUNT(*) AS n_encounters,
        ROUND(100.0 * SUM(CASE WHEN readmitted != 'NO' THEN 1 ELSE 0 END) / COUNT(*), 2) AS readmission_rate_pct
    FROM encounters
    WHERE medical_specialty IS NOT NULL
    GROUP BY medical_specialty
    HAVING COUNT(*) >= 500
)
SELECT
    medical_specialty,
    n_encounters,
    readmission_rate_pct,
    readmission_rate_pct - LAG(readmission_rate_pct) OVER (ORDER BY readmission_rate_pct DESC) AS pct_pt_diff_vs_next_highest
FROM specialty_stats
ORDER BY readmission_rate_pct DESC
LIMIT 10;


-- =====================================================================
-- 11. Diabetes medication change ('change' column) vs readmission rate,
--     broken out by whether a diabetes medication was prescribed at all.
-- =====================================================================
WITH med_change_stats AS (
    SELECT
        diabetesMed,
        change,
        COUNT(*) AS n_encounters,
        SUM(CASE WHEN readmitted != 'NO' THEN 1 ELSE 0 END) AS n_readmitted
    FROM encounters
    GROUP BY diabetesMed, change
)
SELECT
    diabetesMed,
    change,
    n_encounters,
    ROUND(100.0 * n_readmitted / n_encounters, 2) AS readmission_rate_pct
FROM med_change_stats
ORDER BY diabetesMed, change;


-- =====================================================================
-- 12. Per-patient encounter history: for patients with multiple
--     encounters, number each patient's encounters in chronological
--     order (by encounter_id) and flag whether the previous encounter
--     ended in a <30-day readmission, using LAG().
-- =====================================================================
WITH patient_encounters AS (
    SELECT
        patient_nbr,
        encounter_id,
        time_in_hospital,
        readmitted,
        ROW_NUMBER() OVER (PARTITION BY patient_nbr ORDER BY encounter_id) AS encounter_seq,
        LAG(readmitted) OVER (PARTITION BY patient_nbr ORDER BY encounter_id) AS prev_readmitted
    FROM encounters
),
repeat_patients AS (
    SELECT patient_nbr
    FROM patient_encounters
    GROUP BY patient_nbr
    HAVING COUNT(*) > 1
)
SELECT
    pe.patient_nbr,
    pe.encounter_seq,
    pe.encounter_id,
    pe.time_in_hospital,
    pe.prev_readmitted,
    pe.readmitted AS this_readmitted
FROM patient_encounters pe
JOIN repeat_patients rp ON rp.patient_nbr = pe.patient_nbr
ORDER BY pe.patient_nbr, pe.encounter_seq
LIMIT 20;
