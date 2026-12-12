# Analyzes reasons for indeterminate staging by rules-based system

import pandas as pd

cohort = pd.read_csv("cohort.csv", keep_default_na=False, na_values=[""])
results = pd.read_csv("stage_results.csv")
cols = [c for c in ["study_id", "symptomatic", "aortic_stenosis", "avr_structure1", "av_leaflets"] if c in cohort.columns]
df = results.merge(cohort[cols], on="study_id")
df["symptomatic"] = df["symptomatic"].astype(str).str.lower().eq("true")

# Sorts each indeterminate study into the first reason that applies, and whether it comes from missing data or the guideline
def reason(r):
    if r["as_grade"] == "unknown":
        if pd.notna(r["av_area"]) and pd.isna(r["av_peak_velocity"]) and pd.isna(r["av_mean_gradient"]):
            return "no grade: valve area only, no velocity or gradient", "data"
        if pd.isna(r["av_peak_velocity"]):
            return "no grade: mean gradient < 20 only, no velocity", "data"
        return "no grade: other", "data"
    if r["as_grade"] == "severe" and r["gradient"] == "low":
        if not r["symptomatic"]:
            return "severe low-gradient, no symptoms (no guideline stage)", "guideline"
        if r["lv_function"] == "unknown":
            return "severe low-gradient, symptomatic, LVEF missing", "data"
        if r["flow"] == "unknown":
            return "severe low-gradient, preserved LVEF, SVi missing", "data"
        if r["flow"] == "normal":
            return "severe low-gradient, preserved LVEF, normal flow", "guideline"
        if pd.isna(r["av_area_index"]):
            return "severe low-gradient, preserved LVEF, low flow, AVAi missing", "data"
        return "severe low-gradient, preserved LVEF, low flow, AVAi > 0.6", "guideline"
    if r["as_grade"] == "severe" and not r["symptomatic"] and r["lv_function"] == "unknown":
        return "severe high-gradient, no symptoms, LVEF missing", "data"
    return "other", "other"


ind = df[df["stage"] == "indeterminate"].copy()
ind[["reason", "source"]] = ind.apply(lambda r: pd.Series(reason(r)), axis=1)
print(f"indeterminate: {len(ind)}")
print(ind.groupby(["source", "reason"]).size().sort_values(ascending=False).to_string())

na = df[df["stage"] == "not_assessable"]
print(f"\nnot assessable: {len(na)}")
print("with LVEF:", na["lvef"].notna().sum())
if "aortic_stenosis" in na.columns:
    print("cardiologist AS grade recorded:", na["aortic_stenosis"].notna().sum())
    print(na["aortic_stenosis"].fillna("(not recorded)").value_counts().head(8).to_string())

pr = df[df["stage"] == "prosthetic"]
print(f"\nprosthetic: {len(pr)}")
if "avr_structure1" in pr.columns:
    print("from AVR structure field:", pr["avr_structure1"].notna().sum())
    print("from leaflet description only:", pr["avr_structure1"].isna().sum())
