#!/usr/bin/env python3
"""Release calendar, prior values and surprise scales for US macro events.

Dates for non-FOMC releases are generated from BLS/BEA publication rules and are
APPROXIMATE. Always confirm against the official calendar. FOMC dates are taken
from the Federal Reserve's published 2027 schedule.
"""
import os
import urllib.request
from datetime import date, timedelta

import pandas as pd

_FRED_UA = {"User-Agent": "curl/8.5.0"}


def _ensure(series):
    """Return the cached CSV path for a FRED series, downloading it if needed."""
    os.makedirs("data", exist_ok=True)
    path = f"data/{series}.csv"
    if not os.path.exists(path):
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series}"
        req = urllib.request.Request(url, headers=_FRED_UA)
        with urllib.request.urlopen(req, timeout=30) as r:
            with open(path, "wb") as f:
                f.write(r.read())
    return path

# --- release definitions -------------------------------------------------
# series, transform, unit, typical surprise scale (robust sigma), impact rank,
# and the 2y-yield response per 1-sigma surprise in bp (practitioner range).
RELEASES = {
    "CPI":      dict(series="CPIAUCSL", kind="mom", unit="%", scale=0.20, impact=3,
                     bp_per_sigma=7, time="08:30", name="CPI"),
    "Core CPI": dict(series="CPILFESL", kind="mom", unit="%", scale=0.13, impact=3,
                     bp_per_sigma=8, time="08:30", name="Core CPI"),
    "NFP":      dict(series="PAYEMS", kind="diff", unit="k", scale=157, impact=3,
                     bp_per_sigma=6, time="08:30", name="Nonfarm payrolls"),
    "Core PCE": dict(series="PCEPILFE", kind="mom", unit="%", scale=0.14, impact=2,
                     bp_per_sigma=6, time="08:30", name="Core PCE"),
    "Retail sales": dict(series="RSAFS", kind="mom", unit="%", scale=0.85, impact=2,
                         bp_per_sigma=4, time="08:30", name="Retail sales"),
    "PPI":      dict(series="PPIFIS", kind="mom", unit="%", scale=0.36, impact=1,
                     bp_per_sigma=2, time="08:30", name="PPI"),
    "Jobless claims": dict(series="ICSA", kind="level", unit="k", scale=11, impact=1,
                           bp_per_sigma=2, time="08:30", name="Initial claims"),
    "GDP":      dict(series="A191RL1Q225SBEA", kind="level", unit="%", scale=1.1, impact=2,
                     bp_per_sigma=4, time="08:30", name="GDP (advance)"),
}

# FOMC 2027 decision dates, announced by the Federal Reserve (Nov 2026 revision).
FOMC_2027 = [
    ("2027-01-27", "January FOMC"), ("2027-03-17", "March FOMC"),
    ("2027-04-28", "April FOMC"), ("2027-06-09", "June FOMC"),
    ("2027-07-28", "July FOMC"), ("2027-09-15", "September FOMC"),
    ("2027-11-17", "November FOMC"),
]
# Oct 26-27 2027 is a strategy-only session with no rate decision, so it is omitted.


def _is_holiday(d):
    y, m = d.year, d.month
    fixed = {date(y, 1, 1), date(y, 7, 4), date(y, 11, 11), date(y, 12, 25),
             date(y, 6, 19)}
    floating = {
        _nth_weekday(y, 1, 0, 3), _nth_weekday(y, 2, 0, 3),
        _nth_weekday(y, 9, 0, 1), _nth_weekday(y, 10, 0, 2),
        _nth_weekday(y, 11, 3, 4),
    }
    if m == 5:
        floating.add(_last_weekday(y, 5, 0))
    return d in fixed or d in floating


def _prev_bd(d):
    while d.weekday() >= 5 or _is_holiday(d):
        d -= timedelta(days=1)
    return d


def _nth_weekday(year, month, weekday, n):
    d = date(year, month, 1)
    while d.weekday() != weekday:
        d += timedelta(days=1)
    return d + timedelta(days=7 * (n - 1))


def _last_weekday(year, month, weekday):
    d = date(year, month, 1) + timedelta(days=31)
    d = d.replace(day=1) - timedelta(days=1)
    while d.weekday() != weekday:
        d -= timedelta(days=1)
    return d


def release_dates(start, end):
    """Approximate publication dates between start and end (inclusive)."""
    out = []
    d = date(start.year, start.month, 1)
    while d <= end:
        y, m = d.year, d.month
        cand = [
            ("NFP", _nth_weekday(y, m, 4, 1), "08:30", 3, "first Friday"),
            ("CPI", _nth_weekday(y, m, 1, 2), "08:30", 3, "second Tuesday"),
            ("Core CPI", _nth_weekday(y, m, 1, 2), "08:30", 3, "second Tuesday"),
            ("PPI", _nth_weekday(y, m, 3, 2), "08:30", 1, "second Thursday"),
            ("Retail sales", _nth_weekday(y, m, 1, 3), "08:30", 2, "third Tuesday"),
            ("Core PCE", _last_weekday(y, m, 4), "08:30", 2, "last Friday"),
        ]
        # first Friday rule: skip 1 Jan type holidays by requiring day >= 3
        nfp = _nth_weekday(y, m, 4, 1)
        if nfp.day < 3:
            cand[0] = ("NFP", nfp + timedelta(days=7), "08:30", 3, "first Friday")
        if m in (1, 4, 7, 10):
            cand.append(("GDP", _last_weekday(y, m, 3), "08:30", 2, "last Thursday"))
        for name, dt, tm, imp, why in cand:
            dt = _prev_bd(dt)
            if start <= dt <= end:
                out.append((name, dt, tm, imp, why))
        d = (d + timedelta(days=32)).replace(day=1)

    # weekly claims, Thursdays
    d = start
    while d <= end:
        if d.weekday() == 3:
            out.append(("Jobless claims", d, "08:30", 1, "weekly Thursday"))
        d += timedelta(days=1)

    for iso, label in FOMC_2027:
        dt = date.fromisoformat(iso)
        if start <= dt <= end:
            out.append(("FOMC", dt, "14:00", 3, "confirmed by the Fed"))

    out.sort(key=lambda x: (x[1], x[2]))
    return out


def prior_values():
    """Latest published reading for each release, from the cached FRED files."""
    vals = {}
    for name, spec in RELEASES.items():
        try:
            df = pd.read_csv(_ensure(spec["series"]))
            df.columns = ["date", "v"]
            df["v"] = pd.to_numeric(df["v"], errors="coerce")
            s = df.set_index(pd.to_datetime(df["date"]))["v"].dropna().sort_index()
            if spec["kind"] == "mom":
                x = (s.pct_change() * 100).dropna()
            elif spec["kind"] == "diff":
                x = s.diff().dropna()
            elif spec["series"] == "ICSA":
                x = s / 1000.0
            else:
                x = s
            vals[name] = round(float(x.iloc[-1]), 2)
        except Exception:
            vals[name] = None
    return vals


def build(horizon_days=21):
    today = date.today()
    end = today + timedelta(days=horizon_days)
    priors = prior_values()
    events = []
    for name, dt, tm, imp, why in release_dates(today, end):
        spec = RELEASES.get(name)
        events.append({
            "name": spec["name"] if spec else name,
            "key": name,
            "date": dt.isoformat(),
            "weekday": dt.strftime("%a"),
            "time": tm,
            "impact": imp,
            "why": why,
            "unit": spec["unit"] if spec else "",
            "scale": spec["scale"] if spec else None,
            "bp_per_sigma": spec["bp_per_sigma"] if spec else None,
            "prior": priors.get(name),
        })
    return {
        "generated": today.isoformat(),
        "events": events,
        "releases": {k: {kk: v[kk] for kk in ("unit", "scale", "bp_per_sigma")}
                     for k, v in RELEASES.items()},
    }


if __name__ == "__main__":
    import json
    print(json.dumps(build(), indent=2)[:3000])
