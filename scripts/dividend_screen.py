"""長期保有向けの配当株を東証プライムから絞り込む(一回限りの調査用)。"""
import os, sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from concurrent.futures import ThreadPoolExecutor
import pandas as pd, yfinance as yf
from common.market_data import get_equities_master, _get_paginated

m = [r for r in get_equities_master() if r.get("MktNm") == "プライム" and r["Code"].endswith("0")]
info = {r["Code"][:4] + ".T": r for r in m}
T = sorted(info)
P, A, V = {}, {}, {}
for i in range(0, len(T), 250):
    d = yf.download(T[i:i + 250], period="13y", progress=False, auto_adjust=False, actions=True, threads=True)
    for t in T[i:i + 250]:
        if t in d["Close"]:
            c = d["Close"][t].dropna()
            if len(c) > 200:
                P[t] = c; A[t] = d["Dividends"][t].fillna(0); V[t] = (d["Close"][t] * d["Volume"][t]).tail(20).mean()
print("prices", len(P), "last", max(c.index[-1] for c in P.values()).date())
rows = []
for t, c in P.items():
    # 12〜11月で1年と数える(3・9月決算も12月決算も1年に2回分が入る)
    y = [A[t][(A[t].index > f"{e-1}-11-30") & (A[t].index <= f"{e}-11-30")].sum() for e in range(2015, 2027)]
    if len(c) < 2600 or V[t] < 3e8 or y[-1] <= 0:
        continue
    cuts = sum(b < a * 0.99 for a, b in zip(y, y[1:]))
    rows.append(dict(t=t, px=c.iloc[-1], yld=y[-1] / c.iloc[-1], cuts=cuts, g10=(y[-1] / y[1]) ** .1 - 1 if y[1] > 0 else None,
                     g5=(y[-1] / y[6]) ** .2 - 1 if y[6] > 0 else None, dd=(c / c.cummax() - 1).min(), ytd=c.iloc[-1] / c.loc[:"2026-01-05"].iloc[-1] - 1,
                     hist=" ".join(f"{v:.1f}" for v in y)))
df = pd.DataFrame(rows)
print("対象", len(df), "| 利回り3%以上", (df.yld >= .03).sum(), "| うち減配なし", ((df.yld >= .03) & (df.cuts == 0)).sum(), "| 利回り中央値", f"{df.yld.median():.2%}")
s = df[(df.yld >= .027) & (df.cuts == 0)].copy()

def fin(t):
    try:
        i = yf.Ticker(t).info or {}
    except Exception:
        i = {}
    out = {k: i.get(k) for k in ("payoutRatio", "returnOnEquity", "trailingPE", "priceToBook", "marketCap", "dividendRate", "dividendYield")}
    return out
with ThreadPoolExecutor(6) as ex:
    F = dict(zip(s.t, ex.map(fin, s.t)))
first = True
f = lambda v: None if v in (None, "") else float(v)
for _, r in s.sort_values("yld", ascending=False).iterrows():
    a = info[r.t]; q = {}
    try:
        L = _get_paginated("/fins/summary", {"code": a["Code"]})
        if first: print("KEYS", list(L[-1])); first = False
        for x in L:
            for k, v in x.items():
                if v not in (None, "") and k in ("DiscDate", "CurPerType", "CurPerEn", "EPS", "FEPS", "NxFEPS", "DivAnn", "FDivAnn", "NxFDivAnn", "EqAR", "NP", "FNP", "CFO"): q[k] = v
        fy = [(x["CurPerEn"][:7], x.get("EPS"), x.get("DivAnn"), x.get("CFO")) for x in L if x.get("CurPerType") == "FY" and x.get("EPS")][-3:]
    except Exception as e:
        fy = repr(e)
    g = lambda v: "-" if v is None or pd.isna(v) else f"{v:+.0%}"
    print(f"\n{r.t} {a['CoName']} [{a.get('S33Nm') or a.get('S17Nm')}] {r.px:,.0f}円 実績利回り{r.yld:.2%} 増配率10年{g(r.g10)}/5年{g(r.g5)} 最大下落{r.dd:.0%} 年初来{r.ytd:+.0%}")
    print("  配当", r.hist); print("  yf", {k: (round(v, 3) if v else v) for k, v in F[r.t].items()}); print("  JQ", q); print("  FY", fy)
