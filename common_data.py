"""Download and load the public hospital dataset (Microsoft 'Hospital Length of Stay', 100,000 admissions).
Source: https://github.com/microsoft/r-server-hospital-length-of-stay  (synthetic data modeled on real inpatient records)."""
from pathlib import Path
import urllib.request
import pandas as pd

URL = "https://raw.githubusercontent.com/microsoft/r-server-hospital-length-of-stay/master/Data/LengthOfStay.csv"
DATA = Path(__file__).parent / "data" / "LengthOfStay.csv"
RISK = ["dialysisrenalendstage", "asthma", "irondef", "pneum", "substancedependence",
        "psychologicaldisordermajor", "depress", "psychother", "fibrosisandother", "malnutrition", "hemo"]
RISK_NAMES = {"dialysisrenalendstage": "End-stage renal disease", "asthma": "Asthma", "irondef": "Iron deficiency",
              "pneum": "Pneumonia", "substancedependence": "Substance dependence",
              "psychologicaldisordermajor": "Major psychological disorder", "depress": "Depression",
              "psychother": "Other psychiatric", "fibrosisandother": "Fibrosis", "malnutrition": "Malnutrition",
              "hemo": "Blood disorder (hemo)"}

def load():
    if not DATA.exists():
        DATA.parent.mkdir(exist_ok=True)
        print("Downloading dataset ...")
        urllib.request.urlretrieve(URL, DATA)
    d = pd.read_csv(DATA, parse_dates=["vdate", "discharged"])
    d["readmits"] = d.rcount.replace({"5+": "5"}).astype(int)
    return d
