# Bias dashboard for NQ / YM / DXY / Gold

A local, offline macro-bias dashboard. No account, no server, no subscription.

## What it does

- Pulls FRED macro series and Yahoo front-month futures
- Classifies the growth/inflation regime into one of four quadrants
- Scores NQ, YM, DXY and gold against that regime
- Produces `dashboard.html` (phone-friendly), `dashboard.md`, and three charts
- Includes an event desk: the next three weeks of US releases with prior values,
  a surprise-versus-priced calculator, and a "what is priced" panel

## Files

| File | Purpose |
|---|---|
| `macro_dashboard.py` | builds everything |
| `event_engine.py` | release calendar, prior values, surprise scales |
| `build_html.py` | renders `dashboard.html` |
| `dashboard.html` | the dashboard, open this |
| `.github/workflows/update.yml` | free daily rebuild and hosting |
| `SETUP.md` | step-by-step hosting guide |

## Requirements

```
pip install pandas numpy matplotlib
```

Python 3.9 or newer.

## Run it

```
python3 macro_dashboard.py
```

Then open `dashboard.html` in any browser. Double-click works; no server needed.

### On your phone

From the folder containing `dashboard.html`:

```
python3 -m http.server 8000
```

Open `http://<your-laptop-ip>:8000/dashboard.html` on the phone, same Wi-Fi.

## Refresh

Rerun `python3 macro_dashboard.py`. Raw downloads are cached in `data/`, so a
refresh takes a few seconds. Delete the `data` folder to force a full re-pull.

## Reading the sheet

- **Regime**: the sign of the growth signal and of inflation relative to target.
  Four quadrants: goldilocks, reflation, stagflation, deflation.
- **Tilt**: which of the four instruments the regime favours. It is a relative
  ranking, not a forecast of direction.
- **Drives**: the actual numbers that move all four instruments. Watch the real
  yield first.
- **Concentration**: if NQ and gold are correlated above +0.4, long both is one
  trade, not two.
- **Does the map hold**: forward returns by regime, with the all-months row as
  the benchmark. Small buckets are marked.

## Known limits

- The growth signal uses hard data and lags market turns. In 2024-2026 it stayed
  negative while NQ rallied on AI capex and liquidity.
- Monthly readings are applied from the following month, approximating release
  dates. There is no intraday component.
- Futures are front-month continuous, so small roll gaps exist.
- This is a context tool for bias and position sizing. It is not an entry signal
  and it does not forecast event outcomes.

## On the event calculator

The calculator maps a surprise to an expected 2y move using a fixed bp-per-sigma
assumption, then to instrument moves using two different estimates: the textbook
response and the response actually measured over the last 250 sessions. They often
disagree. When they do, the market is not trading the textbook, and position size
should come down. The right-hand column is empty of information when a correlation
is near zero, which is itself the signal.
