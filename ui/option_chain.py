"""صفحه Option Chain - زنجیره اختیار معامله با Column Manager و جزئیات قرارداد (بخش ۸)."""
import numpy as np
import pandas as pd
import streamlit as st

from core import database, pricing
from ui.common import render_header, dataset_picker, JD, fmt_num

ALL_COLUMNS = {
    "symbol": "نماد", "strike": "Strike", "close": "قیمت پایانی", "bid": "بهترین تقاضا",
    "ask": "بهترین عرضه", "volume": "حجم", "open_interest": "موقعیت باز", "iv": "IV",
    "delta": "Delta", "gamma": "Gamma", "theta": "Theta", "vega": "Vega",
    "moneyness": "وضعیت", "intrinsic_value": "ارزش ذاتی", "time_value": "ارزش زمانی",
}
DEFAULT_COLUMNS = ["strike", "close", "volume", "open_interest", "iv", "delta", "moneyness"]


def render():
    render_header("⛓️ Option Chain", "مشاهده Call/Put به همراه Greeks و وضعیت هر قرارداد")

    dataset_name, underlying = dataset_picker("chain")
    if not dataset_name or not underlying:
        return

    options_df = database.load_data(dataset_name=dataset_name, underlying=underlying)
    underlying_df = database.load_underlying_data(dataset_name=dataset_name, underlying=underlying)

    if options_df.empty:
        st.warning("داده‌ای برای این نماد یافت نشد.")
        return

    quote_dates = sorted(options_df["quote_date"].unique(), reverse=True)
    quote_date = st.selectbox("تاریخ قیمت (Snapshot)", quote_dates, format_func=JD, key="chain_qdate")
    expiries = sorted(options_df[options_df["quote_date"] == quote_date]["expiry"].unique())
    expiry = st.selectbox("سررسید", expiries, format_func=JD, key="chain_expiry")

    chain = options_df[(options_df["quote_date"] == quote_date) & (options_df["expiry"] == expiry)].copy()
    spot_row = underlying_df[underlying_df["quote_date"] == quote_date]
    spot = float(spot_row["close"].iloc[0]) if not spot_row.empty else None

    r = st.session_state.risk_free_rate

    # --- Summary ---
    s1, s2, s3, s4 = st.columns(4)
    if spot:
        chain["underlying_close"] = spot
        chain = pricing.enrich_with_greeks(chain, spot_col="underlying_close", r=r)
        chain["moneyness"] = chain.apply(
            lambda row: pricing.moneyness_status(row["option_type"], row["strike"], spot), axis=1
        )
        chain["intrinsic_value"] = chain.apply(
            lambda row: pricing.intrinsic_value(row["option_type"], row["strike"], spot), axis=1
        )
        chain["time_value"] = chain.apply(
            lambda row: pricing.time_value(row.get("close"), row.get("intrinsic_value")), axis=1
        )
        s1.metric(f"قیمت دارایی پایه ({underlying})", f"{spot:,.0f}")
    else:
        s1.metric(f"قیمت دارایی پایه ({underlying})", "N/A")
        st.info("قیمت دارایی پایه برای این تاریخ وارد نشده؛ Greeks و وضعیت سود/زیان محاسبه نمی‌شود.")

    dte_val = int(chain["dte"].iloc[0]) if "dte" in chain.columns and not chain.empty else None
    s2.metric("DTE", dte_val if dte_val is not None else "N/A")
    s3.metric("مجموع حجم", fmt_num(chain["volume"].sum()) if "volume" in chain.columns else "N/A")
    s4.metric("مجموع موقعیت باز", fmt_num(chain["open_interest"].sum()) if "open_interest" in chain.columns else "N/A")

    # --- Column Manager ---
    with st.expander("⚙️ مدیریت ستون‌ها (Column Manager)"):
        available_cols = [c for c in ALL_COLUMNS if c in chain.columns]
        selected_cols = st.multiselect(
            "ستون‌های نمایش داده‌شده:", available_cols,
            default=[c for c in DEFAULT_COLUMNS if c in available_cols],
            format_func=lambda c: ALL_COLUMNS[c],
        )
    if not selected_cols:
        selected_cols = [c for c in DEFAULT_COLUMNS if c in chain.columns]

    calls = chain[chain["option_type"] == "call"].sort_values("strike").reset_index(drop=True)
    puts = chain[chain["option_type"] == "put"].sort_values("strike").reset_index(drop=True)

    display_cols = ["strike"] + [c for c in selected_cols if c != "strike"]
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("CALL")
        st.dataframe(calls[display_cols].rename(columns=ALL_COLUMNS), use_container_width=True, hide_index=True)
    with col2:
        st.subheader("PUT")
        st.dataframe(puts[display_cols].rename(columns=ALL_COLUMNS), use_container_width=True, hide_index=True)

    # --- Contract Detail ---
    st.divider()
    st.subheader("🔎 جزئیات قرارداد")
    all_symbols = chain["symbol"].tolist()
    if not all_symbols:
        return
    chosen_symbol = st.selectbox("انتخاب قرارداد برای مشاهده جزئیات:", all_symbols, key="chain_detail_symbol")
    row = chain[chain["symbol"] == chosen_symbol].iloc[0]

    with st.container(border=True):
        d1, d2, d3, d4 = st.columns(4)
        d1.metric("نماد", row["symbol"])
        d1.metric("نوع", "Call" if row["option_type"] == "call" else "Put")
        d2.metric("Strike", fmt_num(row.get("strike"), 0))
        d2.metric("سررسید", JD(row.get("expiry")))
        d3.metric("قیمت پایانی", fmt_num(row.get("close"), 1))
        d3.metric("DTE", int(row["dte"]) if pd.notna(row.get("dte")) else "N/A")
        d4.metric("وضعیت", row.get("moneyness", "N/A") if pd.notna(row.get("moneyness", np.nan)) else "N/A")
        d4.metric("IV", f"{row['iv']*100:.1f}%" if pd.notna(row.get("iv")) else "N/A")

        g1, g2, g3, g4, g5 = st.columns(5)
        g1.metric("Bid", fmt_num(row.get("bid"), 1) if "bid" in chain.columns else "N/A")
        g2.metric("Ask", fmt_num(row.get("ask"), 1) if "ask" in chain.columns else "N/A")
        g3.metric("Volume", fmt_num(row.get("volume"), 0))
        g4.metric("Open Interest", fmt_num(row.get("open_interest"), 0))
        g5.metric("Delta", fmt_num(row.get("delta"), 3))

        h1, h2, h3, h4 = st.columns(4)
        h1.metric("Gamma", fmt_num(row.get("gamma"), 4))
        h2.metric("Theta", fmt_num(row.get("theta"), 2))
        h3.metric("Vega", fmt_num(row.get("vega"), 2))
        h4.metric("ارزش ذاتی / زمانی", f"{fmt_num(row.get('intrinsic_value'), 1)} / {fmt_num(row.get('time_value'), 1)}")

        st.caption("Add to Watchlist در نسخه فعلی غیرفعال است (Persistence آن هنوز ساخته نشده).")
        b1, b2 = st.columns(2)
        if b1.button("➕ افزودن به Strategy Lab", key="chain_add_to_strategy"):
            st.session_state.pending_strategy_legs = {
                "dataset": dataset_name, "underlying": underlying,
                "quote_date": quote_date, "expiry": expiry,
                "leg": {"option_type": row["option_type"], "strike": float(row["strike"]),
                        "close": float(row["close"]), "symbol": row["symbol"]},
            }
            st.session_state.active_page = "Strategy Lab"
            st.rerun()
