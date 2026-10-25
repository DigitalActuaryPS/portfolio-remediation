"""Shared helpers: paths, config, loading, evidence log, validation checks, chart style."""
from __future__ import annotations
import hashlib, json, datetime as dt
from pathlib import Path
import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
CFG = yaml.safe_load((ROOT / "config/analysis_config.yaml").read_text())
RAW = ROOT / CFG["paths"]["raw"]
PROC = ROOT / CFG["paths"]["processed"]
OUT = ROOT / "outputs"
TAB, CHT, MOD, REP, EVD = (OUT / d for d in ["tables", "charts", "models", "reports", "evidence"])
DOCS = ROOT / "docs"
G = CFG["guarantees"]
COMP = CFG["premium_components"]
SEED = CFG["seed"]
for _d in (PROC, TAB, CHT, MOD, REP, EVD, DOCS, ROOT / "data/data_dictionary"):
    _d.mkdir(parents=True, exist_ok=True)


def assumptions() -> dict:
    return yaml.safe_load((ROOT / "config/assumptions.yaml").read_text())


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_raw() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Raw sources. IDpol is always a string."""
    rd = lambda k: pd.read_csv(RAW / CFG["files"][k], dtype={"IDpol": str}, keep_default_na=True)
    return rd("prem"), rd("freq"), rd("sev")


def stem(idpol: pd.Series) -> pd.Series:
    """Policyholder-level key: the part of IDpol before the dot. One stem can hold several vehicles/contracts."""
    return idpol.str.split(".").str[0]


# ---------- results and evidence ----------
def save_result(key: str, payload: dict) -> None:
    f = REP / "key_results.json"
    cur = json.loads(f.read_text()) if f.exists() else {}
    cur[key] = payload
    f.write_text(json.dumps(cur, indent=2, default=_js))


def get_results() -> dict:
    f = REP / "key_results.json"
    return json.loads(f.read_text()) if f.exists() else {}


def _js(o):
    if isinstance(o, (np.integer,)): return int(o)
    if isinstance(o, (np.floating,)): return float(o)
    if isinstance(o, (np.bool_,)): return bool(o)
    if isinstance(o, (pd.Timestamp, dt.date)): return str(o)
    if isinstance(o, (np.ndarray,)): return o.tolist()
    return str(o)


def log_evidence(step_id, objective, action, code, validation, result, meaning, limitations,
                 status="Done", gate="n/a", next_action=""):
    """Append one evidence row. Called only after the step's code and checks have run."""
    row = dict(step_id=step_id, timestamp_utc=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S"),
               objective=objective, action=action, code=code, validation=validation, result=result,
               business_meaning=meaning, limitations=limitations, status=status, decision_gate=gate,
               next_action=next_action)
    f = EVD / "evidence_log.jsonl"; rows = [json.loads(x) for x in f.read_text().splitlines() if x.strip()] if f.exists() else []
    idx = [i for i, r in enumerate(rows) if r.get("step_id") == step_id]
    if idx: rows[idx[0]] = row; rows = [r for i, r in enumerate(rows) if i not in idx[1:]]  # re-running a step replaces its row in place
    else: rows.append(row)
    f.write_text("".join(json.dumps(r, default=_js) + "\n" for r in rows))


class Checks:
    """Collect named validation checks. finish() writes them and raises if any failed."""
    def __init__(self, step: str):
        self.step, self.rows = step, []

    def add(self, name: str, passed: bool, detail: str = ""):
        self.rows.append(dict(step=self.step, check=name, passed=bool(passed), detail=detail))
        return bool(passed)

    def finish(self):
        f = TAB / "validation_checks.csv"
        new = pd.DataFrame(self.rows)
        if f.exists():
            old = pd.read_csv(f)
            old = old[old.step != self.step]
            new = pd.concat([old, new], ignore_index=True)
        new.to_csv(f, index=False)
        bad = [r for r in self.rows if not r["passed"]]
        if bad:
            raise AssertionError(f"{self.step}: failed checks -> {bad}")
        return len(self.rows)

    def summary(self) -> str:
        return f"{sum(r['passed'] for r in self.rows)}/{len(self.rows)} checks passed"


# ---------- chart style (validated reference palette, light surface) ----------
PAL = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
INK, INK2, GRID, SURF = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"
BLUES = ["#d6e6f8", "#a9c8ee", "#6fa2e2", "#2a78d6", "#1a56a0", "#0f3466"]
GOOD, WARN, BAD, NEUT = "#1baf7a", "#eda100", "#e34948", "#9a9993"


def style():
    import matplotlib as mpl
    mpl.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({
        "figure.facecolor": SURF, "axes.facecolor": SURF, "savefig.facecolor": SURF,
        "axes.edgecolor": GRID, "axes.labelcolor": INK2, "text.color": INK, "xtick.color": INK2,
        "ytick.color": INK2, "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6,
        "axes.spines.top": False, "axes.spines.right": False, "axes.titleweight": "bold",
        "axes.titlesize": 11, "axes.labelsize": 9, "xtick.labelsize": 8.5, "ytick.labelsize": 8.5,
        "legend.frameon": False, "legend.fontsize": 8.5, "font.size": 9, "figure.dpi": 110,
        "axes.axisbelow": True,
    })
    return plt


def savefig(fig, name: str):
    p = CHT / f"{name}.png"
    fig.savefig(p, dpi=150, bbox_inches="tight")
    import matplotlib.pyplot as plt
    plt.close(fig)
    return p


def md_table(df: pd.DataFrame, floatfmt: str = ",.2f", index: bool = False) -> str:
    d = df.reset_index() if index else df
    def f(v):
        if isinstance(v, (float, np.floating)):
            return "" if pd.isna(v) else format(v, floatfmt)
        if isinstance(v, (int, np.integer)):
            return format(int(v), ",")
        return str(v)
    head = "| " + " | ".join(map(str, d.columns)) + " |\n|" + "|".join("---" for _ in d.columns) + "|\n"
    return head + "\n".join("| " + " | ".join(f(v) for v in r) + " |" for r in d.itertuples(index=False))


# Plain-language labels for the priority segment and the surplus segments (definitions come from the tree rules in s11_segment_indications.csv).
SEG05_LABEL = "Best-bonus drivers in cheaper vehicles"
SEG05_DEF = "bonus-malus 50 (maximum no-claims discount) and vehicle price class 'Cheaper' (second-lowest of nine classes)"
SURPLUS_LABELS = {"SEG01": "Bonus-malus 51+ drivers, mid and higher-priced vehicles below top power",
                  "SEG03": "Cheapest vehicles, bonus-malus 70 or worse",
                  "SEG04": "Cheaper vehicles, bonus-malus 70 or worse"}
