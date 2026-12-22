"""年末に下げて年明けに上げる傾向を東証プライムで集計する(一回限りの調査用)。"""
import os, sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np, pandas as pd, yfinance as yf
from common.market_data import get_equities_master

m = [r for r in get_equities_master() if "プライム" in str(r)]
names = {r["Code"][:4] + ".T": r["CoName"] for r in m if r["Code"].endswith("0")}
T = sorted(names)
print("prime", len(T))
C, V = [], []
for i in range(0, len(T), 250):
    d = yf.download(T[i:i + 250], period="13y", progress=False, auto_adjust=True, threads=True)
    C.append(d["Close"]); V.append((d["Close"] * d["Volume"]).tail(20).mean())
C = pd.concat(C, axis=1).sort_index(); V = pd.concat(V)
C = C[C.notna().sum(axis=1) > 300]
print("data", C.shape, C.index[0].date(), C.index[-1].date())
at = lambda d: C.loc[:pd.Timestamp(d)].iloc[-1]
D, R, Y = {}, {}, {}
for y in range(2014, 2026):
    nov, dec25, jan = at(f"{y}-11-30"), at(f"{y}-12-25"), at(f"{y+1}-01-31")
    D[y] = dec25 / nov - 1; R[y] = jan / dec25 - 1
    Y[y] = dec25 / at(f"{y}-01-05") - 1
D, R, Y = map(pd.DataFrame, (D, R, Y))
X = R.sub(R.median(), axis=1)
print("\n[市場全体の中央値] 年: 12月(11末→12/25) / 年明け(12/25→1末) / 年明けに上昇した銘柄の割合")
for y in R: print(y, f"{D[y].median():+.1%} {R[y].median():+.1%} {(R[y].dropna()>0).mean():.0%}")

liq = V[V >= 5e8].index
print("liquid", len(liq))
print("\n[負け組の反発] 年初来騰落の下位20%/上位20%の年明けリターン(市場中央値との差)")
lo, hi, dl = [], [], []
for y in R:
    s = Y[y].loc[Y[y].index.isin(liq)].dropna(); x = X[y].reindex(s.index)
    a, b = x[s <= s.quantile(.2)].mean(), x[s >= s.quantile(.8)].mean()
    q = D[y].reindex(s.index); c = x[q <= q.quantile(.2)].mean()
    lo.append(a); hi.append(b); dl.append(c); print(y, f"年初来下位 {a:+.1%} 年初来上位 {b:+.1%} 12月下位 {c:+.1%}")
for n, v in (("年初来下位", lo), ("年初来上位", hi), ("12月下位", dl)):
    v = np.array(v); print(n, f"平均 {v.mean():+.2%} 勝ち年 {(v>0).sum()}/{len(v)} t={v.mean()/v.std(ddof=1)*len(v)**.5:.1f}")

hit = ((D < 0) & (R > 0)).where(D.notna() & R.notna())
print("\n下げて上げた割合(全銘柄・全年)", f"{np.nanmean(hit.values.astype(float)):.0%}")
print("[検証] 前半の年で回数上位50銘柄を選び、後半の年の成績を見る")
yrs = list(R)
for tr, te in ((yrs[:6], yrs[6:]), (yrs[6:], yrs[:6]), (yrs[::2], yrs[1::2]), (yrs[1::2], yrs[::2])):
    f = hit.loc[hit.index.isin(liq)].dropna()
    top = f[tr].astype(float).sum(axis=1).add(R.loc[f.index, tr].mean(axis=1)).nlargest(50).index
    print(f"選定{tr[0]}.. 検証{te[0]}..: 上位50の的中率 {f.loc[top, te].astype(float).mean().mean():.0%} (全体 {f[te].astype(float).mean().mean():.0%}) / 年明け超過 {X.loc[top, te].mean().mean():+.2%}")

now_d = C.iloc[-1] / at("2026-11-30") - 1; ytd = C.iloc[-1] / at("2026-01-05") - 1
t = pd.DataFrame({"n": R.notna().sum(axis=1), "hit": hit.astype(float).sum(axis=1), "up": (R > 0).sum(axis=1), "beat": (X > 0).sum(axis=1),
                  "dec": D.mean(axis=1), "jan": R.mean(axis=1), "janx": X.mean(axis=1), "worst": R.min(axis=1), "now": now_d, "ytd": ytd, "px": C.iloc[-1]})
t = t[t.index.isin(liq) & (t.n >= 10)]
def show(title, s):
    print(f"\n{title}")
    for k, r in s.iterrows():
        print(f"{k} {names[k]} | 下げて上げた {r.hit:.0f}/{r.n:.0f} 年明け上昇 {r.up:.0f} 市場超え {r.beat:.0f} | 12月平均 {r.dec:+.1%} 年明け平均 {r.jan:+.1%} (超過 {r.janx:+.1%}, 最悪 {r.worst:+.1%}) | 今月 {r.now:+.1%} 年初来 {r.ytd:+.1%} {r.px:,.0f}円")
show("回数上位", t.sort_values(["hit", "janx"], ascending=False).head(25))
show("回数上位かつ今月も下落", t[t.now < 0].sort_values(["hit", "janx"], ascending=False).head(20))
W = "8393 8388 8541 2492 6098 9110 7552 8387 4933 9075 9889 3762 6532 9147 8848 4475 7867 4565 6490 4911 4661".split()
a = pd.DataFrame({"n": R.notna().sum(axis=1)})
full = pd.DataFrame({"n": R.notna().sum(axis=1), "hit": hit.astype(float).sum(axis=1), "up": (R > 0).sum(axis=1), "beat": (X > 0).sum(axis=1), "dec": D.mean(axis=1), "jan": R.mean(axis=1), "janx": X.mean(axis=1), "worst": R.min(axis=1), "now": now_d, "ytd": ytd, "px": C.iloc[-1]})
show("監視銘柄と保有銘柄", full.loc[[w + ".T" for w in W if w + ".T" in full.index]])
