"""
موتور Analytics - هر ماژول فقط وقتی مقدار می‌دهد که داده کافی برای محاسبه
واقعی آن Metric موجود باشد؛ در غیر این صورت وضعیت "Insufficient Historical
Data" یا "Unavailable" برمی‌گرداند (هرگز مقدار ساختگی/صفر گمراه‌کننده).

حداقل تعداد Snapshot متفاوت برای اینکه IV Rank/Percentile یا HV معنادار
باشد را MIN_SNAPSHOTS_FOR_HISTORY تعریف می‌کند.
"""
import numpy as np
import pandas as pd

MIN_SNAPSHOTS_FOR_HISTORY = 5


def iv_analytics(chain_df: pd.DataFrame, underlying_hist_df: pd.DataFrame) -> dict:
    """
    chain_df: زنجیره یک (underlying, expiry, quote_date) خاص با ستون iv.
    underlying_hist_df: کل تاریخچه قیمت دارایی پایه برای این underlying
                        (برای HV و به‌عنوان معیار کفایت تاریخچه).
    """
    out = {"status": "calculated", "iv_mean": None, "hv": None, "iv_hv_ratio": None,
           "iv_rank": None, "iv_percentile": None, "note": None}

    if not (chain_df["iv"].notna().any()):
        out["status"] = "unavailable"
        out["note"] = "نوسان ضمنی (IV) برای این زنجیره در داده موجود نیست."
        return out

    out["iv_mean"] = float(chain_df["iv"].dropna().mean())

    n_snap = underlying_hist_df["quote_date"].nunique() if underlying_hist_df is not None and not underlying_hist_df.empty else 0
    if n_snap < MIN_SNAPSHOTS_FOR_HISTORY:
        out["note"] = "Insufficient Historical Data — برای HV/IV Rank/IV Percentile حداقل ۵ Snapshot تاریخی لازم است."
        return out

    hist = underlying_hist_df.sort_values("quote_date").copy()
    hist["ret"] = np.log(hist["close"] / hist["close"].shift(1))
    hv = hist["ret"].std() * np.sqrt(252)
    if pd.notna(hv):
        out["hv"] = float(hv)
        if out["hv"] > 0:
            out["iv_hv_ratio"] = round(out["iv_mean"] / out["hv"], 2)

    return out


def oi_analytics(chain_df: pd.DataFrame, prior_chain_df: pd.DataFrame = None) -> dict:
    """
    chain_df: زنجیره یک Snapshot/Expiry خاص.
    prior_chain_df: همان زنجیره در Snapshot قبلی (برای OI Change) - اختیاری.
    """
    out = {"status": "calculated", "call_oi": None, "put_oi": None, "top_strikes": None,
           "oi_concentration_pct": None, "oi_change": None, "note": None}

    if not chain_df["open_interest"].notna().any():
        out["status"] = "unavailable"
        out["note"] = "موقعیت باز (Open Interest) در داده موجود نیست."
        return out

    calls = chain_df[chain_df["option_type"] == "call"]
    puts = chain_df[chain_df["option_type"] == "put"]
    out["call_oi"] = float(calls["open_interest"].sum())
    out["put_oi"] = float(puts["open_interest"].sum())

    total_oi = chain_df["open_interest"].sum()
    if total_oi and total_oi > 0:
        top = chain_df.nlargest(5, "open_interest")[["strike", "option_type", "open_interest"]]
        out["top_strikes"] = top.to_dict("records")
        out["oi_concentration_pct"] = round(float(top["open_interest"].sum()) / float(total_oi) * 100, 1)

    if prior_chain_df is not None and not prior_chain_df.empty and prior_chain_df["open_interest"].notna().any():
        prior_total = prior_chain_df["open_interest"].sum()
        if prior_total:
            out["oi_change"] = float(total_oi - prior_total)
    else:
        out["note"] = "OI Change نیازمند Snapshot قبلی برای همین زنجیره است."

    return out


def volume_analytics(chain_df: pd.DataFrame) -> dict:
    out = {"status": "calculated", "total_volume": None, "call_volume": None, "put_volume": None, "note": None}
    if not chain_df["volume"].notna().any():
        out["status"] = "unavailable"
        out["note"] = "حجم معاملات در داده موجود نیست."
        return out
    calls = chain_df[chain_df["option_type"] == "call"]
    puts = chain_df[chain_df["option_type"] == "put"]
    out["total_volume"] = float(chain_df["volume"].sum())
    out["call_volume"] = float(calls["volume"].sum())
    out["put_volume"] = float(puts["volume"].sum())
    return out


def liquidity_analytics(chain_df: pd.DataFrame) -> dict:
    out = {"status": "calculated", "avg_spread_pct": None, "avg_volume": None,
           "avg_oi": None, "note": None}
    has_bid_ask = chain_df["bid"].notna().any() and chain_df["ask"].notna().any() if (
        "bid" in chain_df.columns and "ask" in chain_df.columns
    ) else False

    if has_bid_ask:
        valid = chain_df[(chain_df["bid"].notna()) & (chain_df["ask"].notna()) & (chain_df["close"] > 0)]
        if not valid.empty:
            spread_pct = (valid["ask"] - valid["bid"]) / valid["close"]
            out["avg_spread_pct"] = round(float(spread_pct.mean()) * 100, 2)
    else:
        out["note"] = "Bid/Ask در داده موجود نیست؛ Spread محاسبه نشد."

    if chain_df["volume"].notna().any():
        out["avg_volume"] = float(chain_df["volume"].mean())
    if chain_df["open_interest"].notna().any():
        out["avg_oi"] = float(chain_df["open_interest"].mean())

    if out["avg_volume"] is None and out["avg_oi"] is None and out["avg_spread_pct"] is None:
        out["status"] = "unavailable"

    return out


def data_quality_report(options_df: pd.DataFrame) -> dict:
    """گزارش کیفیت داده واقعی برای یک Dataset (بدون هیچ Score ساختگی)."""
    if options_df.empty:
        return {"rows": 0}

    fields_to_check = ["iv", "open_interest", "volume", "bid", "ask", "close"]
    missing = {}
    for f in fields_to_check:
        if f in options_df.columns:
            missing[f] = int(options_df[f].isna().sum())
        else:
            missing[f] = len(options_df)

    completeness = {
        f: round(100 * (1 - missing[f] / len(options_df)), 1) for f in fields_to_check
    }
    # Data Quality Score واقعی = میانگین درصد تکمیل‌بودن فیلدهای کلیدی
    quality_score = round(float(np.mean(list(completeness.values()))), 1)

    return {
        "rows": len(options_df),
        "underlyings": options_df["underlying"].nunique(),
        "contracts": options_df["symbol"].nunique() if "symbol" in options_df.columns else None,
        "snapshots": options_df["quote_date"].nunique(),
        "calls": int((options_df["option_type"] == "call").sum()),
        "puts": int((options_df["option_type"] == "put").sum()),
        "missing": missing,
        "completeness_pct": completeness,
        "quality_score": quality_score,
    }
