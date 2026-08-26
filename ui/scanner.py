"""صفحه Scanner - اسکن کل Dataset با فیلترهای Dynamic و Presetهای آماده (بخش ۹)."""
import pandas as pd
import streamlit as st

from core import database, pricing, scanner as scanner_engine
from ui.common import render_header, JD


def render():
    render_header("📡 Scanner", "اسکن کل بازار/Dataset بدون بررسی دستی تک‌تک قراردادها")

    datasets = database.list_datasets()
    if datasets.empty:
        st.info("هنوز هیچ داده‌ای وارد نشده. ابتدا از صفحه «Data Center» یک فایل وارد کنید.")
        return

    dataset_name = st.selectbox("Dataset", datasets["dataset"].tolist(), key="scan_dataset")
    options_all = database.load_data(dataset_name=dataset_name)
    underlying_all = database.load_underlying_data(dataset_name=dataset_name)

    if options_all.empty:
        st.info("این Dataset داده‌ای ندارد.")
        return

    quote_dates = sorted(options_all["quote_date"].unique(), reverse=True)
    quote_date = st.selectbox("تاریخ (Snapshot)", quote_dates, format_func=JD, key="scan_qdate")

    chain = options_all[options_all["quote_date"] == quote_date].copy()
    chain = pricing.enrich_full_dataset(chain, underlying_all, r=st.session_state.risk_free_rate)

    avail = scanner_engine.available_filters(chain)

    st.subheader("فیلترها")
    filters = {}
    c1, c2, c3 = st.columns(3)
    if avail["underlying"]:
        filters["underlying"] = c1.multiselect("نماد پایه", sorted(chain["underlying"].unique()))
    if avail["option_type"]:
        filters["option_type"] = c2.multiselect("نوع", ["call", "put"])
    if avail["expiry"]:
        filters["expiry"] = c3.multiselect("سررسید", sorted(chain["expiry"].unique()), format_func=JD)

    with st.expander("فیلترهای عددی بیشتر"):
        d1, d2, d3, d4 = st.columns(4)
        if avail["dte"]:
            lo, hi = int(chain["dte"].min()), int(chain["dte"].max())
            rng = d1.slider("DTE", lo, hi, (lo, hi))
            filters["dte_min"], filters["dte_max"] = rng
        if avail["iv"]:
            lo, hi = float(chain["iv"].min()), float(chain["iv"].max())
            rng = d2.slider("IV", lo, hi, (lo, hi))
            filters["iv_min"], filters["iv_max"] = rng
        if avail["open_interest"]:
            filters["oi_min"] = d3.number_input("حداقل موقعیت باز", min_value=0, value=0)
        if avail["volume"]:
            filters["volume_min"] = d4.number_input("حداقل حجم", min_value=0, value=0)

    filtered = scanner_engine.apply_filters(chain, filters)

    st.subheader("Presetهای آماده")
    preset_names = ["— بدون Preset —"] + list(scanner_engine.PRESETS.keys())
    preset = st.selectbox("Preset:", preset_names)
    if preset != "— بدون Preset —":
        preset_result, reason = scanner_engine.apply_preset(filtered, preset)
        if preset_result is None:
            st.warning(reason)
        else:
            filtered = preset_result

    st.subheader(f"نتایج ({len(filtered)} قرارداد)")
    if filtered.empty:
        st.info("قراردادی با این فیلترها یافت نشد.")
        return

    show_cols = ["symbol", "underlying", "option_type", "strike", "expiry", "dte",
                 "close", "iv", "volume", "open_interest", "delta"]
    show_cols = [c for c in show_cols if c in filtered.columns]
    display = filtered[show_cols].copy()
    if "expiry" in display.columns:
        display["expiry"] = display["expiry"].apply(JD)
    sort_col = st.selectbox("مرتب‌سازی بر اساس:", show_cols, index=show_cols.index("volume") if "volume" in show_cols else 0)
    display = display.sort_values(sort_col, ascending=False, na_position="last")
    st.dataframe(display, use_container_width=True, hide_index=True)
