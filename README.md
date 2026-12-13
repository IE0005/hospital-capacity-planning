# Hospital Bed Capacity Planning and Nurse Staffing

How many beds and nurses does each hospital need? This project rebuilds the daily inpatient census from 100,000 admissions, checks it with Little's Law, and compares three bed-planning methods. It shows that the common "85% occupancy" rule over-builds large hospitals and under-builds small ones. It also runs what-if scenarios for LOS reduction and demand growth.

**Data:** [Microsoft Hospital Length of Stay dataset](https://github.com/microsoft/r-server-hospital-length-of-stay) with 100,000 inpatient admissions across 5 facilities, 2012. *This is synthetic data modeled on real hospital inpatient records.*
**Tools:** Python (pandas, NumPy, Matplotlib), queueing theory (Little's Law, Erlang-B).

```bash
pip install pandas numpy matplotlib
python analysis.py
```

## 1. Daily census and Little's Law check
![census](figures/01_census.png)

The census was rebuilt from admission and discharge dates (the first 3 weeks are dropped as warm-up). Little's Law (census = arrivals/day × average LOS) matches the measured census within 0.2% at every facility, which validates the data pipeline.

| Facility | Admissions/day | Avg LOS | Little's Law L | Measured avg census | P95 census |
|---|---|---|---|---|---|
| A | 82.0 | 3.27 | 268.0 | 268.2 | 293 |
| B | 82.0 | 3.28 | 269.1 | 269.3 | 294 |
| C | 12.8 | 4.89 | 62.6 | 62.7 | 77 |
| D | 12.3 | 4.83 | 59.3 | 59.3 | 74 |
| E | 83.9 | 5.16 | 432.5 | 432.0 | 463 |
| **System** | **272.8** | **4.00** | **1,091.6** | **1,091.4** | |

## 2. How many beds? Three planning methods
![beds](figures/02_bed_requirement.png)

| Facility | 85% occupancy rule | Cover P95 census | Erlang-B, ≤ 1% turned away |
|---|---|---|---|
| A | 316 | 293 | 291 |
| B | 317 | 294 | 292 |
| C | 74 | 77 | 77 |
| D | 70 | 74 | 74 |
| E | **509** | 463 | **459** |

**Key finding:** a flat 85% occupancy target ignores hospital size.
- **Large facilities (A, B, E):** the 85% rule calls for **about 25–50 more beds than needed** for a 1% turn-away risk. Facility E alone would be over-built by **50 beds**.
- **Small facilities (C, D):** the same rule **under-sizes** by 3–4 beds, because their daily census swings more relative to their size.

![occupancy](figures/03_occupancy_E.png)

## 3. What-if scenarios (Facility E)
![scenarios](figures/04_scenarios.png)

| Scenario | Avg LOS | Avg census | Beds @ 85% | Change vs. current | RNs per shift (1:5) |
|---|---|---|---|---|---|
| Current | 5.16 | 432 | 509 | – | 87 |
| LOS −0.25 day | 4.91 | 411 | 484 | −25 | 83 |
| LOS −0.5 day | 4.66 | 390 | 459 | −50 | 79 |
| Demand +10% | 5.16 | 467 | 550 | +41 | 94 |
| Demand +10% and LOS −0.5 day | 4.66 | 421 | 496 | −13 | 85 |

**Takeaway:** cutting average LOS by half a day frees about 50 beds, which is more than enough to absorb 10% demand growth with no new construction.

## 4. Nurse staffing
At an assumed 1 RN : 5 patients ratio, the system needs about **220 RNs per shift** on an average day and **242 at P95 census**. Facility E needs 87–93. Per-facility figures are in `outputs/capacity_by_facility.csv`.

## Assumptions
- Discharge date = admission date + LOS. Census is counted at midnight.
- 1:5 nurse ratio and the 85% occupancy target are planning assumptions; edit them at the top of `analysis.py`.
- Erlang-B treats each facility as a single bed pool with no overflow between facilities.
