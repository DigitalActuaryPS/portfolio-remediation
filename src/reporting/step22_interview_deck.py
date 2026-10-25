"""Builds the short interview deck (title, context, task, five story slides, conclusion, thank you).
Every number is read from deck_data.json / key_results.json / s11 outputs. Run after step20."""
import json, subprocess
import pandas as pd
from src.common import ROOT, TAB

def run():
    d = json.load(open(ROOT / "presentation" / "deck_data.json")); R = json.load(open(ROOT / "outputs/reports/key_results.json")); k = d["k"]
    dec = R["S10"]["decile"]
    sg = pd.read_csv(TAB / "s11_segment_indications.csv").sort_values("ind_blended")
    out = dict(k=k, premium_bars=dict(labels=["Premium", "Actual cost", "Modelled cost"], values=[round(dec["top_over_bottom_premium"], 1), round(dec["top_over_bottom_actual"], 1), round(dec["top_over_bottom_expected"], 1)]),
               seg=dict(labels=list(sg.segment), values=[round(float(v) * 100) for v in sg.ind_blended], hi=[i for i, s in enumerate(sg.segment) if s == "SEG05"][0]),
               strat=d["strat_chart"])
    (ROOT / "presentation" / "interview_data.json").write_text(json.dumps(out, indent=1))
    r = subprocess.run(["node", "presentation/build_interview_deck.js"], capture_output=True, text=True, cwd=ROOT); print(r.stdout[-200:], r.stderr[-500:])
    assert "written" in r.stdout

if __name__ == "__main__":
    run()
