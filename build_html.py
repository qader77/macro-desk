#!/usr/bin/env python3
"""Render dashboard_data.json into a single mobile-friendly dashboard.html."""
import json
import os
import sys
from datetime import date

TILT = {"++": ("▲▲", "up"), "+": ("▲", "up"), "0/+": ("◆", "flat"),
        "−": ("▼", "down"), "−−": ("▼▼", "down")}
BADGE = {"goldilocks": "GLD", "reflation": "RFL", "stagflation": "STG", "deflation": "DEF"}


def esc(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def fmt(v, unit=""):
    if v is None:
        return "n/a"
    if unit == "$":
        return f"{v:,.0f}"
    if isinstance(v, float):
        return f"{v:,.2f}{unit}"
    return f"{v}{unit}"


def signed(v, unit=""):
    if v is None:
        return "n/a"
    cls = "up" if v > 0 else "down" if v < 0 else "flat"
    if unit == "%":
        txt = f"{v:+.2f}pp"
    elif unit == "$":
        txt = f"{v:+,.0f}"
    else:
        txt = f"{v:+.2f}"
    return f'<span class="{cls}">{txt}</span>'


def build(data_path, outdir):
    with open(data_path) as f:
        d = json.load(f)

    age = (date.today() - date.fromisoformat(d["as_of"])).days
    stale = ""
    if age > 4:
        stale = f'<div class="stale">Data is {age} days old. Rerun the script.</div>'

    cards = ""
    for k in ["NQ", "YM", "DXY", "GOLD"]:
        sym, cls = TILT[d["tilt"][k]]
        cards += (f'<div class="bias {cls}"><div class="sym">{k}</div>'
                  f'<div class="arrow">{sym}</div></div>')

    rows = ""
    for x in d["drives"]:
        u = x["unit"]
        rows += (f'<tr><td>{esc(x["name"])}</td><td class="num">{fmt(x["last"], u)}</td>'
                 f'<td class="num">{signed(x["d1"], u)}</td>'
                 f'<td class="num">{signed(x["d3"], u)}</td></tr>')

    pairs = [("NQ-GOLD", "NQ–Gold"), ("NQ-DXY", "NQ–DXY"), ("GOLD-DXY", "Gold–DXY"),
             ("NQ-YM", "NQ–YM")]
    crows = ""
    for key, label in pairs:
        crows += (f'<tr><td>{label}</td><td class="num">{d["corr60"][key]:+.2f}</td>'
                  f'<td class="num">{d["corr250"][key]:+.2f}</td></tr>')

    frows = (f'<tr class="all"><td>all months</td><td class="num">{d["fwd_n"]}</td>'
             + "".join(f'<td class="num">{d["fwd_all"][k]:+.1f}%</td>' for k in ["NQ", "YM", "GOLD", "DXY"])
             + "</tr>")
    for r in d["fwd"]:
        mark = "*" if r["n"] < 10 else ""
        frows += (f'<tr><td>{r["regime"]}</td><td class="num">{r["n"]}{mark}</td>'
                  + "".join(f'<td class="num">{r[k]:+.1f}%</td>' for k in ["NQ", "YM", "GOLD", "DXY"])
                  + "</tr>")

    flips = "".join(f"<li>{esc(x)}</li>" for x in d["flip"])

    # ---- events
    erows = ""
    for i, e in enumerate(d["events"]):
        dots = "●" * e["impact"] + "○" * (3 - e["impact"])
        prior = fmt(e["prior"], e["unit"]) if e["prior"] is not None else "n/a"
        erows += (f'<tr data-i="{i}">'
                  f'<td class="dcol">{e["weekday"]} {e["date"][5:]}</td>'
                  f'<td>{esc(e["name"])} <span class="tm">{e["time"]}</span></td>'
                  f'<td class="dots i{e["impact"]}">{dots}</td>'
                  f'<td class="num">{prior}</td>'
                  f'<td><input class="cons" type="number" step="any" data-k="cons-{e["date"]}-{e["key"]}" '
                  f'placeholder="—" inputmode="decimal"></td></tr>')

    p = d["priced"]
    if p["y2_3m"] > 0.35:
        read = (f"The 2y is already up {p['y2_3m']:.2f}pp in three months. A hawkish surprise has "
                f"less room to run than it did in September.")
    elif p["y2_3m"] > 0.15:
        read = (f"The 2y is up {p['y2_3m']:.2f}pp in three months. Some tightening is priced, "
                f"most of it is not.")
    elif p["y2_3m"] < -0.15:
        read = (f"The 2y is down {abs(p['y2_3m']):.2f}pp in three months. Easing is partly priced, "
                f"so a soft print may not fall much further.")
    else:
        read = (f"The 2y is roughly flat over three months. Very little policy move is priced, "
                f"so the reaction function is free to surprise.")

    html = TEMPLATE
    for k, v in {
        "__AS_OF__": d["as_of"], "__GENERATED__": d["generated"],
        "__REGIME_LABEL__": d["regime_label"], "__BADGE__": BADGE.get(d["regime"], "?"),
        "__GROWTH__": f'{d["growth"]:+.2f}', "__INFL__": f'{d["infl"]:+.2f}',
        "__DAYS__": str(d["days"]), "__MONTH__": d["last_month"],
        "__CARDS__": cards, "__ROWS__": rows, "__CROWS__": crows,
        "__FROWS__": frows, "__FLIPS__": flips, "__STALE__": stale,
        "__DAYKEY__": d["as_of"], "__EVENTS__": erows,
        "__P_Y2__": f'{p["y2"]:.2f}%', "__P_Y2C__": f'{p["y2_3m"]:+.2f}pp',
        "__P_BE__": f'{p["be5"]:.2f}%', "__P_BEC__": f'{p["be5_3m"]:+.2f}pp',
        "__P_REAL__": f'{p["real"]:.2f}%', "__P_REALC__": f'{p["real_3m"]:+.2f}pp',
        "__P_VIX__": f'{p["vix"]:.1f}', "__READ__": read,
        "__EV_JSON__": json.dumps(d["events"]),
        "__REL_JSON__": json.dumps(d["releases"]),
        "__BET_JSON__": json.dumps(d["betas"]),
    }.items():
        html = html.replace(k, v)

    out = os.path.join(outdir, "dashboard.html")
    with open(out, "w") as f:
        f.write(html)
    return out


TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#1E3A5F">
<title>Bias dashboard</title>
<style>
  :root{--paper:#F7F4EE;--card:#FFFFFF;--ink:#1B2430;--muted:#64748B;
    --line:#E4E0D8;--navy:#1E3A5F;--rust:#C85A32;--teal:#2E6F5E;}
  *{box-sizing:border-box}
  body{margin:0;background:var(--paper);color:var(--ink);
       font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Inter,Roboto,sans-serif;
       line-height:1.45;-webkit-text-size-adjust:100%}
  .wrap{max-width:880px;margin:0 auto;padding:20px 16px 56px}
  header{display:flex;justify-content:space-between;align-items:flex-start;gap:12px;
         padding-bottom:14px;border-bottom:1px solid var(--line)}
  h1{font-size:19px;margin:0;color:var(--navy);letter-spacing:-0.01em}
  .sub{font-size:12px;color:var(--muted);margin-top:3px}
  .badge{background:var(--navy);color:#fff;border-radius:999px;padding:5px 11px;
         font-size:11px;font-weight:600;letter-spacing:.06em;white-space:nowrap}
  .stale{background:#FBEAE5;color:#8C3A1F;border:1px solid #EFC7B8;border-radius:8px;
         padding:9px 12px;font-size:13px;margin-top:14px}
  h2{font-size:12px;text-transform:uppercase;letter-spacing:.1em;color:var(--muted);
     margin:28px 0 10px;font-weight:600}
  .regime{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px}
  .regime .name{font-size:17px;font-weight:600;color:var(--navy)}
  .regime .meta{font-size:13px;color:var(--muted);margin-top:4px}
  .biasgrid{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-top:12px}
  .bias{background:var(--paper);border-radius:10px;padding:10px 8px;text-align:center}
  .bias .sym{font-size:11px;letter-spacing:.08em;color:var(--muted);font-weight:600}
  .bias .arrow{font-size:19px;margin-top:2px;line-height:1.1}
  .bias.up .arrow{color:var(--teal)} .bias.down .arrow{color:var(--rust)}
  .bias.flat .arrow{color:var(--muted)}
  table{width:100%;border-collapse:collapse;background:var(--card);border-radius:12px;
        overflow:hidden;font-size:13.5px;border:1px solid var(--line)}
  th{font-size:10.5px;text-transform:uppercase;letter-spacing:.07em;color:var(--muted);
     text-align:left;font-weight:600;padding:9px 12px;background:#FBFAF7;
     border-bottom:1px solid var(--line)}
  td{padding:9px 12px;border-bottom:1px solid #F0EDE6}
  tr:last-child td{border-bottom:none}
  td.num{text-align:right;font-variant-numeric:tabular-nums}
  th.num{text-align:right}
  .up{color:var(--teal)} .down{color:var(--rust)} .flat{color:var(--muted)}
  tr.all td{font-weight:600;background:#FBFAF7;color:var(--navy)}
  img{width:100%;border-radius:12px;border:1px solid var(--line);display:block;background:#fff}
  .note{font-size:12.5px;color:var(--muted);margin:-2px 0 10px}
  ul.flip{margin:0;padding-left:18px;font-size:13.5px;color:var(--ink)}
  ul.flip li{margin:5px 0}
  .event{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px}
  .check{display:flex;gap:10px;align-items:flex-start;padding:8px 0;
         border-bottom:1px dashed #EEEAE2;font-size:13.5px;cursor:pointer}
  .check:last-of-type{border-bottom:none}
  .check input{margin-top:3px;accent-color:var(--navy);width:16px;height:16px;flex:none}
  .check.done span{text-decoration:line-through;color:var(--muted)}
  textarea{width:100%;min-height:92px;border:1px solid var(--line);border-radius:10px;
           padding:10px;font:inherit;font-size:13.5px;background:var(--paper);
           color:var(--ink);resize:vertical}
  .sm{font-size:12.5px;color:var(--muted)}
  footer{margin-top:34px;padding-top:14px;border-top:1px solid var(--line);
         font-size:11.5px;color:var(--muted)}
  /* calendar */
  .cal td{padding:8px 10px;font-size:13px}
  .cal .dcol{white-space:nowrap;color:var(--muted);font-variant-numeric:tabular-nums}
  .cal .tm{color:var(--muted);font-size:11px;margin-left:4px}
  .cal .dots{letter-spacing:1px;font-size:10px;white-space:nowrap}
  .cal .dots.i3{color:var(--rust)} .cal .dots.i2{color:#B8860B} .cal .dots.i1{color:#A7B0BC}
  .cal input.cons{width:64px;border:1px solid var(--line);border-radius:6px;padding:4px 6px;
     font:inherit;font-size:13px;text-align:right;background:var(--paper);color:var(--ink)}
  /* calculator */
  .calc{margin-top:12px;background:var(--card);border:1px solid var(--line);
        border-radius:14px;padding:14px}
  .calc .row{display:grid;grid-template-columns:1fr 1fr;gap:10px}
  label.f{display:block;font-size:11px;text-transform:uppercase;letter-spacing:.07em;
          color:var(--muted);font-weight:600;margin-bottom:4px}
  select,input.n{border:1px solid var(--line);border-radius:8px;padding:9px 10px;
     font:inherit;font-size:14px;background:var(--paper);color:var(--ink);width:100%}
  .out{margin-top:14px;border-top:1px solid var(--line);padding-top:12px}
  .sigma{font-size:13.5px;margin-bottom:8px}
  .sigma b{font-size:15px}
  .rt{width:100%;border-collapse:collapse;font-size:13px}
  .rt th,.rt td{padding:7px 8px;border-bottom:1px solid #F0EDE6}
  .rt td.num,.rt th.num{text-align:right;font-variant-numeric:tabular-nums}
  .leg{font-size:11.5px;color:var(--muted);margin-top:8px;line-height:1.5}
  .pills{display:grid;grid-template-columns:repeat(2,1fr);gap:8px;margin-bottom:10px}
  .pill{background:var(--paper);border-radius:10px;padding:10px}
  .pill .k{font-size:10.5px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted)}
  .pill .v{font-size:16px;font-weight:600;font-variant-numeric:tabular-nums}
  .pill .c{font-size:12px}
  .whatif{font-size:13px;color:var(--ink);margin-top:10px;padding:10px;
          background:#FBFAF7;border-radius:8px;border-left:3px solid var(--navy)}
  @media (min-width:620px){.biasgrid{grid-template-columns:repeat(4,1fr)}}
  @media print{body{background:#fff}.wrap{max-width:100%}textarea{display:none}}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>Bias dashboard</h1>
      <div class="sub">NQ · YM · DXY · Gold &nbsp;|&nbsp; data as of __AS_OF__</div>
    </div>
    <div class="badge">__BADGE__</div>
  </header>
  __STALE__

  <h2>Regime</h2>
  <div class="regime">
    <div class="name">__REGIME_LABEL__</div>
    <div class="meta">growth __GROWTH__ &nbsp;·&nbsp; inflation __INFL__ pp vs target
      &nbsp;·&nbsp; __DAYS__ days in quadrant</div>
    <div class="biasgrid">__CARDS__</div>
  </div>

  <h2>Event desk</h2>
  <div class="event">
    <div class="sm" style="margin-bottom:8px">Next three weeks. Prior values come from the
      official data; enter your consensus in the last column. Dates for CPI, PCE, retail sales
      and PPI are generated from publication rules and are approximate. Confirm against the
      official calendar.</div>
    <div style="overflow-x:auto">
    <table class="cal">
      <thead><tr><th>Date</th><th>Release</th><th>Impact</th><th class="num">Prior</th>
        <th class="num">Cons.</th></tr></thead>
      <tbody>__EVENTS__</tbody>
    </table>
    </div>
  </div>

  <h2>Surprise vs priced</h2>
  <div class="calc">
    <div class="row">
      <div><label class="f" for="rel">Release</label>
        <select id="rel"></select></div>
      <div><label class="f" for="cons">Consensus</label>
        <input id="cons" class="n" type="number" step="any" inputmode="decimal" placeholder="e.g. 0.3"></div>
    </div>
    <div class="row" style="margin-top:10px">
      <div><label class="f" for="act">Actual (or your scenario)</label>
        <input id="act" class="n" type="number" step="any" inputmode="decimal" placeholder="e.g. 0.4"></div>
      <div><label class="f" for="prior2">Prior</label>
        <input id="prior2" class="n" type="text" readonly></div>
    </div>

    <div class="out" id="out" style="display:none">
      <div class="sigma" id="sigmatext"></div>
      <table class="rt">
        <thead><tr><th>Instrument</th><th class="num">Theory</th><th class="num">Last 250d</th></tr></thead>
        <tbody id="rt"></tbody>
      </table>
      <div class="leg" id="leg"></div>
    </div>
    <div class="leg">Theory is the textbook response to a hawkish repricing. The right column is
      what actually happened over the last year, estimated from daily data. Where they disagree,
      the market is not trading the textbook, and size should come down.</div>
  </div>

  <h2>What is priced</h2>
  <div class="event">
    <div class="pills">
      <div class="pill"><div class="k">2y yield</div><div class="v">__P_Y2__</div>
        <div class="c">3m __P_Y2C__</div></div>
      <div class="pill"><div class="k">10y real yield</div><div class="v">__P_REAL__</div>
        <div class="c">3m __P_REALC__</div></div>
      <div class="pill"><div class="k">10y breakeven</div><div class="v">__P_BE__</div>
        <div class="c">3m __P_BEC__</div></div>
      <div class="pill"><div class="k">VIX</div><div class="v">__P_VIX__</div>
        <div class="c">level</div></div>
    </div>
    <div class="whatif">__READ__</div>
  </div>

  <h2>Drives</h2>
  <table>
    <thead><tr><th>Series</th><th class="num">Latest</th><th class="num">1m</th>
      <th class="num">3m</th></tr></thead>
    <tbody>__ROWS__</tbody>
  </table>
  <div class="note">Changes are in the series' own units. Real yield and dollar moves drive all four instruments.</div>

  <h2>Concentration</h2>
  <table>
    <thead><tr><th>Pair</th><th class="num">60d</th><th class="num">250d</th></tr></thead>
    <tbody>__CROWS__</tbody>
  </table>
  <div class="note">Above +0.4 on NQ–Gold means long both is one position. Below −0.4 on NQ–DXY means
    long NQ plus short DXY is a single rate bet.</div>

  <h2>Regime history</h2>
  <img src="regime_timeline.png" alt="Regime history">
  <div class="note">Monthly readings applied from the following month. Shading is the quadrant.</div>

  <h2>Does the map hold</h2>
  <table>
    <thead><tr><th>Regime</th><th class="num">n</th><th class="num">NQ</th>
      <th class="num">YM</th><th class="num">Gold</th><th class="num">DXY</th></tr></thead>
    <tbody>__FROWS__</tbody>
  </table>
  <div class="note">Mean forward 1-month return since 2021. Compare with the all-months row.
    * fewer than 10 months.</div>

  <h2>What flips the call</h2>
  <ul class="flip">__FLIPS__</ul>

  <h2>Pre-event checklist</h2>
  <div class="event">
    <label class="check"><input type="checkbox" data-k="c1"><span>Consensus and whisper number written down</span></label>
    <label class="check"><input type="checkbox" data-k="c2"><span>Previous print and its revision checked</span></label>
    <label class="check"><input type="checkbox" data-k="c3"><span>What is priced, stated in one line</span></label>
    <label class="check"><input type="checkbox" data-k="c4"><span>Positioning checked for crowding</span></label>
    <label class="check"><input type="checkbox" data-k="c5"><span>Invalidation level set before the number</span></label>
    <div class="sm" style="margin:14px 0 6px;font-weight:600;color:var(--navy)">Plan for today</div>
    <textarea id="plan" placeholder="Instrument, direction, level, size, and what would make you wrong."></textarea>
  </div>

  <footer>
    Generated __GENERATED__ from FRED and Yahoo front-month futures. Regime is a monthly
    backdrop; events trade the surprise against what is priced. Consensus inputs and your plan
    stay in this browser only. Rerun macro_dashboard.py to refresh.
  </footer>
</div>
<script>
var EV = __EV_JSON__;
var REL = __REL_JSON__;
var BET = __BET_JSON__;
(function(){
  var key = "iris-plan-__DAYKEY__";
  var plan = document.getElementById("plan");
  var saved = JSON.parse(localStorage.getItem(key) || "{}");
  if (saved.plan) plan.value = saved.plan;
  function save(){ localStorage.setItem(key, JSON.stringify(saved)); }
  plan.addEventListener("input", function(){ saved.plan = plan.value; save(); });
  document.querySelectorAll("input[type=checkbox]").forEach(function(cb){
    var k = cb.getAttribute("data-k");
    if (saved[k]) { cb.checked = true; cb.closest(".check").classList.add("done"); }
    cb.addEventListener("change", function(){
      saved[k] = cb.checked;
      cb.closest(".check").classList.toggle("done", cb.checked);
      save();
    });
  });

  // consensus inputs persist per event
  document.querySelectorAll("input.cons").forEach(function(inp){
    var k = inp.getAttribute("data-k");
    if (saved[k] !== undefined && saved[k] !== "") inp.value = saved[k];
    inp.addEventListener("input", function(){ saved[k] = inp.value; save(); });
  });

  // calculator
  var relSel = document.getElementById("rel");
  var seen = {};
  EV.forEach(function(e){
    if (!REL[e.key] || seen[e.key]) return;
    seen[e.key] = true;
    var o = document.createElement("option");
    o.value = e.key; o.textContent = e.name;
    relSel.appendChild(o);
  });
  var cons = document.getElementById("cons"),
      act = document.getElementById("act"),
      prior2 = document.getElementById("prior2"),
      out = document.getElementById("out");

  function currentEvent(){
    for (var i=0;i<EV.length;i++) if (EV[i].key === relSel.value) return EV[i];
    return null;
  }
  function loadRelease(){
    var e = currentEvent(); if (!e) return;
    prior2.value = (e.prior === null ? "n/a" : e.prior + (e.unit === "%" ? "%" : " " + e.unit));
    var savedKey = "cons-" + e.date + "-" + e.key;
    cons.value = saved[savedKey] || "";
    compute();
  }
  function shell(n){ return '<span class="' + (n>0?'up':n<0?'down':'flat') + '">' +
      (n>0?'+':'') + n.toFixed(2) + '%</span>'; }

  function compute(){
    var e = currentEvent();
    if (!e) return;
    var c = parseFloat(cons.value), a = parseFloat(act.value);
    if (isNaN(c) || isNaN(a)) { out.style.display = "none"; return; }
    var rel = REL[e.key];
    var surprise = a - c;
    var z = surprise / rel.scale;
    var ymove = z * rel.bp_per_sigma;
    var verdict = Math.abs(z) < 0.5 ? "in line with consensus"
                : Math.abs(z) < 1 ? "a modest surprise"
                : Math.abs(z) < 2 ? "a large surprise" : "an extreme surprise";
    var dir = surprise > 0 ? "above" : "below";
    document.getElementById("sigmatext").innerHTML =
      "Actual <b>" + a + (e.unit === "%" ? "%" : " " + e.unit) + "</b> vs consensus <b>" +
      c + (e.unit === "%" ? "%" : " " + e.unit) + "</b> is " + dir + " by <b>" +
      surprise.toFixed(2) + (e.unit === "%" ? "pp" : " " + e.unit) + "</b>, " + verdict +
      " (" + z.toFixed(1) + "σ). Assuming " + rel.bp_per_sigma +
      "bp of 2y move per sigma, that implies <b>" + (ymove>0?"+":"") + ymove.toFixed(0) +
      "bp</b> on the 2y.";
    var body = "";
    ["NQ","YM","GOLD","DXY"].forEach(function(k){
      var t = BET.theory[k] * ymove / 10;
      var em = BET.emp[k] * ymove / 10;
      body += "<tr><td>" + k + "</td><td class='num'>" + shell(t) +
              "</td><td class='num'>" + shell(em) + "</td></tr>";
    });
    document.getElementById("rt").innerHTML = body;
    var weakest = ["NQ","YM","GOLD","DXY"].filter(function(k){
      return Math.abs(BET.corr[k]) < 0.15;
    });
    var msg = "Last-250d correlation with the 2y: " +
      ["NQ","YM","GOLD","DXY"].map(function(k){ return k + " " + BET.corr[k].toFixed(2); }).join(", ") + ".";
    if (weakest.length) msg += " " + weakest.join(" and ") +
      " show almost no stable link to rates right now, so treat those rows as theory only.";
    document.getElementById("leg").textContent = msg;
    out.style.display = "block";
  }

  relSel.addEventListener("change", loadRelease);
  cons.addEventListener("input", compute);
  act.addEventListener("input", compute);

  // clicking a calendar row loads that release
  document.querySelectorAll("table.cal tbody tr").forEach(function(tr){
    tr.style.cursor = "pointer";
    tr.addEventListener("click", function(ev){
      if (ev.target.tagName === "INPUT") return;
      var e = EV[parseInt(tr.getAttribute("data-i"),10)];
      relSel.value = e.key;
      loadRelease();
      document.getElementById("rel").scrollIntoView({behavior:"smooth", block:"center"});
    });
  });

  if (relSel.options.length) loadRelease();
})();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    p = sys.argv[1] if len(sys.argv) > 1 else "dashboard_data.json"
    print(build(p, os.path.dirname(os.path.abspath(p))))
