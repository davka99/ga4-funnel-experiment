"""Every headline number in README.md must match a committed source file.

Sources are files in the repository, so the test needs no BigQuery access:
- the SYNTHETIC experiment results in analysis/experiment/output/synthetic_*.json
  (written by analyze_experiment.py and rpu_followup.py);
- the real-data baseline counts in docs/metrics.md and docs/decisions.md
  (recorded from the exploration queries; the rate and interval are recomputed here).
"""

import json
import re
from pathlib import Path

import pytest

from analyze_experiment import wilson

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "analysis" / "experiment" / "output"
README = (ROOT / "README.md").read_text(encoding="utf-8")


def _load(name):
    return json.loads((OUTPUT / name).read_text(encoding="utf-8"))


def _signed(x, decimals):
    """Format with an explicit sign, using the Unicode minus as the README does."""
    text = f"{x:+.{decimals}f}"
    return text.replace("-", "−")


def _pct(x, decimals=1):
    return f"{100 * x:.{decimals}f}%"


S1 = _load("synthetic_results_s1.json")
S2 = _load("synthetic_results_s2.json")
RPU = _load("synthetic_rpu_s1.json")


def _expected_experiment_strings():
    srm, raw, cuped, aov = S1["srm"], S1["primary_raw"], S1["primary_cuped"], S1["aov_guardrail"]
    rpu = RPU["rpu"]
    s2_drop = 1 - S2["srm"]["n_treatment"] / S1["srm"]["n_treatment"]
    return {
        "SRM": f"{srm['n_control']:,} vs {srm['n_treatment']:,}, p = {srm['p_value']:.2f}",
        "raw levels": f"{_pct(raw['p_control'])} → {_pct(raw['p_treatment'])}",
        "CUPED (table)": (
            f"**{_signed(100 * cuped['diff'], 2)} pp** "
            f"(95% CI {_signed(100 * cuped['ci_low'], 2)} to {_signed(100 * cuped['ci_high'], 2)}), "
            f"p = {cuped['p_value']:.4f}"
        ),
        "CUPED (key finding)": (
            f"conversion {_signed(100 * cuped['diff'], 2)} pp** (CUPED, 95% CI "
            f"{_signed(100 * cuped['ci_low'], 2)} to {_signed(100 * cuped['ci_high'], 2)}"
        ),
        "CUPED (plain words)": f"about {100 * cuped['diff']:.1f} percentage points",
        "raw diff": (
            f"{_signed(100 * raw['diff'], 2)} pp "
            f"(95% CI {_signed(100 * raw['ci_low'], 2)} to {_signed(100 * raw['ci_high'], 2)}), "
            f"relative lift {_signed(100 * raw['rel_lift'], 1)}%"
        ),
        "AOV": (
            f"${aov['aov_control']:.2f} → ${aov['aov_treatment']:.2f}: "
            f"**{_signed(100 * aov['rel_diff'], 1)}%** "
            f"(95% CI {_signed(100 * aov['ci_low'], 1)}% to {_signed(100 * aov['ci_high'], 1)}%)"
        ),
        "RPU": (
            f"${rpu['rpu_control']:.2f} → ${rpu['rpu_treatment']:.2f}: "
            f"{_signed(100 * rpu['rel_diff'], 1)}% "
            f"(95% CI {_signed(100 * rpu['ci_low'], 1)}% to {_signed(100 * rpu['ci_high'], 1)}%)"
        ),
        "S2": f"Dropping {_pct(s2_drop, 2)} of treatment users (S2) still passed (p = {S2['srm']['p_value']:.2f})",
    }


@pytest.mark.parametrize("label,expected", list(_expected_experiment_strings().items()))
def test_experiment_numbers_match_committed_results(label, expected):
    assert expected in README, f"README {label} does not match the results files: expected {expected!r}"


def test_decision_matches_committed_results():
    decision = S1["decision"].split(":")[0]
    assert decision == "NO LAUNCH YET"
    assert f"**Decision: {decision}.**" in README


def test_baseline_matches_metrics_doc():
    metrics = (ROOT / "docs" / "metrics.md").read_text(encoding="utf-8")
    match = re.search(r"\*\*(\d+\.\d+)%\*\* \(([\d,]+) / ([\d,]+) users\)", metrics)
    assert match, "baseline counts not found in docs/metrics.md"
    buyers, users = (int(g.replace(",", "")) for g in match.groups()[1:])
    low, high = wilson(buyers, users)
    rate = f"{100 * buyers / users:.2f}"
    assert rate == match.group(1)
    expected = f"**Baseline: {rate}% of users who begin checkout purchase within 7 days** (95% CI {100 * low:.2f}–{100 * high:.2f}%, n = {users:,})"
    assert expected in README


def test_session_funnel_counts_match_decision_log():
    decisions = (ROOT / "docs" / "decisions.md").read_text(encoding="utf-8")
    match = re.search(r"([\d,]+) of ([\d,]+) sessions with `begin_checkout`", decisions)
    assert match, "session counts not found in docs/decisions.md"
    assert f"{match.group(1)} of {match.group(2)} sessions with a `begin_checkout`" in README
