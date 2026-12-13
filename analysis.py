"""
Hospital Bed Capacity Planning and Nurse Staffing
- Daily midnight census rebuilt from admission/discharge dates
- Little's Law check, occupancy and peak-census analysis
- Bed requirement: 85% target occupancy, P95 census coverage, Erlang-B (<= 1% / 5% admissions turned away)
- What-if scenarios: LOS reduction and +10% demand growth
- Nurse staffing requirement from census
Run: python analysis.py
"""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from common_data import load

ROOT = Path(__file__).parent; FIG, OUT = ROOT / "figures", ROOT / "outputs"
FIG.mkdir(exist_ok=True); OUT.mkdir(exist_ok=True)
plt.rcParams.update({"figure.dpi": 120, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.alpha": .3, "font.size": 9})
BLUE, RED, GREY, GREEN, ORANGE = "#1f5fa8", "#c0392b", "#7f8c8d", "#27ae60", "#e67e22"
TARGET_OCC = 0.85          # common planning target for inpatient units
NURSE_RATIO = 5            # assumption: 1 RN : 5 patients (med-surg)
R = {}

d = load()
d = d[d.vdate < "2013-01-01"].copy()
d["out"] = d.vdate + pd.to_timedelta(d.lengthofstay, unit="D")      # discharge = admit + LOS
WARM = pd.Timestamp("2012-01-21")                                    # census needs ~3 weeks to fill (max LOS 17)
days = pd.date_range(WARM, "2012-12-31")

def census(df):
    """Midnight census: patients admitted on/before day t and not yet discharged."""
    adm = df.groupby("vdate").size().reindex(pd.date_range("2012-01-01", "2013-01-31"), fill_value=0).cumsum()
    dis = df.groupby("out").size().reindex(pd.date_range("2012-01-01", "2013-01-31"), fill_value=0).cumsum()
    return (adm - dis).reindex(days)

def erlang_b(c, a):
    b = 1.0
    for k in range(1, c + 1): b = a * b / (k + a * b)
    return b

def beds_for_blocking(a, target):
    c = int(a)
    while erlang_b(c, a) > target: c += 1
    return c

rows, cen = [], {}
for f, df in d.groupby("facid"):
    c = census(df); cen[f] = c
    lam = df[df.vdate >= WARM].groupby("vdate").size().mean(); W = df.lengthofstay.mean()
    rows.append(dict(facility=f, admissions_per_day=lam, mean_los=W, littles_law_L=lam * W,
                     mean_census=c.mean(), p95_census=c.quantile(.95), max_census=c.max(),
                     beds_85pct_occ=int(np.ceil(c.mean() / TARGET_OCC)), beds_p95=int(np.ceil(c.quantile(.95))),
                     beds_erlang_1pct=beds_for_blocking(lam * W, 0.01), beds_erlang_5pct=beds_for_blocking(lam * W, 0.05),
                     rn_per_shift_avg=int(np.ceil(c.mean() / NURSE_RATIO)), rn_per_shift_p95=int(np.ceil(c.quantile(.95) / NURSE_RATIO))))
cap = pd.DataFrame(rows).set_index("facility")
cap.loc["System"] = cap.sum(numeric_only=True)
cap.loc["System", ["mean_los"]] = d.lengthofstay.mean()
cap.round(2).to_csv(OUT / "capacity_by_facility.csv")
R["capacity"] = cap.round(2).to_dict(orient="index")
syscen = sum(cen.values()); R["system_mean_census"], R["system_peak_census"] = syscen.mean(), syscen.max()

# Census time series
fig, ax = plt.subplots(figsize=(10, 3.6))
for f, col in zip(cen, [BLUE, GREEN, ORANGE, GREY, RED]):
    ax.plot(cen[f].index, cen[f].values, lw=.9, color=col, label=f"Facility {f}")
ax.set(ylabel="Patients in beds (midnight census)", title="Daily inpatient census by facility, 2012"); ax.legend(fontsize=7, ncol=5)
fig.tight_layout(); fig.savefig(FIG / "01_census.png"); plt.close()

# Bed requirement comparison
fac = cap.drop("System")
fig, ax = plt.subplots(figsize=(8, 3.6)); x = np.arange(len(fac)); w = .2
for j, (col, lab, c) in enumerate([("mean_census", "Average census", GREY), ("beds_85pct_occ", "Beds @ 85% occupancy", BLUE),
                                   ("beds_p95", "Beds to cover P95 census", ORANGE), ("beds_erlang_1pct", "Beds for <=1% turn-away (Erlang B)", RED)]):
    ax.bar(x + (j - 1.5) * w, fac[col], w, color=c, label=lab)
ax.set_xticks(x, [f"Facility {f}" for f in fac.index]); ax.set_ylabel("Beds"); ax.legend(fontsize=7)
ax.set_title("Bed requirement by planning method"); fig.tight_layout(); fig.savefig(FIG / "02_bed_requirement.png"); plt.close()

# Occupancy distribution vs a 85%-sized unit, Facility E
E = cen["E"]; bedsE = int(cap.loc["E", "beds_85pct_occ"])
R["E_days_over_capacity_if_85pct_sizing"] = float((E > bedsE).mean())
R["E_days_over_95pct_if_85pct_sizing"] = float((E > 0.95 * bedsE).mean())
fig, ax = plt.subplots(figsize=(6, 3.4))
ax.hist(E / bedsE * 100, bins=30, color=BLUE, alpha=.85)
ax.axvline(85, color=GREY, ls="--", label="85% target"); ax.axvline(100, color=RED, ls="--", label="Full")
ax.set(xlabel=f"Occupancy (%) with {bedsE} beds", ylabel="Days", title="Facility E: daily occupancy distribution"); ax.legend(fontsize=7)
fig.tight_layout(); fig.savefig(FIG / "03_occupancy_E.png"); plt.close()

# Scenarios for Facility E
eE = d[d.facid == "E"]
def scenario(los_cut=0.0, growth=0.0, seed=0):
    df = eE.copy()
    if los_cut:   # remove los_cut days on average: reduce a random share of stays by 1 day (min 1 day)
        rng = np.random.default_rng(seed); eligible = df.lengthofstay > 1
        share = los_cut / eligible.mean()
        cut = eligible & (rng.random(len(df)) < share)
        df.loc[cut, "lengthofstay"] -= 1
        df["out"] = df.vdate + pd.to_timedelta(df.lengthofstay, unit="D")
    if growth:
        rng = np.random.default_rng(seed + 1); extra = df.sample(frac=growth, random_state=seed + 2).copy()
        extra["vdate"] = extra.vdate + pd.to_timedelta(rng.integers(-3, 4, len(extra)), unit="D")
        extra["out"] = extra.vdate + pd.to_timedelta(extra.lengthofstay, unit="D"); df = pd.concat([df, extra])
    c = census(df)
    return dict(mean_los=df.lengthofstay.mean(), mean_census=c.mean(), beds_85pct=int(np.ceil(c.mean() / TARGET_OCC)),
                p95_census=c.quantile(.95), rn_per_shift=int(np.ceil(c.mean() / NURSE_RATIO)))
sc = pd.DataFrame({"Current": scenario(), "LOS -0.25 day": scenario(0.25), "LOS -0.5 day": scenario(0.5),
                   "Demand +10%": scenario(growth=0.10), "Demand +10% & LOS -0.5": scenario(0.5, 0.10)}).T
sc["beds_vs_current"] = sc.beds_85pct - sc.loc["Current", "beds_85pct"]
sc.round(2).to_csv(OUT / "scenarios_facility_E.csv")
R["scenarios_E"] = sc.round(2).to_dict(orient="index")
fig, ax = plt.subplots(figsize=(7, 3.4))
ax.barh(sc.index[::-1], sc.beds_85pct[::-1], color=[GREY if i == "Current" else BLUE for i in sc.index[::-1]])
for i, v in enumerate(sc.beds_85pct[::-1]): ax.text(v + 2, i, f"{v:.0f}", va="center", fontsize=8)
ax.set(xlabel="Beds needed at 85% occupancy", title="Facility E: what-if scenarios"); ax.set_xlim(0, sc.beds_85pct.max() * 1.12)
fig.tight_layout(); fig.savefig(FIG / "04_scenarios.png"); plt.close()

conv = lambda o: float(o) if isinstance(o, (np.floating, np.integer)) else str(o)
(OUT / "results.json").write_text(json.dumps(R, indent=2, default=conv))
print(json.dumps(R, indent=2, default=conv))
