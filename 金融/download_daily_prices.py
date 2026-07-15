#!/usr/bin/env python3
"""
在【能上网的机器】上跑这个, 下载日频数据 -> prices_daily/ 目录。
然后把整个 prices_daily/ 传到沙箱的 金融/ 下, 那边用:
    python3 token_cost_beta_event_study.py --source csv --csvdir prices_daily

只需要: pip install yfinance pandas
输出格式: prices_daily/<TICKER>.csv, 含列 Date, Close (脚本认 close/adjclose)
"""
import os, sys, time
import pandas as pd

# 与 event_study 脚本完全一致的标的集 (扩 supply_side 后 + 2 因子)
TICKERS = [
    # cost_side (8)
    "AI", "PATH", "DOCN", "SOUN", "BBAI", "DUOL", "GTLB", "TWLO",
    # supply_side 原始 (4)
    "NVDA", "AVGO", "SMCI", "MSFT",
    # supply_side 扩充 (剔 CRWV: 2025才IPO够不到早期事件)
    #   半导体核心
    "TSM", "ASML", "MU", "AMD",
    #   算力硬件 (ARM 2023-09 IPO, DevDay前约40交易日, 边界够用)
    "ARM", "ANET", "DELL", "MRVL",
    #   云/neocloud
    "ORCL",
    #   光模块/电源
    "COHR", "VRT",
    # neutral (4)
    "KO", "PG", "WMT", "JNJ",
    # factors (2)
    "SPY", "QQQ",
]

# 覆盖所有事件窗口: 最早 2023-11 DevDay 前 90 天 ~ 最晚 2025-01 DeepSeek 后 20 天
# 直接拉一大段, 一次到位, 脚本内部按事件切片
START = "2023-07-01"
END = "2025-06-01"

OUTDIR = "prices_daily"


def main():
    try:
        import yfinance as yf
    except ImportError:
        sys.exit("请先: pip install yfinance pandas")

    os.makedirs(OUTDIR, exist_ok=True)
    ok, fail = [], []
    for t in TICKERS:
        try:
            df = yf.download(t, start=START, end=END, interval="1d",
                             progress=False, auto_adjust=True)
            if df is None or len(df) == 0:
                fail.append(t); print(f"  [EMPTY] {t}"); continue
            # auto_adjust=True 下 Close 已是复权价
            out = df[["Close"]].copy()
            out.index.name = "Date"
            out.columns = ["Close"]
            out.to_csv(os.path.join(OUTDIR, f"{t}.csv"))
            ok.append(t)
            print(f"  [OK] {t:5s} {len(out)} rows  {out.index[0].date()} -> {out.index[-1].date()}")
        except Exception as e:
            fail.append(t)
            print(f"  [FAIL] {t}: {repr(e)[:80]}")
        time.sleep(0.5)   # 温和限速, 家用网络基本不会被限

    print(f"\n完成: {len(ok)} 成功, {len(fail)} 失败 -> {OUTDIR}/")
    if fail:
        print("失败标的:", fail, " (可重跑本脚本, 已成功的会被覆盖更新)")
    print(f"\n下一步: 把整个 {OUTDIR}/ 目录传到沙箱 金融/ 下, 然后那边跑:")
    print(f"  python3 token_cost_beta_event_study.py --source csv --csvdir {OUTDIR}")


if __name__ == "__main__":
    main()
