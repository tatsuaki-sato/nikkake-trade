"""
scripts/score_watchlist.py
監視銘柄を今の株価で採点し、点数順に一覧表示する。DB書き込み・通知はしない。

daily_scanner は70点以上しか知らせず、一度載った銘柄は再登録もしないため、
「今の全銘柄の点数」を見たいときに使う。採点は daily_scanner と同じ関数。

使い方: python scripts/score_watchlist.py [銘柄コード ...]   (省略時はウォッチリスト全件)
"""
import os
import sys

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import yfinance as yf

from common.earnings_guard import get_upcoming_earnings_codes
from common.stock_names import get_company_name
from common.watchlist import get_target_tickers
from modules.post_analysis.advanced_scraper import get_kabutan_news, get_x_sentiment_score
from modules.post_analysis.daily_scanner import BENCHMARK_TICKER
from modules.post_analysis.quant_analyzer import evaluate_quant_factors


def main():
    codes = [c.replace(".T", "") for c in sys.argv[1:]]
    tickers = [f"{c}.T" for c in codes] or get_target_tickers()
    data = yf.download(tickers + [BENCHMARK_TICKER], period="1y", group_by="ticker", progress=False)
    market_df = data[BENCHMARK_TICKER].dropna()
    earnings = get_upcoming_earnings_codes()

    rows = []
    for ticker in tickers:
        df = data[ticker].dropna()
        if len(df) < 50:
            print(f"データ不足のため除外: {ticker}")
            continue
        code = ticker.replace(".T", "")
        result = evaluate_quant_factors(df, market_df, ticker, get_x_sentiment_score(code))
        rows.append((result["total_score"], code, df, result))
    rows.sort(key=lambda r: r[0], reverse=True)

    for score, code, df, result in rows:
        close = df["Close"]
        last = float(close.iloc[-1])

        def change(days):
            return (last / float(close.iloc[-1 - days]) - 1) * 100

        plan = result["trade_plan"]
        ma25 = (last / float(close.rolling(25).mean().iloc[-1]) - 1) * 100
        print(f"\n■ {score}点 {get_company_name(f'{code}.T')} {last:,.1f}円 ({df.index[-1].date()}終値)"
              + (" ※決算発表が近い" if code in earnings else ""))
        print(f"  1日 {change(1):+.1f}% / 5日 {change(5):+.1f}% / 20日 {change(20):+.1f}% / 25日線から {ma25:+.1f}%")
        print(f"  目標 {plan['target_price']} / 損切り {plan['stop_loss']}")
        for detail in result["details"].values():
            print(f"  - {detail}")
        if score >= 60:
            for item in (get_kabutan_news(f"{code}.T") or [])[:3]:
                print(f"  ニュース: {item}")


if __name__ == "__main__":
    main()
