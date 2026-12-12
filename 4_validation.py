# Compares rules-based AS staging with cardiologist grading

import pandas as pd
from sklearn.metrics import cohen_kappa_score

cohort = pd.read_csv("cohort.csv", keep_default_na=False, na_values=[""])
results = pd.read_csv("stage_results.csv")
df = results.merge(cohort[["study_id", "aortic_stenosis"]], on="study_id")

print(cohort["aortic_stenosis"].value_counts(dropna=False).to_string(), "\n")

# Extracts cardiologist grade from free-text echo report
def cardiologist_grade(text):
    if pd.isna(text):
        return None
    t = text.lower()
    if t.startswith("none"):
        return "none"
    if t.startswith(("minimal", "mild")):
        return "mild"
    if t.startswith("mod"):
        return "moderate"
    if "severe" in t:
        return "severe"
    return None

df["cardiologist"] = df["aortic_stenosis"].map(cardiologist_grade)
both = df[df["cardiologist"].notna() & df["as_grade"].isin(["none", "mild", "moderate", "severe"])]
labels = ["none", "mild", "moderate", "severe"]

print(pd.crosstab(both["cardiologist"], both["as_grade"], margins=True).reindex(index=labels + ["All"], columns=labels + ["All"], fill_value=0))
print("agreement:", round((both["cardiologist"] == both["as_grade"]).mean(), 3))
print("weighted kappa:", round(cohen_kappa_score(both["cardiologist"], both["as_grade"], labels=labels, weights="quadratic"), 3))

lflg = df[df["aortic_stenosis"].astype(str).str.startswith("Low flow")]
print("\ncardiologist low-flow/low-gradient severe:", len(lflg))
print(lflg["stage"].value_counts().to_string())

high_output = df[df["aortic_stenosis"].astype(str).str.startswith("None, incr")]
print("\ncardiologist 'None' with increased velocity/gradient:", len(high_output))
print(high_output["as_grade"].value_counts().to_string())
