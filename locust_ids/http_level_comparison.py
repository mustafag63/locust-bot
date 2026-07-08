#!/usr/bin/env python3
"""HTTP-request-level timing comparison for the Locust bot.

Reads nav_log.csv (written by locust_ids/request_logger.py during a locust
run) instead of a PCAP: Locust never issues asset requests on its own, so
every logged request already IS a navigation — no GET/POST filtering or
asset-extension exclusion is needed here (unlike action_level_comparison.py,
which has to filter a PCAP down to document requests).

Same idea as action_level_comparison.py: inter-navigation gaps are compared
against a Monte-Carlo sample of the bot's own waitBetweenActions mixture via
a two-sample KS test. The mixture is sampled by calling locust_ids.timing_profile
directly (not by re-embedding its constants), so it can't drift from the
sampler actually used during the run.
"""
import argparse
import csv
import os
from collections import defaultdict

import numpy as np
from scipy import stats
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from locust_ids import timing_profile

PROFILES = {
    "browsing": timing_profile.browsing,
    "searching": timing_profile.searching,
    "formfilling": timing_profile.form_filling,
}

# /submit-contact is a POST; the gaps on either side of it are typing delays /
# submit-settle, not waitBetweenActions think-time (see FormFillingScenario.java).
POST_NAME = "/submit-contact"


def load_sessions(log_path: str, persona: str):
    """Returns {session_id: [(timestamp, name, is_session_start), ...]} sorted by timestamp."""
    sessions = defaultdict(list)
    with open(log_path, newline="") as fh:
        for row in csv.DictReader(fh):
            if row["persona"] != persona or not row["timestamp"]:
                continue
            sessions[row["session_id"]].append(
                (float(row["timestamp"]), row["name"], row.get("is_session_start") == "1")
            )
    for sid in sessions:
        sessions[sid].sort(key=lambda t: t[0])
    return sessions


def extract_nav_gaps_ms(sessions):
    """Returns (gaps_ms, n_excluded_post, n_excluded_session_start).

    Two gap categories are excluded from the wait_between_actions comparison,
    persona-independent:
      - post-adjacent: typing-delay / submit-settle gaps around a POST (formfilling only).
      - session-arrival: the gap leading into a new session's first nav. Locust loops the
        same greenlet straight into a new session (wait_time=constant(0)) instead of
        quitting and respawning like the Selenium bot, so this gap doesn't exist in the
        reference model at all (see FormFillingScenario.java: the bot's process just ends).
    """
    gaps = []
    n_excl_post = 0
    n_excl_session_start = 0
    for navs in sessions.values():
        for i in range(1, len(navs)):
            if navs[i][2]:
                n_excl_session_start += 1
                continue
            if navs[i][1] == POST_NAME or navs[i - 1][1] == POST_NAME:
                n_excl_post += 1
                continue
            gaps.append((navs[i][0] - navs[i - 1][0]) * 1000.0)
    return gaps, n_excl_post, n_excl_session_start


def sample_target_ms(persona: str, n: int) -> np.ndarray:
    """Monte-Carlo sample of waitBetweenActions: prob p_cycle -> active+idle, else fwdWait."""
    profile = PROFILES[persona]()
    out = np.empty(n)
    for i in range(n):
        if profile.should_have_active_idle_cycle():
            out[i] = profile.sample_active_duration_ms() + profile.sample_idle_duration_ms()
        else:
            out[i] = profile.sample_fwd_wait_ms()
    return out


def _cycle_split_ms(persona: str) -> float:
    """Theoretical minimum cycle value = active_min + idle_min."""
    profile = PROFILES[persona]()
    return profile.active_clamp_min_ms + profile.idle_clamp_min_ms


def analyze(persona, log_path, mc_n, outdir):
    sessions = load_sessions(log_path, persona)
    obs, n_excl_post, n_excl_session_start = extract_nav_gaps_ms(sessions)
    nav_counts = [len(navs) for navs in sessions.values()]
    tgt = sample_target_ms(persona, mc_n)
    split = _cycle_split_ms(persona)

    res = {
        "persona": persona, "n_sessions": len(sessions), "n_gaps": len(obs),
        "n_excl_post": n_excl_post, "n_excl_session_start": n_excl_session_start,
        "navs_med": int(np.median(nav_counts)) if nav_counts else 0,
        "navs_min": min(nav_counts) if nav_counts else 0,
        "navs_max": max(nav_counts) if nav_counts else 0,
        "p_long_target": float(np.mean(tgt >= split)),
        "p_long_obs": float(np.mean(np.asarray(obs) >= split)) if obs else float("nan"),
        "split_ms": split,
        "obs_med_s": float(np.median(obs) / 1000.0) if obs else float("nan"),
        "tgt_med_s": float(np.median(tgt) / 1000.0),
        "ks_stat": None, "ks_p": None,
    }
    if len(obs) >= 30:
        ks = stats.ks_2samp(obs, tgt)
        res["ks_stat"], res["ks_p"] = float(ks.statistic), float(ks.pvalue)
        _plot_overlay(np.asarray(obs), tgt, persona, outdir)
    else:
        res["note"] = f"too few gaps (n={len(obs)}) for a meaningful KS test"
    return res


def _plot_overlay(obs_ms, tgt_ms, persona, outdir):
    fig, ax = plt.subplots(figsize=(7, 4))
    lo = np.log1p(np.concatenate([obs_ms, tgt_ms]) * 1000.0)
    bins = np.linspace(lo.min(), lo.max(), 50)
    ax.hist(np.log1p(obs_ms * 1000.0), bins=bins, density=True, alpha=0.55,
            color="#4C72B0", label=f"observed inter-nav gap (n={len(obs_ms)})")
    ax.hist(np.log1p(tgt_ms * 1000.0), bins=bins, density=True, histtype="step",
            color="#C44E52", lw=2, label="target: waitBetweenActions mixture")
    ax.set_xlabel("log1p(inter-navigation gap in microseconds)")
    ax.set_ylabel("density")
    ax.set_title(f"{persona} — HTTP-level inter-navigation gap (Locust)")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(outdir, f"{persona}_actiongap_locust.png"), dpi=110)
    plt.close(fig)


def verdict(ks_p):
    if ks_p is None:
        return "n/a"
    return "✅ consistent (p>0.05)" if ks_p > 0.05 else "⚠️ deviates (p≤0.05)"


def render_report(results, args) -> str:
    L = []
    L.append("# HTTP-Level (per-request) Timing Comparison — Locust\n")
    L.append("Generated by `http_level_comparison.py`. Compares the Locust bot's "
             "ACTUAL inter-navigation gaps (from `nav_log.csv`, written by "
             "`request_logger.py` during the run) against its own "
             "`wait_between_actions` generative mixture, sampled directly from "
             "`locust_ids/timing_profile.py`.\n")
    L.append(f"- Log: `{args.log_path}`  |  Monte-Carlo target n = `{args.mc_n}`.\n")

    L.append("| Persona | sessions | navs/session (med, min–max) | gaps | "
             "excl. post-adj | excl. session-arrival | "
             "frac≥split obs | frac≥split target | median obs / target | "
             "KS stat | KS p | Verdict |")
    L.append("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in results:
        ks_stat = f"{r['ks_stat']:.4f}" if r["ks_stat"] is not None else "—"
        ks_p = f"{r['ks_p']:.4f}" if r["ks_p"] is not None else "—"
        L.append(f"| {r['persona']} | {r['n_sessions']} | "
                 f"{r['navs_med']} ({r['navs_min']}–{r['navs_max']}) | {r['n_gaps']} | "
                 f"{r['n_excl_post']} | {r['n_excl_session_start']} | "
                 f"{r['p_long_obs']:.3f} | {r['p_long_target']:.3f} | "
                 f"{r['obs_med_s']:.1f}s / {r['tgt_med_s']:.1f}s | "
                 f"{ks_stat} | {ks_p} | {verdict(r['ks_p'])} |")

    L.append("\n### Notes\n")
    L.append("- **frac≥split** is the fraction of gaps ≥ `active_min+idle_min` "
             "(minimum cycle length). Compare obs against the *target* column, "
             "not a bare parameter — `fwdWait`'s heavy right tail means "
             "non-cycle draws can also exceed the split.\n")
    L.append("- **excl. post-adj**: gaps adjacent to `/submit-contact` (POST) — "
             "typing-delay / submit-settle gaps, not `wait_between_actions` "
             "think-time (formfilling only).\n")
    L.append("- **excl. session-arrival**: gaps leading into a new session's "
             "first navigation (`is_session_start=1`, from `request_logger.py`). "
             "Locust loops the same greenlet straight into a new session "
             "(`wait_time=constant(0)`) instead of quitting and respawning like "
             "the Selenium bot, so this gap type doesn't exist in the reference "
             "model — applies to all three personas.\n")
    L.append("- KS is two-sample (`ks_2samp`) between observed gaps and the "
             "Monte-Carlo mixture. At large n even small real differences reject; "
             "read the p-value together with `<persona>_actiongap_locust.png`.\n")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description="HTTP-level (per-request) timing comparison for Locust.")
    ap.add_argument("--log-path", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "nav_log.csv"))
    ap.add_argument("--personas", default="browsing,searching,formfilling")
    ap.add_argument("--mc-n", type=int, default=200_000)
    ap.add_argument("--outdir", default=".")
    args = ap.parse_args()

    personas = [p.strip() for p in args.personas.split(",") if p.strip()]
    results = [analyze(p, args.log_path, args.mc_n, args.outdir) for p in personas]

    report = render_report(results, args)
    out_md = os.path.join(args.outdir, "http_level_comparison.md")
    with open(out_md, "w") as fh:
        fh.write(report)
    print(f"Report written: {out_md}")
    print("PNGs written to:", args.outdir)


if __name__ == "__main__":
    main()
