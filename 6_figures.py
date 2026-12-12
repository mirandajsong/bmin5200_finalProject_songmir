# Generates figures 3 and 4 for paper

import os
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

os.makedirs("figures", exist_ok=True)

plt.rcParams.update({"font.family": "serif", "font.serif": ["Times New Roman", "Times", "Nimbus Roman", "DejaVu Serif"],
                     "mathtext.fontset": "stix", "font.size": 9, "axes.spines.top": False,
                     "axes.spines.right": False, "pdf.fonttype": 42})

cohort = pd.read_csv("cohort.csv", keep_default_na=False, na_values=[""])
results = pd.read_csv("stage_results.csv")
df = results.merge(cohort[["study_id", "echo_time", "as_coded", "aortic_stenosis"]], on="study_id")
df["as_coded"] = df["as_coded"].astype(str).str.lower().eq("true")

HIGH, LOW = ["C1", "C2", "D1"], ["D2", "D3"]
COLORS = {"C1": "#9ecae1", "C2": "#4292c6", "D1": "#08519c", "D2": "#d94801", "D3": "#fdae6b"}


def one_per_patient(sub):
    sub = sub[sub["stage"].isin(HIGH + LOW)]
    return sub.sort_values("echo_time").drop_duplicates("subject_id")


def wilson(k, n):
    p, z = k/n, 1.96
    centre = (p + z**2/(2*n)) / (1 + z**2/n)
    half = z * np.sqrt(p*(1-p)/n + z**2/(4*n**2)) / (1 + z**2/n)
    return centre - half, centre + half


# Figure 3: valve area vs mean gradient, by stage
fig, ax = plt.subplots(figsize=(3.3, 3.0))
b = df[(df["stage"] == "B")].dropna(subset=["av_area", "av_mean_gradient"])
ax.scatter(b["av_area"], b["av_mean_gradient"], s=2, c="#d9d9d9", lw=0, rasterized=True, label="B")
for stage in HIGH + LOW:
    s = df[df["stage"] == stage].dropna(subset=["av_area", "av_mean_gradient"])
    ax.scatter(s["av_area"], s["av_mean_gradient"], s=4, c=COLORS[stage], lw=0, rasterized=True,
               label=f"{stage} (n={len(s)})")
ax.axvline(1.0, ls="--", lw=0.7, c="k")
ax.axhline(40, ls="--", lw=0.7, c="k")
ax.fill_between([0, 1.0], 0, 40, color="#fff5eb", zorder=0)
ax.set_xlim(0, 2.5)
ax.set_ylim(0, 100)
ax.set_xlabel("Aortic valve area (cm$^2$)")
ax.set_ylabel("Mean gradient (mmHg)")
ax.legend(title="Stage (rule-based)", frameon=False, fontsize=8, title_fontsize=8, markerscale=2.5,
          loc="upper right", handletextpad=0.2, labelspacing=0.3)
fig.tight_layout()
fig.savefig("figures/fig3_ava_gradient.png", dpi=200)
missing = df[df["stage"].isin(HIGH + LOW) & df[["av_area", "av_mean_gradient"]].isna().any(axis=1)]
print("severe studies left off the scatter (no AVA or mean gradient):", len(missing))

# Figure 4: percent uncoded by stage (one echo per patient)
pts = one_per_patient(df)
rows = []
for stage in HIGH + LOW:
    s = pts[pts["stage"] == stage]
    k, n = (~s["as_coded"]).sum(), len(s)
    lo, hi = wilson(k, n)
    rows.append((stage, k, n, k / n, lo, hi))
print("\nuncoded by stage (one echo per patient)")
print(pd.DataFrame(rows, columns=["stage", "uncoded", "n", "pct", "ci_lo", "ci_hi"]).round(3).to_string(index=False))

fig, ax = plt.subplots(figsize=(3.3, 2.5))
for i, (stage, k, n, pct, lo, hi) in enumerate(rows):
    ax.bar(i, 100 * pct, color=COLORS[stage], width=0.7)
    ax.errorbar(i, 100 * pct, yerr=[[100 * (pct - lo)], [100 * (hi - pct)]], c="k", capsize=2, lw=0.8)
for name, group, idx in [("high gradient", HIGH, [0, 1, 2]), ("low gradient", LOW, [3, 4])]:
    g = pts[pts["stage"].isin(group)]
    pooled = 100 * (~g["as_coded"]).mean()
    ax.hlines(pooled, idx[0] - 0.4, idx[-1] + 0.4, colors="k", linestyles="--", lw=0.8)
    ax.text(np.mean(idx), 90, f"{name}\n(all: {pooled:.1f}%)", ha="center", va="top", fontsize=8)
ax.set_xticks(range(5), [f"{r[0]}\nn={r[2]}" for r in rows])
ax.set_xlim(-0.6, 4.6)
ax.tick_params(axis="x", labelsize=8)
ax.set_ylim(0, 90)
ax.set_ylabel("Patients without AS code (%)")
ax.axvline(2.5, c="#bdbdbd", lw=0.7)
fig.tight_layout()
fig.savefig("figures/fig4_uncoded_by_stage.pdf")