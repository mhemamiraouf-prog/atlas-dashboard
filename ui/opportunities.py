"""صفحه Opportunities - قلب هوشمند ATLAS (بخش ۱۰ تا ۱۶ Specification)."""
import pandas as pd
import streamlit as st

from core import database, pricing, opportunity
from ui.common import render_header, JD


def render():
    render_header("⭐ Opportunities", "شناسایی موقعیت‌های بالقوه معاملاتی از میان داده واقعی")

    datasets = database.list_datasets()
    if datasets.empty:
        st.info("هنوز هیچ داده‌ای وارد نشده. ابتدا از صفحه «Data Center» یک فایل وارد کنید.")
        return

    dataset_name = st.selectbox("Dataset", datasets["dataset"].tolist(), key="opp_dataset")
    options_all = database.load_data(dataset_name=dataset_name)
    underlying_all = database.load_underlying_data(dataset_name=dataset_name)

    if options_all.empty:
        st.info("این Dataset داده‌ای ندارد.")
        return

    quote_dates = sorted(options_all["quote_date"].unique(), reverse=True)
    quote_date = st.selectbox("تاریخ (Snapshot)", quote_dates, format_func=JD, key="opp_qdate")
    chain = options_all[options_all["quote_date"] == quote_date].copy()
    chain = pricing.enrich_full_dataset(chain, underlying_all, r=st.session_state.risk_free_rate)

    with st.expander("⚖️ وزن‌های Score (Configurable)"):
        st.caption("این وزن‌ها فقط روی مؤلفه‌هایی که برای هر Opportunity واقعاً قابل‌محاسبه‌اند اعمال می‌شوند؛ بقیه به‌طور خودکار Re-normalize می‌شوند.")
        w = st.session_state.opportunity_weights
        cols = st.columns(len(w))
        for i, k in enumerate(list(w.keys())):
            w[k] = cols[i].slider(k, 0.0, 1.0, w[k], 0.05, key=f"w_{k}")

    tab1, tab2 = st.tabs(["📄 Contract Opportunities", "🧩 Strategy Opportunities"])

    with tab1:
        _render_contract_opportunities(chain, dataset_name, quote_date)
    with tab2:
        _render_strategy_opportunities(chain, dataset_name, quote_date)


def _render_contract_opportunities(chain, dataset_name, quote_date):
    opps = opportunity.detect_contract_opportunities(chain, st.session_state.opportunity_weights)
    if opps.empty:
        st.info("با داده فعلی هیچ Contract Opportunity قابل‌استخراج نیست (کمبود داده هم‌گروه کافی برای مقایسه نسبی).")
        return

    all_cats = sorted({c for cats in opps["categories"] for c in cats})
    chosen_cats = st.multiselect("فیلتر بر اساس دسته:", all_cats, key="opp_cat_filter")
    view = opps[opps["categories"].apply(lambda cats: any(c in chosen_cats for c in cats))] if chosen_cats else opps

    st.write(f"**{len(view)} فرصت یافت شد** (مرتب‌شده بر اساس Score)")
    for _, o in view.head(30).iterrows():
        score_txt = f"{o['score']}" if o["score"] is not None else "Not Available"
        with st.container(border=True):
            c1, c2, c3 = st.columns([3, 2, 1])
            c1.markdown(f"**{o['symbol']}** — {o['underlying']} — Strike {o['strike']:,.0f}")
            c1.caption(", ".join(o["categories"]))
            c2.metric("Score", score_txt)
            c3.metric("IV", f"{o['iv']*100:.1f}%" if pd.notna(o["iv"]) else "N/A")

            wcol, rcol = st.columns(2)
            with wcol:
                st.markdown("**چرا این فرصت؟**")
                if o["why"]:
                    for line in o["why"]:
                        st.write(line)
                else:
                    st.caption("توضیح خاصی ثبت نشد.")
            with rcol:
                st.markdown("**ریسک‌ها**")
                if o["risks"]:
                    for line in o["risks"]:
                        st.write(line)
                else:
                    st.caption("ریسک قابل‌تشخیص خاصی ثبت نشد.")

            if st.button(f"🧩 باز کردن در Strategy Lab", key=f"open_{o['symbol']}_{quote_date}"):
                st.session_state.pending_strategy_legs = {
                    "dataset": dataset_name, "underlying": o["underlying"],
                    "quote_date": quote_date, "expiry": o["expiry"],
                    "leg": {"option_type": o["option_type"], "strike": float(o["strike"]),
                            "close": float(o["close"]), "symbol": o["symbol"]},
                }
                st.session_state.active_page = "Strategy Lab"
                st.rerun()


def _render_strategy_opportunities(chain, dataset_name, quote_date):
    underlyings = sorted(chain["underlying"].unique())
    if not underlyings:
        st.info("نمادی در این Snapshot موجود نیست.")
        return
    underlying = st.selectbox("نماد پایه", underlyings, key="opp_strat_underlying")
    sub = chain[chain["underlying"] == underlying]
    expiries = sorted(sub["expiry"].unique())
    if not expiries:
        st.info("سررسیدی برای این نماد یافت نشد.")
        return
    expiry = st.selectbox("سررسید", expiries, format_func=JD, key="opp_strat_expiry")

    spot_row = sub[sub["expiry"] == expiry]["underlying_close"]
    s_ref = float(spot_row.dropna().iloc[0]) if spot_row.notna().any() else float(sub["strike"].median())

    strat_opps = opportunity.detect_strategy_opportunities(
        chain, underlying, expiry, s_ref, st.session_state.risk_free_rate, st.session_state.opportunity_weights
    )
    if strat_opps.empty:
        st.info("با داده کافی Call/Put برای این سررسید، هیچ‌کدام از قالب‌های پشتیبانی‌شده قابل‌ساخت نبود.")
        return

    for _, o in strat_opps.iterrows():
        score_txt = f"{o['score']}" if o["score"] is not None else "Not Available"
        with st.container(border=True):
            c1, c2, c3, c4 = st.columns([3, 1, 1, 1])
            c1.markdown(f"**{o['strategy']}**")
            c2.metric("Score", score_txt)
            c3.metric("POP", f"{o['pop']}%" if o["pop"] is not None else "N/A")
            c4.metric("Credit/Debit", o["credit_debit"])

            m1, m2 = st.columns(2)
            m1.write(f"حداکثر سود: {o['max_profit']}")
            m2.write(f"حداکثر زیان: {o['max_loss']}")

            wcol, rcol = st.columns(2)
            with wcol:
                st.markdown("**چرا این فرصت؟**")
                for line in (o["why"] or ["—"]):
                    st.write(line)
            with rcol:
                st.markdown("**ریسک‌ها**")
                for line in (o["risks"] or ["—"]):
                    st.write(line)

            if st.button("🧩 باز کردن در Strategy Lab", key=f"open_strat_{o['strategy']}_{expiry}"):
                first_leg = o["legs"][0]
                st.session_state.pending_strategy_legs = {
                    "dataset": dataset_name, "underlying": underlying,
                    "quote_date": quote_date, "expiry": expiry,
                    "leg": {"option_type": first_leg.option_type, "strike": first_leg.strike,
                            "close": first_leg.premium, "symbol": f"{o['strategy']} leg 1"},
                }
                st.session_state.active_page = "Strategy Lab"
                st.session_state.strategy_lab_hint = (
                    f"پایه اول استراتژی «{o['strategy']}» منتقل شد. برای بازسازی کامل، همین قالب را "
                    "در Strategy Lab انتخاب کن — بقیه پایه‌ها با همان منطق پیش‌فرض خودکار انتخاب می‌شوند."
                )
                st.rerun()
