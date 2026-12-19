"""Daily candlestick charts for SNDK and CRWV with the drive / 10:00 gap follow plans' positive, flat and negative periods shaded.
Reads drive_gap_combo.pkl (run drive_gap_combo.py first); daily candles built from the same split-adjusted SIP 5-min bars.
Periods start from the centered 21-session sum of the plan's daily P&L (> +$500 / < -$500) and are then relabelled by their
own P&L (beyond +/- max($300, $24 a session) = positive / negative, else flat); runs under 5 sessions join the one before.  A dropdown switches the shaded plan.  Writes <repo>/charts/sndk_crwv_pnl_periods_2025_2026.html
(plotly.js loaded from its CDN, so the page needs a network connection).
usage: pnl_period_chart.py [END]"""
import sys
from datetime import date, time
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

sys.path.insert(0, "/Users/victorhuang/work/alpha_tech_tracker")
from alpaca.data.enums import DataFeed
from alpha_tech_tracker.op_momentum_strategy.op_momentum_backtest import fetch_bars
import sndk_patterns as sp

END = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date(2026, 12, 17)
WINDOW, THRESH, MIN_RUN = 21, 500.0, 5
PLANS = {"handover": "Handover (one slot)", "gap": "10:00 gap follow", "drive": "09:35 drive", "sleeves": "Two trades"}
LINE = {"drive": "#257de0", "gap": "#f47230", "handover": "#00b894", "sleeves": "#f2a600"}  # categorical slots 1-4
SHADE = {"positive": "rgba(37,125,224,0.16)", "flat": "rgba(156,156,156,0.16)", "negative": "rgba(236,70,71,0.16)"}
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
def money(v, k=False):
    sign = "+" if v >= 0 else "−"
    return f"{sign}${abs(v) / 1000:.1f}k" if k else f"{sign}${abs(v):,.0f}"


OUT = Path("/Users/victorhuang/work/alpha_tech_tracker/charts/sndk_crwv_pnl_periods_2025_2026.html")  # plotly.js from CDN

r = pd.read_pickle(Path.cwd() / "drive_gap_combo.pkl")
bars = fetch_bars(["SNDK", "CRWV"], date(2025, 1, 1), END, source="alpaca", feed=DataFeed.SIP)


def daily(t):
    df = bars[t]
    df = df[(df.index.time >= time(9, 30)) & (df.index.time < time(16, 0))].copy()
    for day_, ratio in sp.SPLITS.get(t, []):
        pre = df.index.date < date.fromisoformat(day_)
        df.loc[pre, ["Open", "High", "Low", "Close"]] /= ratio
    g = df.groupby(df.index.date)
    d = pd.DataFrame({"Open": g.Open.first(), "High": g.High.max(), "Low": g.Low.min(), "Close": g.Close.last(), "n": g.size()})
    d = d[d.n >= 70]
    d.index = pd.to_datetime(d.index)
    d["ma50"] = d.Close.rolling(50).mean()
    d["adr_pct"] = ((d.High - d.Low).rolling(20).mean().shift(1) / d.Close.shift(1) * 100)
    return d


def periods(pnl):
    """Start from the centered 21-session sum's sign runs, then relabel each run by its own P&L (> max($300, $24 a session)
    positive, below minus that negative, else flat), join runs under 5 sessions to the one before, merge equal neighbours;
    repeat until stable, so every period's label matches its own P&L."""
    s = pnl.rolling(WINDOW, center=True, min_periods=WINDOW // 2 + 1).sum()
    lab = pd.Series(np.where(s > THRESH, "positive", np.where(s < -THRESH, "negative", "flat")), index=pnl.index)
    runs = [[g.index.min(), g.index.max()] for _, g in lab.groupby((lab != lab.shift()).cumsum())]

    def label(a, b):
        v, n = pnl[a:b].sum(), len(pnl[a:b])
        bar = max(300.0, THRESH / WINDOW * n)
        return "positive" if v > bar else "negative" if v < -bar else "flat"

    for _ in range(20):
        runs = [[a, b, label(a, b)] for a, b, *_ in runs]
        out = []
        for a, b, l in runs:
            if out and (len(pnl[a:b]) < MIN_RUN or out[-1][2] == l):
                out[-1][1] = b; out[-1][2] = label(out[-1][0], b)
            else:
                out.append([a, b, l])
        if len(out) > 1 and len(pnl[out[0][0]:out[0][1]]) < MIN_RUN:
            out[1][0] = out[0][0]; out.pop(0)
        if [r_[:2] for r_ in out] == [r_[:2] for r_ in runs]:
            break
        runs = out
    return pd.DataFrame([dict(label=label(a, b), start=a, end=b, sessions=len(pnl[a:b]), pnl=pnl[a:b].sum()) for a, b, *_ in out])


def figure(t):
    d = daily(t)
    x = r[r.ticker == t]
    pnl = {p: x[x.plan == p].set_index("day").pnl.sort_index() for p in PLANS}
    first = min(s.index.min() for s in pnl.values())
    d = d[d.index >= first - pd.Timedelta(days=5)]
    fig = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.04, row_heights=[0.56, 0.30, 0.14],
                        subplot_titles=(f"{t} daily candles (split-adjusted, log scale), MA50 dotted; shading = the selected plan's 21-session P&L",
                                        "Cumulative P&L, $10k a trade, 10 bps", "Average daily range, % (20 sessions)"))
    fig.add_trace(go.Candlestick(x=d.index, open=d.Open, high=d.High, low=d.Low, close=d.Close, name=t, showlegend=False,
                                 increasing=dict(line=dict(color=INK, width=1), fillcolor="#ffffff"),
                                 decreasing=dict(line=dict(color=INK2, width=1), fillcolor=INK2)), row=1, col=1)
    fig.add_trace(go.Scatter(x=d.index, y=d.ma50, name="MA50", line=dict(color=INK2, width=1.5, dash="dot"), showlegend=False,
                             hovertemplate="MA50 %{y:.2f}<extra></extra>"), row=1, col=1)
    for p, name in PLANS.items():
        c = pnl[p].cumsum()
        fig.add_trace(go.Scatter(x=c.index, y=c, name=name, line=dict(color=LINE[p], width=2), legendgroup=p,
                                 hovertemplate=f"{name}<br>%{{x|%Y-%m-%d}}: $%{{y:,.0f}}<extra></extra>"), row=2, col=1)
        fig.add_annotation(x=c.index[-1], y=c.iloc[-1], text=f" {name} {money(c.iloc[-1], k=True)}", showarrow=False, xanchor="left",
                           font=dict(size=11, color=INK), row=2, col=1)
    fig.add_trace(go.Scatter(x=d.index, y=d.adr_pct, name="daily range %", line=dict(color=INK2, width=1.5), showlegend=False,
                             hovertemplate="range %{y:.1f}%<extra></extra>"), row=3, col=1)
    fig.add_hline(y=5, line=dict(color=INK2, width=1, dash="dash"), row=3, col=1,
                  annotation_text="5% (watch level)", annotation_position="bottom left", annotation_font_size=10)
    for lab, col in SHADE.items():  # legend keys for the shading
        fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers", name=f"{lab} period",
                                 marker=dict(symbol="square", size=14, color=col.replace("0.16", "0.45"))), row=1, col=1)

    shapes, notes, tables = {}, {}, {}
    for p in PLANS:
        per = periods(pnl[p])
        tables[p] = per
        sh, an = [], []
        for _, row in per.iterrows():
            x0, x1 = row.start - pd.Timedelta(hours=14), row.end + pd.Timedelta(hours=14)
            sh.append(dict(type="rect", xref="x", yref="y domain", x0=x0, x1=x1, y0=0, y1=1, fillcolor=SHADE[row.label],
                           line=dict(width=0), layer="below"))
            if row.sessions >= 15:
                an.append(dict(x=row.start + (row.end - row.start) / 2, xref="x", yref="y domain", y=0.98, showarrow=False,
                               text=money(row.pnl, k=True), font=dict(size=10, color=INK)))
        shapes[p], notes[p] = sh, an
    base_notes = list(fig.layout.annotations)
    fig.update_layout(shapes=shapes["handover"] + [s for s in fig.layout.shapes], annotations=base_notes + notes["handover"])
    hline = [s for s in fig.layout.shapes if s.type == "line"]
    fig.update_layout(updatemenus=[dict(type="dropdown", x=0, xanchor="left", y=1.09, yanchor="bottom", showactive=True,
                                        buttons=[dict(label=f"Shade by: {name}", method="relayout",
                                                      args=[{"shapes": shapes[p] + hline, "annotations": base_notes + notes[p]}])
                                                 for p, name in PLANS.items()])],
                      height=900, template="plotly_white", font=dict(color=INK, size=12), hovermode="x",
                      margin=dict(l=60, r=190, t=110, b=40), legend=dict(orientation="h", y=1.09, x=0.35, yanchor="bottom"),
                      xaxis_rangeslider_visible=False)
    missing = pd.bdate_range(d.index.min(), d.index.max()).difference(d.index)
    fig.update_xaxes(rangebreaks=[dict(bounds=["sat", "mon"]), dict(values=list(missing))], gridcolor=GRID)
    fig.update_yaxes(gridcolor=GRID)
    fig.update_yaxes(type="log", row=1, col=1, title_text="price (log)", tickvals=[2, 3, 5, 10, 20, 30, 50, 75, 100, 150, 200, 300], minor=dict(showgrid=False))
    fig.update_yaxes(tickprefix="$", row=2, col=1)
    fig.update_yaxes(ticksuffix="%", row=3, col=1)
    return fig, tables, d


def table_html(t, tables, d):
    parts = []
    for p in ["handover", "gap"]:
        per = tables[p].copy()
        per["stock"] = [(d.Close[d.index <= b].iloc[-1] / d.Close[d.index < a].iloc[-1] - 1) * 100 if (d.index < a).any() else np.nan
                        for a, b in zip(per.start, per.end)]
        rows = "".join(f"<tr><td>{x.start:%Y-%m-%d}</td><td>{x.end:%Y-%m-%d}</td><td>{x.sessions}</td><td>{x.label}</td>"
                       f"<td class=n>{money(x.pnl)}</td><td class=n>{x.stock:+.0f}%</td></tr>" for x in per.itertuples())
        parts.append(f"<div class=tbl><h3>{t}: {PLANS[p]} periods</h3><table><tr><th>From</th><th>To</th><th>Sessions</th>"
                     f"<th>Period</th><th>Plan P&amp;L</th><th>{t} move</th></tr>{rows}</table></div>")
    return "<div class=tables>" + "".join(parts) + "</div>"


def main():
    html = []
    for i, t in enumerate(["SNDK", "CRWV"]):
        fig, tables, d = figure(t)
        html.append(fig.to_html(full_html=False, include_plotlyjs="cdn" if i == 0 else False))
        html.append(table_html(t, tables, d))
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>SNDK / CRWV drive + 10:00 gap follow: P&amp;L periods</title>
    <style>body{{font-family:-apple-system,Helvetica,Arial,sans-serif;color:{INK};background:#fff;margin:24px;max-width:1500px}}
    p{{color:{INK2};max-width:1100px}} .tables{{display:flex;gap:40px;flex-wrap:wrap;margin:0 0 48px 60px}}
    table{{border-collapse:collapse;font-size:13px}} th,td{{padding:3px 10px;border-bottom:1px solid {GRID};text-align:left}}
    td.n{{text-align:right;font-variant-numeric:tabular-nums}} h3{{font-size:14px;margin:8px 0}}</style></head><body>
    <h2>SNDK and CRWV: when the drive and the 10:00 gap follow made money</h2>
    <p>Shading marks each plan's positive, flat and negative stretches. Stretches start from a centered 21-session sum of its daily
    P&amp;L (above +$500, below −$500, or in between); each stretch is then labelled by its own P&amp;L: positive or negative beyond
    ± the larger of $300 and $24 a session, flat in between. Runs under 5 sessions join the one before. Use the dropdown above each chart to shade by another
    plan; labels show each period's P&amp;L for periods of 15+ sessions. $10k a trade, 10 bps round trip, {r.day.min():%Y-%m-%d} to
    {r.day.max():%Y-%m-%d}. Hindsight labels: the shading describes the past, it is not a signal.</p>
    {''.join(html)}</body></html>""")
    print(OUT)
    for t in ["SNDK", "CRWV"]:
        _, tables, _ = figure(t)
        for p in ["handover", "gap"]:
            print(f"\n{t} {p}\n", tables[p].assign(pnl=tables[p].pnl.round(0)).to_string(index=False))


if __name__ == "__main__":
    main()
