# Pulls echo and admission data from PhysioNet and formats into analysis cohort with relevant measurements and clinical information

import numpy as np
import pandas as pd
import physionet

# Using MIMIC-IV-Echo module; requires credentialed access on PhysioNet
ECHO_PROJECT = "mimic-iv-echo"
ECHO_VERSION = "1.0.1"
ECHO_FILE = "structured-measurement.csv.gz"

# Using MIMIC-IV "hosp" module; requires credentialed access on PhysioNet
HOSP_PROJECT = "mimiciv"
HOSP_VERSION = "3.1"

# Measurement codes from measurement_codes.csv in the format: {name: [measurement] # measurement_description; unit}
CODES = {
    "av_peak_velocity": ["av_pk_vel"], # Aortic Valve - Peak Velocity; m/s
    "av_mean_gradient": ["av_mean_grad"], # Aortic Valve - Mean Pressure Gradient; mm Hg
    "av_area": ["av_area_continuity"], # Aortic Valve - Valve Area - via Continuity Equation; cm2
    "av_vti": ["av_vti"], # Aortic Valve - Velocity Time Integral; cm
    "lvot_diameter": ["lvot_diam"], # Left Ventricle - LVOT Diameter; cm
    "lvot_vti": ["lvot_vti"], # Left Ventricle - LVOT Velocity Time Integral; cm
    "lvef": ["lvef"], # Left Ventricular - Ejection Fraction; %
    "height": ["height_cm", "height_inches"], # Height; cm, in
    "weight": ["weight_kg", "weight_pounds"], # Weight; kg, lb
    "bsa": ["body_surface_area"], # Body Surface Area; m2
    "systolic_bp": ["resting_sbp"], # Systolic Blood Pressure; mm Hg
    "lvef_upper": ["lvef_upper"], # Left Ventricle - Ejection Fraction Upper Bound; %
    "lvef_backup": ["biplane_lvef", "lvef_3d"], # Left Ventricle - Ejection Fraction - Biplane / 3D; %
}

# for conversion of height and weight measurements
metric_conversion = {"height_inches": 2.54, "weight_pounds": 0.453592}

# additional categorical fields for filtering and validation
CATEGORICAL = ["aortic_stenosis", "av_leaflets", "avr_structure1"]

TEST_TYPE = "tte" # keeping transthoracic echo (TTE) only; excluding TEE and stress

# nonrheumatic AS, nonrheumatic AS w/ insufficiency, rheumatic AS, rheumatic AS w/ insufficiency, congenital stenosis of AV
AS_CODES = ("I350", "I352", "I060", "I062", "Q230") 

# heart failure, syncope and collapse, angina pectoris, dyspnea, precordial pain, other chest pain, chest pain unspecified
SYMPTOM_CODES = ("I50", "R55", "I20", "R060", "R072", "R0789", "R079")

# congenital insufficiency of AV, bicuspid AV
BICUSPID_CODES = ("Q231", "Q2381")

# Downloads data from PhysioNet
def download():
    echo = physionet.fetch(ECHO_PROJECT, ECHO_FILE, version=ECHO_VERSION)
    admissions = physionet.fetch(HOSP_PROJECT, "hosp/admissions.csv.gz", version=HOSP_VERSION)
    diagnoses = physionet.fetch(HOSP_PROJECT, "hosp/diagnoses_icd.csv.gz", version=HOSP_VERSION)
    return echo, admissions, diagnoses

# Builds list of TTE measurement codes and writes to measurement_codes.csv
def build_codes():
    cols = ["test_type", "measurement", "measurement_description", "unit"]
    chunks = pd.read_csv(ECHO, usecols=cols, chunksize=1_000_000)
    m = pd.concat(c[c["test_type"] == TEST_TYPE] for c in chunks)
    counts = m.value_counts(["measurement", "measurement_description", "unit"], dropna=False).reset_index()
    counts.to_csv("measurement_codes.csv", index=False)
    print(len(m), "TTE rows")
    print(len(counts), "distinct measurement codes")

# Loads measurement file, filters by exam type, cleans some values
def load_studies():
    code_to_name = {c: name for name, codes in CODES.items() for c in codes}
    cols = ["subject_id", "measurement_id", "measurement_datetime", "test_type", "measurement", "result"]
    chunks = pd.read_csv(ECHO, usecols=cols, chunksize=1_000_000, keep_default_na=False, na_values=[""])
    keep = set(code_to_name) | set(CATEGORICAL)
    rows = pd.concat(c[(c["test_type"] == TEST_TYPE) & c["measurement"].isin(keep)] for c in chunks)

    cats = rows[rows["measurement"].isin(CATEGORICAL)].dropna(subset=["result"])
    cat_wide = cats.pivot_table(index="measurement_id", columns="measurement", values="result", aggfunc="first")

    m = rows[rows["measurement"].isin(code_to_name)].copy()
    m["name"] = m["measurement"].map(code_to_name)
    m["value"] = pd.to_numeric(m["result"], errors="coerce")
    m = m.dropna(subset=["value"])
    m["value"] = m["value"]*m["measurement"].map(metric_conversion).fillna(1)

    wide = m.pivot_table(index="measurement_id", columns="name", values="value", aggfunc="max").reset_index()
    info = m[["measurement_id", "subject_id", "measurement_datetime"]].drop_duplicates("measurement_id")
    studies = info.merge(wide, on="measurement_id").merge(cat_wide.reset_index(), on="measurement_id", how="left")
    studies = studies.rename(columns={"measurement_id": "study_id", "measurement_datetime": "echo_time"})
    studies["echo_time"] = pd.to_datetime(studies["echo_time"])
    return studies

# Fixes abnormally formatted LVEF values for downstream use in C/D group staging
def fix_lvef(studies):
    ef = studies["lvef"].copy()
    four_digit = ef.between(1000, 9999) # e.g. 40-45% coded as 4045
    ef[four_digit] = (ef[four_digit]//100+ef[four_digit]%100)/2
    zero = (ef == 0) & studies["lvef_upper"].notna() # e.g. <20% gets coded as lvef = 0 with lvef_upper 20
    ef[zero] = studies.loc[zero, "lvef_upper"]
    ef = ef.where(ef > 0)
    studies["lvef"] = ef.fillna(studies["lvef_backup"])
    return studies

# Defines plausible value ranges for each measurement
RANGES = {
    "av_peak_velocity": (0.5, 7.0), "av_mean_gradient": (0, 150), "av_area": (0.2, 6.0), "av_vti": (5, 200),
    "lvot_diameter": (1.0, 3.5), "lvot_vti": (5, 50), "lvef": (5, 90), 
    "height": (120, 230), "weight": (30, 300), "bsa": (1.0, 3.2), "systolic_bp": (60, 260),
}

# Removes implausible measurement values and calculates additional values to fill in gaps:
# BSA - Mosteller (sqrt(height*weight/3600))
# AVA - continuity equation (lvot_area*lvot_vti/av_vti), where lvot_area = pi*(lvot_diameter/2)^2
# AVAi - (AVA/BSA)
# SVi - (lvot_area*lvot_vti/BSA)
def clean_and_calculate(studies):
    studies = studies.reindex(columns=list(dict.fromkeys(list(studies.columns) + list(RANGES))))
    for name, (low, high) in RANGES.items():
        bad = studies[name].notna() & ~studies[name].between(low, high)
        print(f"{name}: {bad.sum()} implausible values removed")
        studies.loc[bad, name] = None

    mosteller = np.sqrt(studies["height"]*studies["weight"] / 3600)
    studies["bsa"] = studies["bsa"].fillna(mosteller)

    lvot_area = np.pi*(studies["lvot_diameter"]/2)**2
    studies["av_area"] = studies["av_area"].fillna(lvot_area*studies["lvot_vti"]/studies["av_vti"])
    studies["av_area_index"] = studies["av_area"]/studies["bsa"]
    studies["stroke_volume_index"] = lvot_area*studies["lvot_vti"]/studies["bsa"]
    return studies

# Establishes flags for prosthetic, non-tricuspid, or sclerotic AVs based on echo free-text
def echo_flags(studies):
    leaflets = studies.get("av_leaflets", pd.Series(index=studies.index, dtype=str)).astype(str)
    avr = studies.get("avr_structure1", pd.Series(index=studies.index, dtype=object))
    prosthesis = r"bioprosth|prosthe|sapien|evolut|corevalve|lotus|mechanical|tilting|ball and cage|homograft|st\.? ?jude|tavr|tavi" # regex for prosthetic valve keywords
    congenital = r"bicusp|unicusp|quadricusp|^bileaflet,"
    studies["prosthetic_echo"] = leaflets.str.contains(prosthesis, case=False, na=False) | avr.notna()
    studies["bicuspid_echo"] = leaflets.str.contains(congenital, case=False, na=False)
    studies["sclerosis_echo"] = leaflets.str.contains("thickened", case=False, na=False) & ~studies["prosthetic_echo"]
    return studies

# Matches echo studies to admissions based on subject_id and hospitalization time
def link_admissions(studies):
    # pulling subject id, hospital admission id, admit time and discharge time
    adm = pd.read_csv(ADMISSIONS, usecols=["subject_id", "hadm_id", "admittime", "dischtime"], parse_dates=["admittime", "dischtime"]) 
    df = studies.merge(adm, on="subject_id")
    df = df[(df["echo_time"] >= df["admittime"]) & (df["echo_time"] <= df["dischtime"])] # filtering for echos completed during admission
    return df.drop_duplicates("study_id")

# Filters for admissions with ICD-10 codes and adds columns for diagnosis
def add_diagnoses(df):
    dx = pd.read_csv(DIAGNOSES, usecols=["hadm_id", "icd_code", "icd_version"], dtype={"icd_code": str})
    dx = dx[dx["hadm_id"].isin(df["hadm_id"]) & (dx["icd_version"] == 10)] # ICD-10 codes for cohort admissions only
    df = df[df["hadm_id"].isin(dx["hadm_id"])].copy()
    for col, codes in {"as_coded": AS_CODES, "symptomatic": SYMPTOM_CODES, "bicuspid": BICUSPID_CODES}.items():
        df[col] = df["hadm_id"].isin(dx.loc[dx["icd_code"].str.startswith(codes), "hadm_id"])
    return df


if __name__ == "__main__":
    ECHO, ADMISSIONS, DIAGNOSES = download()
    if not any(CODES.values()):
        build_codes()
    else:
        studies = echo_flags(clean_and_calculate(fix_lvef(load_studies())))
        cohort = add_diagnoses(link_admissions(studies))
        cohort.to_csv("cohort.csv", index=False)
        print(len(studies), "total TTE studies")
        print(len(cohort), "TTE studies during an ICD-10 admission")
        print(len(cohort["hadm_id"].unique()), "unique admissions in the cohort")
        print(len(cohort["subject_id"].unique()), "unique patients in the cohort")
