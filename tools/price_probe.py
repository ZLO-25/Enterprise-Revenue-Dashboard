#!/usr/bin/env python3
"""查某段日子的原始股價（只印，不寫檔）：回測資料有奇怪跳動時，用另一個上市地點的同一家公司對照，找出哪一邊錯。

由 GitHub Actions 的 quant-prices 手動執行（probe 欄位），例：
    ASML.AS,ASML 1999-12-20 2000-01-14
印出每天的 Close（只還原分割）、Adj Close（再還原配息）與每天漲跌、這檔全部的分割紀錄。
"""
import sys


def main():
    import yfinance as yf
    syms, a, b = sys.argv[1].split(",")[:4], sys.argv[2], sys.argv[3]
    for s in syms:
        df = yf.Ticker(s).history(period="max", auto_adjust=False, actions=True)
        df.index = df.index.tz_localize(None).normalize()
        sp = df["Stock Splits"]
        print(f"== {s}　分割：" + ("、".join(f"{d.date()} ×{v:g}" for d, v in sp[sp > 0].items()) or "沒有"))
        w = df[["Close", "Adj Close"]].copy()
        w["chg"] = w["Close"].pct_change() * 100
        for d, r in w.loc[a:b].iterrows():
            print(f"{d.date()}  close {r['Close']:.4f}  adj {r['Adj Close']:.4f}  {r['chg']:+.2f}%")


if __name__ == "__main__":
    main()
