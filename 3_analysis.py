# Compares AS coding of low-gradient and high-gradient groups

import numpy as np
import pandas as pd
from scipy.stats import chi2_contingency, fisher_exact

cohort = pd.read_csv("cohort.csv")
results = pd.read_csv("stage_results.csv")
df = results.merge(cohort[["study_id", "echo_time", "as_coded"]], on="study_id")

print(df["stage"].value_counts())

HIGH = ["C1", "C2", "D1"]
LOW = ["D2", "D3"]
severe = df[df["stage"].isin(HIGH + LOW)].copy()
severe["group"] = np.where(severe["stage"].isin(LOW), "low_gradient", "high_gradient")

severe = severe.sort_values("echo_time").drop_duplicates("subject_id")

table = pd.crosstab(severe["group"], severe["as_coded"])
table = table.reindex(index=["low_gradient", "high_gradient"], columns=[False, True], fill_value=0)
print(table)

a, b = table.loc["low_gradient", False], table.loc["low_gradient", True]
c, d = table.loc["high_gradient", False], table.loc["high_gradient", True]
risk_low = a/(a+b)
risk_high = c/(c+d)
rr = risk_low/risk_high
se = np.sqrt(1/a - 1/(a+b) + 1/c - 1/(c+d))
ci = np.exp(np.log(rr) + np.array([-1.96, 1.96])*se)

chi2, p, _, expected = chi2_contingency(table.values)
if (expected < 5).any():
    _, p = fisher_exact(table.values)
    test = "Fisher's exact"
else:
    test = "chi-square"

print(f"uncoded: low-gradient {risk_low:.1%} (n={a + b}), high-gradient {risk_high:.1%} (n={c + d})")
print(f"risk ratio {rr:.2f} (95% CI {ci[0]:.2f}-{ci[1]:.2f}), {test} p = {p:.4f}")
