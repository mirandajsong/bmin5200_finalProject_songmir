# Runs AS staging on the cohort using clipspy

import time
import clips
import pandas as pd

KB = "kb/as_staging.clp"
MEASUREMENTS = ["av_peak_velocity", "av_mean_gradient", "av_area", "av_area_index", "lvef", "stroke_volume_index"]
CHUNK = 5000

# Converts boolean values to CLIPS symbols
def yes_no(x):
    return clips.Symbol("yes" if x else "no")

# Asserts facts for a study
def assert_study(env, row):
    s = int(row["study_id"])
    env.find_template("echo_study").assert_fact(study_id=s, subject_id=int(row["subject_id"]), hadm_id=int(row["hadm_id"]), test_type=clips.Symbol("TTE"))
    measurement = env.find_template("measurement")
    for name in MEASUREMENTS:
        if pd.notna(row[name]):
            measurement.assert_fact(study_id=s, name_is=clips.Symbol(name), value_is=float(row[name]))
    env.find_template("clinical_context").assert_fact(study_id=s, symptomatic=yes_no(row["symptomatic"]), bicuspid_valve=yes_no(row["bicuspid"] or row["bicuspid_echo"]), 
                                                      aortic_sclerosis=yes_no(row["sclerosis_echo"]), prior_avr=yes_no(row["prosthetic_echo"]))

# Reads results from CLIPS environment
def read_results(env):
    found = {t: {} for t in ["as_stage", "as_severity", "lv_function", "flow_status"]}
    flags = {}
    for f in env.facts():
        t = f.template.name
        if t in found:
            found[t][f["study_id"]] = f
        elif t == "stage_flag":
            flags[f["study_id"]] = flags.get(f["study_id"], "") + f["flag_is"] + ";"
    rows = []
    for s, stage in found["as_stage"].items():
        sev = found["as_severity"][s]
        rows.append({"study_id":s, "stage":stage["stage_is"], "certainty":stage["certainty_is"], "as_grade":sev["grade_is"], "gradient":sev["gradient_is"],
                     "lv_function":found["lv_function"][s]["status_is"], "flow":found["flow_status"][s]["status_is"], "flags":flags.get(s, "")})
    return rows

# Loads cohort data, loads knowledge base, and runs AS staging in chunks
cohort = pd.read_csv("cohort.csv", keep_default_na=False, na_values=[""])
for col in ["symptomatic", "bicuspid", "bicuspid_echo", "sclerosis_echo", "prosthetic_echo"]:
    cohort[col] = cohort[col].astype(str).str.lower().eq("true")

env = clips.Environment()
env.load(KB)

start = time.time()
rows = []
for i in range(0, len(cohort), CHUNK):
    env.reset()
    for _, row in cohort.iloc[i:i + CHUNK].iterrows():
        assert_study(env, row)
    env.run()
    env.assert_string("(phase fallback)") # label studies still without a stage as indeterminate
    env.run()
    rows += read_results(env)
    print(f"staged {min(i + CHUNK, len(cohort))}/{len(cohort)}")

stages = pd.DataFrame(rows)
for col in ["stage", "certainty", "as_grade", "gradient", "lv_function", "flow", "flags"]:
    stages[col] = stages[col].astype(str)
results = cohort[["study_id", "subject_id", "hadm_id"] + MEASUREMENTS].merge(stages, on="study_id")
results = results[["study_id", "subject_id", "hadm_id", "stage", "certainty", "as_grade", "gradient",
                   "lv_function", "flow"] + MEASUREMENTS + ["flags"]]
results.to_csv("stage_results.csv", index=False, na_rep="NA")
print(results["stage"].value_counts().to_string())
print(f"staging time: {time.time() - start:.1f} s") # prints runtime
