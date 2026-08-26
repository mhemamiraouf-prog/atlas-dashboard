"""صفحه Analytics (بخش ۲۰ Specification)."""
import pandas as pd
import streamlit as st

from core import database, pricing, analytics
from ui.common import render_header, JD, fmt_num


def render():
    render_header("📈 Analytics", "تحلیل‌های IV، OI، حجم و نقدشوندگی — فقط در صورت کفایت داده")

    datasets = database.list_datasets()
    if datasets.empty:
        st.info("هنوز هیچ داده‌ای وارد نشده.")
        return

    dataset_name = st.selectbox("Dataset", datasets["dataset"].tolist(), key="an_dataset")
    options_all = database.load_data(dataset_name=dataset_name)
    underlying_all = database.load_underlying_data(dataset_name=dataset_name)
    if options_all.empty:
        st.info("این Dataset داده‌ای ندارد.")
        return

    underlyings = sorted(options_all["underlying"].unique())
    underlying = st.selectbox("نماد پایه", underlyings, key="an_underlying")
    sub_options = options_all[options_all["underlying"] == underlying]

    quote_dates = sorted(sub_options["quote_date"].unique(), reverse=True)
    quote_date = st.selectbox("تاریخ (Snapshot)", quote_dates, format_func=JD, key="an_qdate")
    expiries = sorted(sub_options[sub_options["quote_date"] == quote_date]["expiry"].unique())
    expiry = st.selectbox("سررسید", expiries, format_func=JD, key="an_expiry")

    chain = sub_options[(sub_options["quote_date"] == quote_date) & (sub_options["expiry"] == expiry)].copy()
    underlying_hist = underlying_all[underlying_all["underlying"] == underlying]
    chain = pricing.enrich_full_dataset(chain, underlying_all, r=st.session_state.risk_free_rate)

    tab1, tab2, tab3 = st.tabs(["IV Analytics", "OI Analytics", "Liquidity Analytics"])

    with tab1:
        res = analytics.iv_analytics(chain, underlying_hist)
        if res["status"] == "unavailable":
            st.info(res["note"])
        else:
            c1, c2, c3 = st.columns(3)
            c1.metric("میانگین IV", f"{res['iv_mean']*100:.1f}%")
            c2.metric("HV", f"{res['hv']*100:.1f}%" if res["hv"] is not None else "Insufficient Historical Data")
            c3.metric("IV/HV", res["iv_hv_ratio"] if res["iv_hv_ratio"] is not None else "Insufficient Historical Data")
            st.caption("IV Rank و IV Percentile نیازمند تاریخچه کافی از IV همین زنجیره در طول زمان هستند و در نسخه فعلی محاسبه نمی‌شوند.")
            if res.get("note"):
                st.info(res["note"])

    with tab2:
        prior_dates = [d for d in sorted(sub_options["quote_date"].unique()) if d < quote_date]
        prior_chain = None
        if prior_dates:
            prior_date = max(prior_dates)
            prior_chain = sub_options[(sub_options["quote_date"] == prior_date) & (sub_options["expiry"] == expiry)].copy()

        res = analytics.oi_analytics(chain, prior_chain)
        if res["status"] == "unavailable":
            st.info(res["note"])
        else:
            c1, c2, c3 = st.columns(3)
            c1.metric("Call OI", fmt_num(res["call_oi"], 0))
            c2.metric("Put OI", fmt_num(res["put_oi"], 0))
            c3.metric("تغییر OI نسبت به Snapshot قبلی", fmt_num(res["oi_change"], 0) if res["oi_change"] is not None else "N/A")
            if res.get("top_strikes"):
                st.write("**۵ Strike با بیشترین موقعیت باز:**")
                st.dataframe(pd.DataFrame(res["top_strikes"]), use_container_width=True, hide_index=True)
                st.caption(f"تمرکز OI در این ۵ Strike: {res['oi_concentration_pct']}%")
            if res.get("note"):
                st.caption(res["note"])

    with tab3:
        res = analytics.liquidity_analytics(chain)
        if res["status"] == "unavailable":
            st.info("داده کافی برای تحلیل نقدشوندگی موجود نیست.")
        else:
            c1, c2, c3 = st.columns(3)
            c1.metric("میانگین Spread", f"{res['avg_spread_pct']}%" if res["avg_spread_pct"] is not None else "N/A")
            c2.metric("میانگین حجم", fmt_num(res["avg_volume"], 0))
            c3.metric("میانگین موقعیت باز", fmt_num(res["avg_oi"], 0))
            if res.get("note"):
                st.caption(res["note"])
