# Macro regime sheet: NQ / YM / DXY / Gold

*Prices through 2026-12-07 · macro series through their latest release · generated 2026-12-07 19:14*

## Regime call

**Stagflation (growth down, inflation up)** · growth signal -0.40 · inflation signal 1.45 · in this quadrant 68 days

| Instrument | Tilt |
|---|---|
| NQ | −− |
| YM | −− |
| DXY | + |
| GOLD | ++ |

## State of the drives

| Series | Latest | 1m change | 3m change |
|---|---|---|---|
| 10y real yield (%) | 2.95 | 0.35 | 0.52 |
| 2y nominal (%) | 4.86 | 0.40 | 0.47 |
| 10y nominal (%) | 5.08 | 0.24 | 0.28 |
| 2s10s (pp) | 0.22 | -0.16 | -0.19 |
| 10y breakeven (%) | 2.11 | -0.13 | -0.26 |
| VIX | 21.7 | -6.5 | 6.0 |
| DXY | 104.60 | 3.05 | 5.76 |
| Gold ($) | 3788 | -325 | -651 |
| Nasdaq-100 ($) | 26495 | -257 | -3044 |

## Growth and inflation inputs

*Latest reading month: October 2026. Growth inputs are z-scores against their own trailing 5 years; inflation inputs are percentage points above a 2.5% core target (2.3% for the 5y5y).*

| Input | Latest | score | Feeds |
|---|---|---|---|
| Unemployment, 3m change | 0.00 | -0.14 | growth |
| Payrolls, 3m avg (k) | 111.00 | -0.44 | growth |
| Industrial production, 3m ann. | 0.13 | -0.23 | growth |
| Sentiment, 3m change | -7.20 | -0.79 | growth |
| Core PCE, 3m ann. | 3.63 | 1.13 | inflation |
| CPI, 3m ann. | 5.72 | 3.22 | inflation |
| 5y5y breakeven | 2.30 | -0.00 | inflation |

*Core PCE YoY latest: 3.26% · CPI YoY latest: 4.08%*

## Concentration check

| Pair | 60d | 250d |
|---|---|---|
| NQ–GOLD | 0.46 | 0.33 |
| NQ–DXY | 0.24 | -0.15 |
| GOLD–DXY | -0.08 | -0.35 |
| NQ–YM | 0.71 | 0.67 |

> NQ and gold are moving together (60d +0.46), so long NQ plus long gold is closer to one position than two.

## Does the map hold?

Mean forward 1-month return by regime, 2021 to now. Compare each row with the all-months row beneath it: in a sample that is mostly one long bull market, the unconditional drift dominates, and the tilt shows up in the difference. Buckets with n below 10 are noise and marked with an asterisk.

| Regime | n | NQ | YM | GOLD | DXY |
|---|---|---|---|---|---|
| **all months** | 71 | +1.2% | +0.8% | +1.1% | +0.2% |
| goldilocks | 4* | +0.5% | +0.8% | -4.9% | +0.9% |
| reflation | 32 | +1.4% | +0.6% | +1.7% | -0.0% |
| stagflation | 29 | +0.7% | +0.8% | +1.3% | +0.4% |
| deflation | 6* | +2.8% | +2.4% | +1.6% | +0.4% |

## What would flip the call

- Inflation signal below zero: breakevens and core PCE 3m annualised falling together.
- Growth signal above zero: unemployment stabilising and industrial production re-accelerating.

## The limit that matters

The growth leg is built from hard data: unemployment, payrolls, industrial output, sentiment. Since 2024 it has been negative 66% of the time while NQ returned +58%. That gap is the framework working as designed and still being wrong about your main instrument: index returns in this period came from AI capex and liquidity, not from the broad real economy. Treat the regime as a description of the backdrop and as a filter on which of the four to favour, never as a forecast for NQ.

---

*Method: the growth signal is the mean of rolling 5-year z-scores of four monthly inputs; the inflation signal is the mean distance of three inflation measures from target (2.5% core, 2.3% five-year-forward). Regime = sign of the two signals. Monthly readings are applied from the month after the reference month, approximating publication. Daily prices are front-month futures from Yahoo; roll gaps are small but present. Latest core PCE reference month: Oct 2026. This is a bias tool, not an entry signal.*