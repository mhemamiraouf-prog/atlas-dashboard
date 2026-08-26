"""صفحه Dashboard - نمای سریع بازار (بخش ۷ Specification)."""
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from core import database, pricing, analytics, opportunity
from ui.common import render_header, JD, fmt_num


def render():
    render_header("📊 Dashboard", "نمای سریع وضعیت بازار، فعالیت، نوسان و فرصت‌های برتر")

    datasets = database.list_datasets()
    if datasets.empty:
        st.info("هنوز هیچ داده‌ای وارد نشده. ابتدا از صفحه «Data Center» یک فایل وارد کنید.")
        return

    dataset_name = st.selectbox("Dataset", datasets["dataset"].tolist(), key="dash_dataset")
    options_all = database.load_data(dataset_name=dataset_name)
    underlying_all = database.load_underlying_data(dataset_name=dataset_name)

    if options_all.empty:
        st.info("این Dataset داده‌ای ندارد.")
        return

    quote_dates = sorted(options_all["quote_date"].unique(), reverse=True)
    quote_date = st.selectbox("تاریخ (Snapshot)", quote_dates, format_func=JD, key="dash_qdate")

    chain = options_all[options_all["quote_date"] == quote_date].copy()
    chain = pricing.enrich_full_dataset(chain, underlying_all, r=st.session_state.risk_free_rate)

    prior_dates = [d for d in quote_dates if d < quote_date]
    prior_chain = None
    if prior_dates:
        prior_date = max(prior_dates)
        prior_chain = options_all[options_all["quote_date"] == prior_date].copy()
        prior_chain = pricing.enrich_full_dataset(prior_chain, underlying_all, r=st.session_state.risk_free_rate)

    # ------------------------------------------------------------------
    # A) Market Overview KPI Cards
    # ------------------------------------------------------------------
    st.subheader("Market Overview")
    k1, k2, k3, k4, k5, k6 = st.columns(6)
    k1.metric("کل قراردادها", fmt_num(len(chain), 0))
    k2.metric("نمادهای پایه فعال", chain["underlying"].nunique())
    k3.metric("مجموع حجم", fmt_num(chain["volume"].sum(), 0) if chain["volume"].notna().any() else "N/A")
    k4.metric("مجموع موقعیت باز", fmt_num(chain["open_interest"].sum(), 0) if chain["open_interest"].notna().any() else "N/A")
    k5.metric("میانگین IV", f"{chain['iv'].dropna().mean()*100:,.1f}%" if chain["iv"].notna().any() else "N/A")

    call_vol = chain[chain["option_type"] == "call"]["volume"].sum()
    put_vol = chain[chain["option_type"] == "put"]["volume"].sum()
    cpr = round(call_vol / put_vol, 2) if put_vol else None
    k6.metric("نسبت Call/Put (حجم)", cpr if cpr is not None else "N/A")

    if prior_chain is not None:
        prior_vol = prior_chain["volume"].sum()
        if prior_vol and chain["volume"].notna().any():
            change_pct = (chain["volume"].sum() - prior_vol) / prior_vol * 100
            st.caption(f"تغییر حجم نسبت به Snapshot قبلی ({JD(prior_date)}): {change_pct:+.1f}%")
    else:
        st.caption("برای محاسبه تغییر نسبت به دوره قبل، حداقل به یک Snapshot تاریخی دیگر نیاز است.")

    st.divider()

    # ------------------------------------------------------------------
    # B) Market Sentiment - فقط معماری؛ تا Engine واقعی ساخته نشود Score نمایش داده نمی‌شود
    # ------------------------------------------------------------------
    with st.expander("🧭 Market Sentiment (معماری آینده)"):
        st.info(
            "Sentiment Score هنوز محاسبه نمی‌شود چون Engine نهایی آن (ترکیب "
            "Call/Put Volume، Call/Put OI، تغییر OI، IV، Momentum قیمت دارایی پایه) "
            "هنوز پیاده‌سازی نشده. طبق اصل هشتم Specification، این بخش تا تکمیل شدن Engine "
            "به‌جای عدد ساختگی، «Not Available» نشان می‌دهد."
        )

    # ------------------------------------------------------------------
    # C) Call / Put Activity
    # ------------------------------------------------------------------
    st.subheader("Call / Put Activity")
    metric_choice = st.radio("معیار:", ["Volume", "Open Interest"], horizontal=True, key="dash_cp_metric")
    col = "volume" if metric_choice == "Volume" else "open_interest"
    if chain[col].notna().any():
        by_type = chain.groupby("option_type")[col].sum()
        fig = go.Figure(data=[go.Bar(
            x=["Call", "Put"],
            y=[by_type.get("call", 0), by_type.get("put", 0)],
            marker_color=["#22c55e", "#f43f5e"],
        )])
        fig.update_layout(height=320, template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)",
                           plot_bgcolor="rgba(0,0,0,0)", font=dict(family="Vazirmatn, Tahoma, sans-serif"))
        st.plotly_chart(fig, use_container_width=True)
    else:
        st.info(f"{metric_choice} در این Dataset موجود نیست.")

    st.divider()

    # ------------------------------------------------------------------
    # D) IV / HV
    # ------------------------------------------------------------------
    st.subheader("IV / HV")
    iv_res = analytics.iv_analytics(chain, underlying_all)
    if iv_res["status"] == "unavailable":
        st.info(iv_res["note"])
    else:
        i1, i2, i3 = st.columns(3)
        i1.metric("میانگین IV بازار", f"{iv_res['iv_mean']*100:.1f}%")
        i2.metric("HV", f"{iv_res['hv']*100:.1f}%" if iv_res["hv"] is not None else "Insufficient Historical Data")
        i3.metric("نسبت IV/HV", iv_res["iv_hv_ratio"] if iv_res["iv_hv_ratio"] is not None else "Insufficient Historical Data")
        if iv_res.get("note"):
            st.caption(iv_res["note"])

    st.divider()

    # ------------------------------------------------------------------
    # E) Open Interest Overview
    # ------------------------------------------------------------------
    st.subheader("Open Interest Overview")
    oi_res = analytics.oi_analytics(chain, prior_chain)
    if oi_res["status"] == "unavailable":
        st.info(oi_res["note"])
    else:
        o1, o2, o3 = st.columns(3)
        o1.metric("Call OI", fmt_num(oi_res["call_oi"], 0))
        o2.metric("Put OI", fmt_num(oi_res["put_oi"], 0))
        o3.metric("تمرکز OI در ۵ Strike برتر", f"{oi_res['oi_concentration_pct']}%" if oi_res["oi_concentration_pct"] is not None else "N/A")
        if oi_res.get("top_strikes"):
            st.dataframe(pd.DataFrame(oi_res["top_strikes"]), use_container_width=True, hide_index=True)
        if oi_res.get("note"):
            st.caption(oi_res["note"])

    st.divider()

    # ------------------------------------------------------------------
    # F) Market Movers - فقط اگر Snapshot قبلی موجود باشد
    # ------------------------------------------------------------------
    st.subheader("Market Movers")
    if prior_chain is None:
        st.info("برای محاسبه تغییر قیمت/OI به Snapshot قبلی نیاز است.")
    else:
        merged = chain.merge(
            prior_chain[["symbol", "close", "open_interest"]],
            on="symbol", suffixes=("", "_prev"), how="inner",
        )
        if merged.empty:
            st.info("قرارداد مشترکی بین این Snapshot و قبلی یافت نشد.")
        else:
            merged["price_change_pct"] = ((merged["close"] - merged["close_prev"]) / merged["close_prev"] * 100).round(2)
            merged["oi_change"] = merged["open_interest"] - merged["open_interest_prev"]
            movers = merged.reindex(merged["price_change_pct"].abs().sort_values(ascending=False).index).head(10)
            show_cols = ["symbol", "underlying", "price_change_pct", "volume", "oi_change"]
            st.dataframe(movers[show_cols].rename(columns={
                "symbol": "قرارداد", "underlying": "نماد پایه",
                "price_change_pct": "تغییر قیمت (%)", "volume": "حجم", "oi_change": "تغییر OI",
            }), use_container_width=True, hide_index=True)

    st.divider()

    # ------------------------------------------------------------------
    # G) Top Opportunities Preview
    # ------------------------------------------------------------------
    st.subheader("Top Opportunities")
    opps = opportunity.detect_contract_opportunities(chain, st.session_state.opportunity_weights)
    if opps.empty:
        st.info("با داده فعلی هیچ فرصتی (که Engine بتواند واقعاً استخراج کند) شناسایی نشد.")
    else:
        top5 = opps.head(5)
        for _, o in top5.iterrows():
            with st.container(border=True):
                c1, c2, c3, c4 = st.columns([2, 2, 1, 1])
                c1.write(f"**{o['symbol']}** ({o['underlying']})")
                c2.write(", ".join(o["categories"]))
                c3.write(f"Score: {o['score'] if o['score'] is not None else 'N/A'}")
                c4.write(f"IV: {o['iv']*100:.1f}%" if pd.notna(o["iv"]) else "IV: N/A")
        st.caption("برای تحلیل کامل و فیلترهای بیشتر به صفحه «فرصت‌ها» بروید.")
