#!/usr/bin/env python3
"""
Macro regime dashboard for NQ / YM / DXY / Gold.

Pulls FRED macro series + Yahoo front-month futures, classifies the
growth/inflation regime, and writes:
  - dashboard.md
  - dashboard_panel.png
  - regime_timeline.png
  - correlation_panel.png

Run:  python3 macro_dashboard.py
Data cached in ./data so reruns are cheap.
"""
import io
import json
import os
import time
import urllib.parse
import urllib.request
from datetime import datetime

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
os.makedirs(DATA, exist_ok=True)

NAVY, RUST, TEAL, SLATE = "#1E3A5F", "#C85A32", "#2E6F5E", "#64748B"
UA_FRED = {"User-Agent": "curl/8.5.0"}
UA_YAHOO = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64)"}

# ---------------------------------------------------------------- fetching
def _get(url, headers, tries=4, pause=2.0):
    last = None
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read().decode("utf-8", "replace")
        except Exception as e:          # noqa: BLE001
            last = e
            time.sleep(pause * (k + 1))
    raise RuntimeError(f"fetch failed: {url} :: {last}")


def fred(sid, refresh=False):
    path = os.path.join(DATA, f"{sid}.csv")
    if refresh or not os.path.exists(path):
        txt = _get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={sid}", UA_FRED)
        with open(path, "w") as f:
            f.write(txt)
    df = pd.read_csv(path)
    df.columns = ["date", "value"]
    df["date"] = pd.to_datetime(df["date"])
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    return df.dropna().set_index("date")["value"].sort_index()


def yahoo(sym, refresh=False):
    key = sym.replace("=", "_").replace("^", "idx_").replace("-", "_").replace(".", "_")
    path = os.path.join(DATA, f"px_{key}.json")
    if refresh or not os.path.exists(path):
        q = urllib.parse.quote(sym)
        txt = _get(f"https://query1.finance.yahoo.com/v8/finance/chart/{q}?range=6y&interval=1d", UA_YAHOO)
        with open(path, "w") as f:
            f.write(txt)
    with open(path) as f:
        js = json.load(f)
    res = js["chart"]["result"][0]
    ts = res["timestamp"]
    close = res["indicators"]["quote"][0]["close"]
    s = pd.Series(close, index=pd.to_datetime(ts, unit="s").normalize())
    s = s[~s.index.duplicated(keep="last")].dropna()
    return s.sort_index()


# ---------------------------------------------------------------- helpers
def ann3(s):
    """3-month annualised % change of a monthly index."""
    return ((s / s.shift(3)) ** 4 - 1) * 100


def yoy(s):
    return (s / s.shift(12) - 1) * 100


def roll_z(s, w=60):
    m = s.rolling(w, min_periods=max(12, w // 2)).mean()
    sd = s.rolling(w, min_periods=max(12, w // 2)).std()
    return (s - m) / sd


def shade(ax, labels, colors):
    """Shade contiguous regime segments."""
    lab = labels.dropna()
    if lab.empty:
        return
    start, prev = lab.index[0], lab.iloc[0]
    for d, v in lab.items():
        if v != prev:
            ax.axvspan(start, d, color=colors[prev], alpha=0.13, lw=0)
            start, prev = d, v
    ax.axvspan(start, lab.index[-1], color=colors[prev], alpha=0.13, lw=0)


# ---------------------------------------------------------------- load
print("fetching…")
P = {}
for name, sym in [("NQ", "NQ=F"), ("YM", "YM=F"), ("GOLD", "GC=F"), ("DXY", "DX-Y.NYB")]:
    P[name] = yahoo(sym)
    time.sleep(1.5)

M = {}
for sid in ["DFII10", "DGS10", "DGS2", "T10YIE", "T5YIFR", "T10Y2Y",
            "VIXCLS", "DTWEXBGS", "DFEDTARU"]:
    M[sid] = fred(sid)

# monthly
pce = fred("PCEPILFE")
cpi = fred("CPIAUCSL")
unr = fred("UNRATE")
pay = fred("PAYEMS")
ind = fred("INDPRO")
sent = fred("UMCSENT")

# ---------------------------------------------------------------- signals
# Index on the PCE release calendar. A month-start label is shifted forward one
# month so a value is only used once it is roughly public (no look-ahead in the
# shaded history).
idx = pce.index
monthly = pd.DataFrame(index=idx)
monthly["core_pce_3m"] = ann3(pce)
monthly["core_pce_yoy"] = yoy(pce)
monthly["cpi_3m"] = ann3(cpi)
monthly["cpi_yoy"] = yoy(cpi)
monthly["unrate_chg3"] = unr.reindex(idx, method="ffill") - unr.reindex(idx, method="ffill").shift(3)
monthly["payroll_3m"] = pay.reindex(idx, method="ffill").diff().rolling(3).mean()
monthly["indpro_3m"] = ann3(ind.reindex(idx, method="ffill"))
_s = sent.reindex(idx, method="ffill")
monthly["sent_chg3"] = _s - _s.shift(3)
monthly["be5y5y"] = M["T5YIFR"].resample("MS").mean().reindex(idx, method="ffill")
monthly = monthly[monthly.index >= pd.Timestamp("1995-01-01")]

growth_comp = pd.DataFrame({
    "u": -roll_z(monthly["unrate_chg3"]),
    "ip": roll_z(monthly["indpro_3m"]),
    "sent": roll_z(monthly["sent_chg3"]),
    "pay": roll_z(monthly["payroll_3m"]),
})
# Inflation is scored in percentage points above target rather than z-scores:
# z-scores over a window containing 2022 make 3.6% core PCE look ordinary.
infl_comp = pd.DataFrame({
    "pce": monthly["core_pce_3m"] - 2.5,
    "cpi": monthly["cpi_3m"] - 2.5,
    "be": monthly["be5y5y"] - 2.3,
})
monthly["growth"] = growth_comp.mean(axis=1)
monthly["infl"] = infl_comp.mean(axis=1)
monthly["regime"] = np.select(
    [(monthly.growth >= 0) & (monthly.infl < 0),
     (monthly.growth >= 0) & (monthly.infl >= 0),
     (monthly.growth < 0) & (monthly.infl >= 0)],
    ["goldilocks", "reflation", "stagflation"], default="deflation")
monthly.loc[monthly.growth.isna() | monthly.infl.isna(), "regime"] = None
gz_last = growth_comp.dropna().iloc[-1].copy()
iz_last = infl_comp.dropna().iloc[-1].copy()
last_idx = monthly.dropna(subset=["growth", "infl"]).index[-1]
# shift labels forward one month to approximate publication date
monthly.index = monthly.index + pd.offsets.MonthBegin(1)

# daily frame
daily = pd.DataFrame(index=P["NQ"].index.union(P["YM"].index)
                     .union(P["GOLD"].index).union(P["DXY"].index)).sort_index()
for k, v in P.items():
    daily[k] = v.reindex(daily.index)
for sid in ["DFII10", "DGS10", "DGS2", "T10YIE", "T10Y2Y", "VIXCLS", "DTWEXBGS"]:
    daily[sid] = M[sid].reindex(daily.index).ffill()
for c in ["growth", "infl", "regime"]:
    daily[c] = monthly[c].reindex(daily.index, method="ffill")

daily = daily[daily[["NQ", "GOLD", "DXY"]].notna().all(axis=1)]
daily = daily[daily.index >= "2020-01-01"]

last = daily.dropna(subset=["DFII10"]).index[-1]
cur = daily.loc[last]
regime_now = cur["regime"]
ret = daily[["NQ", "YM", "GOLD", "DXY"]].pct_change()

# days in current regime
lab = daily["regime"].dropna()
if len(lab):
    prev_diff = lab[lab != lab.iloc[-1]]
    start = prev_diff.index[-1] if len(prev_diff) else lab.index[0]
    regime_days = (lab.index[-1] - start).days
else:
    regime_days = 0

# ---------------------------------------------------------------- plots
plt.rcParams.update({
    "figure.facecolor": "white", "axes.facecolor": "white",
    "axes.edgecolor": "#D8DEE6", "axes.labelcolor": "#26313F",
    "text.color": "#1B2430", "xtick.color": SLATE, "ytick.color": SLATE,
    "axes.grid": True, "grid.color": "#EDF1F5", "grid.linewidth": 0.7,
    "font.size": 9, "axes.titlesize": 10,
})

# --- panel 1
fig, axs = plt.subplots(2, 3, figsize=(13.5, 7.2))
w = daily.loc["2021-01-01":]
panels = [
    (axs[0, 0], w["DFII10"], "10y real yield (TIPS, %)", NAVY),
    (axs[0, 1], w["T10Y2Y"], "2s10s curve (pp)", TEAL),
    (axs[0, 2], w["VIXCLS"], "VIX", RUST),
    (axs[1, 0], w["DXY"], "Dollar index (DXY)", SLATE),
    (axs[1, 1], w["GOLD"], "Gold (front month, $)", "#B8860B"),
    (axs[1, 2], (w["NQ"] / w["NQ"].iloc[0] * 100), "NQ vs YM (rebased 100)", NAVY),
]
for i, (ax, s, title, col) in enumerate(panels):
    ax.plot(s.index, s, color=col, lw=1.4)
    ax.set_title(title, loc="left")
    ax.axhline(0, color="#B9C2CE", lw=0.8) if "curve" in title else None
    v = s.dropna().iloc[-1]
    ax.annotate(f"{v:,.2f}", xy=(s.index[-1], v), xytext=(4, 0),
                textcoords="offset points", fontsize=8.5, color=col, va="center")
    ax.margins(x=0.06)
axs[1, 2].plot(w["YM"] / w["YM"].iloc[0] * 100, color=RUST, lw=1.4, label="YM")
axs[1, 2].legend(["NQ", "YM"], frameon=False, fontsize=8, loc="lower right")
for ax in axs.ravel():
    ax.spines[["top", "right"]].set_visible(False)
fig.suptitle("Macro dashboard: the four numbers that drive your book",
             x=0.01, ha="left", fontsize=12, color=NAVY)
fig.tight_layout(rect=[0, 0, 1, 0.96])
fig.savefig(os.path.join(HERE, "dashboard_panel.png"), dpi=220)
plt.close(fig)

# --- panel 2 regime timeline
fig, (a1, a2) = plt.subplots(2, 1, figsize=(13.5, 8.0), height_ratios=[1, 1.1],
                             sharex=True)
colors = {"goldilocks": "#2E6F5E", "reflation": "#C85A32",
          "stagflation": "#8C6239", "deflation": "#1E3A5F"}
r = daily.loc["2021-01-01":]
shade(a1, r["regime"], colors)
a1.plot(r.index, r["growth"], color=NAVY, lw=1.6)
a1.plot(r.index, r["infl"], color=RUST, lw=1.6)
a1.axhline(0, color="#98A2B3", lw=1, ls="--")
a1.set_ylabel("z-score")
a1.set_title("Regime signals (shaded = quadrant)", loc="left")
g_end = r["growth"].dropna().iloc[-1]
i_end = r["infl"].dropna().iloc[-1]
a1.annotate("growth", xy=(r.index[-1], g_end), xytext=(5, 0), textcoords="offset points",
            color=NAVY, fontsize=8.5, va="center")
a1.annotate("inflation", xy=(r.index[-1], i_end), xytext=(5, 0), textcoords="offset points",
            color=RUST, fontsize=8.5, va="center")
a1.margins(x=0.02)
a1.spines[["top", "right"]].set_visible(False)

norm = (r[["NQ", "GOLD", "DXY", "YM"]] / r[["NQ", "GOLD", "DXY", "YM"]].iloc[0]) * 100
shade(a2, r["regime"], colors)
for c, col in [("NQ", NAVY), ("YM", RUST), ("GOLD", "#B8860B"), ("DXY", SLATE)]:
    a2.plot(norm.index, norm[c], color=col, lw=1.4, label=c)
a2.set_title("Same window, rebased to 100", loc="left")
a2.set_ylabel("index (start = 100)")
a2.legend(frameon=False, fontsize=8, ncol=4, loc="upper left")
a2.spines[["top", "right"]].set_visible(False)
handles = [Patch(color=c, alpha=0.55, label=k) for k, c in colors.items()]
fig.legend(handles=handles, frameon=False, fontsize=8, ncol=4,
           loc="lower center", bbox_to_anchor=(0.5, -0.01))
fig.suptitle("Regime history and what it meant for your four instruments",
             x=0.01, ha="left", fontsize=12, color=NAVY)
fig.tight_layout(rect=[0, 0.035, 1, 0.965])
fig.savefig(os.path.join(HERE, "regime_timeline.png"), dpi=220)
plt.close(fig)

# --- panel 3 correlations
fig, (a1, a2) = plt.subplots(1, 2, figsize=(13.5, 5.0), width_ratios=[1.35, 1])
pairs = [("NQ", "GOLD"), ("NQ", "DXY"), ("GOLD", "DXY"), ("NQ", "YM")]
for (x, y), col in zip(pairs, [NAVY, RUST, TEAL, "#B8860B"]):
    s = ret[x].rolling(60).corr(ret[y]).dropna()
    s = s[s.index >= "2021-06-01"]
    a1.plot(s.index, s, color=col, lw=1.3, label=f"{x}–{y}")
a1.axhline(0, color="#98A2B3", lw=0.9)
a1.set_title("60-day rolling correlation of daily returns", loc="left")
a1.set_ylim(-1, 1)
a1.legend(frameon=False, fontsize=8, ncol=2, loc="lower left")
a1.spines[["top", "right"]].set_visible(False)

cm60 = ret.tail(60).corr()
im = a2.imshow(cm60.values, cmap="RdBu_r", vmin=-1, vmax=1)
a2.set_xticks(range(len(cm60)))
a2.set_xticklabels(cm60.columns)
a2.set_yticks(range(len(cm60)))
a2.set_yticklabels(cm60.index)
for i in range(len(cm60)):
    for j in range(len(cm60)):
        a2.text(j, i, f"{cm60.values[i, j]:.2f}", ha="center", va="center",
                fontsize=9, color="white" if abs(cm60.values[i, j]) > 0.55 else "#1B2430")
a2.set_title("Last 60 days", loc="left")
a2.grid(False)
fig.colorbar(im, ax=a2, fraction=0.046, pad=0.04)
fig.tight_layout()
fig.savefig(os.path.join(HERE, "correlation_panel.png"), dpi=220)
plt.close(fig)

# ---------------------------------------------------------------- md sheet
tilt = {
    "goldilocks": {"NQ": "++", "YM": "+", "DXY": "−", "GOLD": "0/+"},
    "reflation":  {"NQ": "+",  "YM": "++", "DXY": "+", "GOLD": "+"},
    "stagflation": {"NQ": "−−", "YM": "−−", "DXY": "+", "GOLD": "++"},
    "deflation":  {"NQ": "−",  "YM": "−",  "DXY": "++", "GOLD": "+ then − then +"},
}
names = {"goldilocks": "Goldilocks (growth up, inflation down)",
         "reflation": "Reflation (growth up, inflation up)",
         "stagflation": "Stagflation (growth down, inflation up)",
         "deflation": "Deflation shock (growth down, inflation down)"}


def f(x, d=2):
    return "n/a" if pd.isna(x) else f"{x:.{d}f}"


def pct(x, d=1):
    return "n/a" if pd.isna(x) else f"{x:+.{d}f}%"


sig_vals = monthly.iloc[-1]
cm250 = ret.tail(250).corr()

# forward 1-month return by regime (indicative, small samples)
mret = daily[["NQ", "YM", "GOLD", "DXY"]].resample("ME").last().pct_change().shift(-1)
mreg = daily["regime"].resample("ME").last()
fwd = mret.join(mreg.rename("reg")).dropna()
fwd = fwd[fwd.index >= "2021-01-01"]
by_reg = fwd.groupby("reg")[["NQ", "YM", "GOLD", "DXY"]].mean() * 100
by_n = fwd.groupby("reg").size()

lines = []
lines.append(f"# Macro regime sheet: NQ / YM / DXY / Gold")
lines.append("")
lines.append(f"*Prices through {last.date()} · macro series through their latest release · generated {datetime.now():%Y-%m-%d %H:%M}*")
lines.append("")
lines.append("## Regime call")
lines.append("")
lines.append(f"**{names.get(regime_now, 'unclassified')}** · growth signal {f(cur['growth'])} · "
             f"inflation signal {f(cur['infl'])} · in this quadrant {regime_days} days")
lines.append("")
lines.append("| Instrument | Tilt |")
lines.append("|---|---|")
for k in ["NQ", "YM", "DXY", "GOLD"]:
    lines.append(f"| {k} | {tilt[regime_now][k]} |")
lines.append("")
lines.append("## State of the drives")
lines.append("")
lines.append("| Series | Latest | 1m change | 3m change |")
lines.append("|---|---|---|---|")
for sid, nm, dp in [("DFII10", "10y real yield (%)", 2), ("DGS2", "2y nominal (%)", 2),
                    ("DGS10", "10y nominal (%)", 2), ("T10Y2Y", "2s10s (pp)", 2),
                    ("T10YIE", "10y breakeven (%)", 2), ("VIXCLS", "VIX", 1),
                    ("DXY", "DXY", 2), ("GOLD", "Gold ($)", 0), ("NQ", "Nasdaq-100 ($)", 0)]:
    s = daily[sid].dropna()
    if len(s) < 70:
        continue
    d1 = s.iloc[-1] - s.iloc[-22]
    d3 = s.iloc[-1] - s.iloc[-64]
    lines.append(f"| {nm} | {f(s.iloc[-1], dp)} | {f(d1, dp)} | {f(d3, dp)} |")
lines.append("")
lines.append("## Growth and inflation inputs")
lines.append("")
lines.append(f"*Latest reading month: {last_idx:%B %Y}. Growth inputs are z-scores against their own trailing 5 years; inflation inputs are percentage points above a 2.5% core target (2.3% for the 5y5y).*")
lines.append("")
lines.append("| Input | Latest | score | Feeds |")
lines.append("|---|---|---|---|")
for c, nm, zk, grp in [
        ("unrate_chg3", "Unemployment, 3m change", ("u", 1), "growth"),
        ("payroll_3m", "Payrolls, 3m avg (k)", ("pay", 1), "growth"),
        ("indpro_3m", "Industrial production, 3m ann.", ("ip", 1), "growth"),
        ("sent_chg3", "Sentiment, 3m change", ("sent", 1), "growth"),
        ("core_pce_3m", "Core PCE, 3m ann.", ("pce", 1), "inflation"),
        ("cpi_3m", "CPI, 3m ann.", ("cpi", 1), "inflation"),
        ("be5y5y", "5y5y breakeven", ("be", 1), "inflation")]:
    v = monthly[c].dropna().iloc[-1]
    key, sign = zk
    z = gz_last[key] if key in gz_last.index else iz_last[key]
    lines.append(f"| {nm} | {f(v)} | {f(sign * z)} | {grp} |")
lines.append("")
lines.append(f"*Core PCE YoY latest: {f(monthly['core_pce_yoy'].dropna().iloc[-1])}% · "
             f"CPI YoY latest: {f(monthly['cpi_yoy'].dropna().iloc[-1])}%*")
lines.append("")
lines.append("## Concentration check")
lines.append("")
lines.append("| Pair | 60d | 250d |")
lines.append("|---|---|---|")
for x, y in [("NQ", "GOLD"), ("NQ", "DXY"), ("GOLD", "DXY"), ("NQ", "YM")]:
    lines.append(f"| {x}–{y} | {f(cm60.loc[x, y])} | {f(cm250.loc[x, y])} |")
lines.append("")
notes = []
cg, cd = cm60.loc["NQ", "GOLD"], cm60.loc["NQ", "DXY"]
if cg > 0.35:
    notes.append(f"NQ and gold are moving together (60d {cg:+.2f}), so long NQ plus long gold "
                 "is closer to one position than two.")
if cd < -0.35:
    notes.append(f"NQ and DXY are inversely linked (60d {cd:+.2f}); a long-NQ, short-DXY book "
                 "is a single rate-differential bet.")
elif cd > 0.35:
    notes.append(f"NQ and DXY are rising together (60d {cd:+.2f}). The dollar is trading as a "
                 "growth currency here, which usually means US exceptionalism rather than a safe-haven bid.")
if not notes:
    notes.append("Correlations sit inside the normal band; the four instruments are not currently "
                 "behaving as a single macro bet.")
lines.append("> " + " ".join(notes))
lines.append("")
lines.append("## Does the map hold?")
lines.append("")
lines.append("Mean forward 1-month return by regime, 2021 to now. Compare each row with the "
             "all-months row beneath it: in a sample that is mostly one long bull market, the "
             "unconditional drift dominates, and the tilt shows up in the difference. Buckets with "
             "n below 10 are noise and marked with an asterisk.")
lines.append("")
lines.append("| Regime | n | NQ | YM | GOLD | DXY |")
lines.append("|---|---|---|---|---|---|")
mean_row = fwd[["NQ", "YM", "GOLD", "DXY"]].mean() * 100
lines.append(f"| **all months** | {len(fwd)} | {pct(mean_row['NQ'])} | {pct(mean_row['YM'])} | "
             f"{pct(mean_row['GOLD'])} | {pct(mean_row['DXY'])} |")
for rg in ["goldilocks", "reflation", "stagflation", "deflation"]:
    if rg in by_reg.index:
        r_ = by_reg.loc[rg]
        n_ = int(by_n.loc[rg])
        mark = "*" if n_ < 10 else ""
        lines.append(f"| {rg} | {n_}{mark} | {pct(r_['NQ'])} | {pct(r_['YM'])} | "
                     f"{pct(r_['GOLD'])} | {pct(r_['DXY'])} |")
lines.append("")
lines.append("## What would flip the call")
lines.append("")
if regime_now == "goldilocks":
    lines.append("- Growth signal below zero: a jump in unemployment or industrial production rolling over.")
    lines.append("- Inflation signal above zero: core PCE 3m annualised holding above ~2.5%.")
elif regime_now == "reflation":
    lines.append("- Growth signal below zero: payrolls 3m average turning negative or sentiment collapsing.")
    lines.append("- Inflation signal below zero: core PCE 3m annualised falling back under ~2%.")
elif regime_now == "stagflation":
    lines.append("- Inflation signal below zero: breakevens and core PCE 3m annualised falling together.")
    lines.append("- Growth signal above zero: unemployment stabilising and industrial production re-accelerating.")
else:
    lines.append("- Growth signal above zero: payrolls and sentiment inflecting up.")
    lines.append("- Inflation signal above zero: breakevens rising with core PCE.")
lines.append("")
lines.append("## The limit that matters")
lines.append("")
share_neg = float((daily.loc["2024-01-01":, "growth"] < 0).mean())
nqs = daily["NQ"].dropna().loc["2024-01-01":]
lines.append(f"The growth leg is built from hard data: unemployment, payrolls, industrial output, "
             f"sentiment. Since 2024 it has been negative {share_neg:.0%} of the time while NQ "
             f"returned {nqs.iloc[-1] / nqs.iloc[0] - 1:+.0%}. That gap is the framework working as "
             f"designed and still being wrong about your main instrument: index returns in this "
             f"period came from AI capex and liquidity, not from the broad real economy. Treat the "
             f"regime as a description of the backdrop and as a filter on which of the four to "
             f"favour, never as a forecast for NQ.")
lines.append("")
lines.append("---")
lines.append("")
lines.append(f"*Method: the growth signal is the mean of rolling 5-year z-scores of four monthly "
             f"inputs; the inflation signal is the mean distance of three inflation measures from "
             f"target (2.5% core, 2.3% five-year-forward). Regime = sign of the two signals. Monthly readings are "
             f"applied from the month after the reference month, approximating publication. "
             f"Daily prices are front-month futures from Yahoo; roll gaps are small but present. "
             f"Latest core PCE reference month: {last_idx:%b %Y}. This is a bias tool, not an "
             f"entry signal.*")

with open(os.path.join(HERE, "dashboard.md"), "w") as fh:
    fh.write("\n".join(lines))

# ---------------------------------------------------------------- data out
cm60d = {f"{x}-{y}": round(float(cm60.loc[x, y]), 2)
         for x, y in [("NQ", "GOLD"), ("NQ", "DXY"), ("GOLD", "DXY"), ("NQ", "YM")]}
cm250d = {k: round(float(cm250.loc[k.split("-")[0], k.split("-")[1]]), 2) for k in cm60d}

drives = []
for sid, nm, unit, dp in [("DFII10", "10y real yield", "%", 2), ("DGS2", "2y nominal", "%", 2),
                          ("DGS10", "10y nominal", "%", 2), ("T10Y2Y", "2s10s", "pp", 2),
                          ("T10YIE", "10y breakeven", "%", 2), ("VIXCLS", "VIX", "", 1),
                          ("DXY", "Dollar index", "", 2), ("GOLD", "Gold", "$", 0),
                          ("NQ", "Nasdaq-100", "$", 0)]:
    ss = daily[sid].dropna()
    if len(ss) < 70:
        continue
    drives.append({
        "name": nm, "unit": unit, "last": round(float(ss.iloc[-1]), dp),
        "d1": round(float(ss.iloc[-1] - ss.iloc[-22]), dp),
        "d3": round(float(ss.iloc[-1] - ss.iloc[-64]), dp),
        "asof": str(ss.index[-1].date()),
    })

fwd_rows = []
for rg in ["reflation", "stagflation", "goldilocks", "deflation"]:
    if rg in by_reg.index:
        fwd_rows.append({
            "regime": rg, "n": int(by_n.loc[rg]),
            **{k: round(float(by_reg.loc[rg, k]), 2) for k in ["NQ", "YM", "GOLD", "DXY"]},
        })


# --- yield sensitivities (last 250 sessions) and event calendar
_d2 = daily["DGS2"].diff() * 100  # bp
_b = pd.DataFrame({"d2": _d2}).join(ret).dropna().tail(250)
BETA_EMP, BETA_CORR = {}, {}
for _c in ["NQ", "YM", "GOLD", "DXY"]:
    _x, _y = _b["d2"].values, _b[_c].values
    BETA_EMP[_c] = round(float(np.polyfit(_x, _y, 1)[0] * 10 * 100), 2)   # % per 10bp
    BETA_CORR[_c] = round(float(np.corrcoef(_x, _y)[0, 1]), 2)
BETA_THEORY = {"NQ": -1.0, "YM": -0.6, "GOLD": -0.8, "DXY": 0.6}

import event_engine
EV = event_engine.build()

D = {
    "as_of": str(last.date()),
    "generated": datetime.now().strftime("%Y-%m-%d %H:%M"),
    "regime": regime_now,
    "regime_label": names.get(regime_now, "unclassified"),
    "growth": round(float(cur["growth"]), 2),
    "infl": round(float(cur["infl"]), 2),
    "days": int(regime_days),
    "last_month": last_idx.strftime("%B %Y"),
    "tilt": tilt[regime_now],
    "drives": drives,
    "corr60": cm60d, "corr250": cm250d,
    "fwd": fwd_rows,
    "fwd_all": {k: round(float(fwd[k].mean() * 100), 2) for k in ["NQ", "YM", "GOLD", "DXY"]},
    "fwd_n": int(len(fwd)),
    "betas": {"window": 250, "emp": BETA_EMP, "corr": BETA_CORR, "theory": BETA_THEORY},
    "events": EV["events"],
    "releases": EV["releases"],
    "priced": {
        "y2": round(float(cur["DGS2"]), 2),
        "y2_1m": round(float(cur["DGS2"] - daily["DGS2"].dropna().iloc[-22]), 2),
        "y2_3m": round(float(cur["DGS2"] - daily["DGS2"].dropna().iloc[-64]), 2),
        "be5": round(float(cur["T10YIE"]), 2),
        "be5_3m": round(float(daily["T10YIE"].dropna().iloc[-1] - daily["T10YIE"].dropna().iloc[-64]), 2),
        "vix": round(float(cur["VIXCLS"]), 1),
        "real": round(float(cur["DFII10"]), 2),
        "real_3m": round(float(daily["DFII10"].dropna().iloc[-1] - daily["DFII10"].dropna().iloc[-64]), 2),
    },
    "flip": [
        "Inflation signal back under zero: breakevens and core PCE falling together",
        "Growth signal back above zero: unemployment stabilising, industrial output re-accelerating",
    ],
}
with open(os.path.join(HERE, "dashboard_data.json"), "w") as fh:
    json.dump(D, fh, indent=2)

print(json.dumps({k: D[k] for k in ["as_of", "regime", "growth", "infl", "days"]}, indent=2))

import build_html
build_html.build(os.path.join(HERE, "dashboard_data.json"), HERE)
print("wrote dashboard.md, dashboard.html, and 3 charts")
