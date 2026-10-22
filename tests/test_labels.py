"""Wording rules from the brief: no earned-premium, ultimate-loss-ratio, exposure or IBNR claims; hypotheticals labelled; no approvals."""
import re
import pandas as pd
from pptx import Presentation

NEG = ("not", "no ", "never", "without", "need", "requires", "absent", "proxy", "cannot", "missing", "does not", "n't", "unavailable", "stated", "ultimates", "is not", "are not")


def texts(root):
    out = {}
    for p in (root / "docs").glob("*.md"):
        if p.name in ("master_prompt.md", "chronology_and_evidence.md"): continue
        out[p.name] = p.read_text()
    out["README.md"] = (root / "README.md").read_text()
    out["deck"] = "\n".join(sh.text_frame.text for sl in Presentation(str(root / "presentation/portfolio_remediation_deck.pptx")).slides for sh in sl.shapes if sh.has_text_frame)
    out["dashboard"] = re.sub(r"<script.*?</script>", "", (root / "dashboard/portfolio_monitor.html").read_text(), flags=re.S)
    return out


def test_restricted_phrases_only_appear_negated(root):
    bad = []
    for name, t in texts(root).items():
        for line in re.split(r"[\n.]", t):
            low = line.lower()
            for ph in ("earned premium", "ultimate loss ratio", "ibnr", "measured elasticity", "implemented remediation"):
                if ph in low and not any(n in low for n in NEG): bad.append((name, line.strip()[:120]))
    assert not bad, bad


def test_no_fabricated_approvals(root):
    for name, t in texts(root).items():
        assert not re.search(r"approved by (the )?(head|sponsor|committee|allianz)", t, flags=re.I), name


def test_no_em_dashes(root):
    for name, t in texts(root).items():
        assert "—" not in t, name


def test_synthetic_and_hypothetical_labels(root, results):
    iv = pd.read_csv(root / "outputs/tables/s13_interventions.csv")
    assert "HYPOTHETICAL" in iv.action.iloc[3] and "NO SAVING ASSUMED" in iv.expected_impact.iloc[4]
    assert "synthetic" in (root / "docs/assumptions_register.md").read_text().lower()
    assert "HYPOTHETICAL" in (root / "docs/assumptions_register.md").read_text()
    for need in ("SIMULATED", "No real Allianz employee"):
        assert need in (root / "docs/governance_and_raci.md").read_text()
    assert "Scenario results are forecasts" in (root / "docs/commercial_impact.md").read_text().replace("**", "")


def test_forecasts_not_called_results_without_label(root):
    t = (root / "docs/commercial_impact.md").read_text()
    assert "not observed performance" in t
